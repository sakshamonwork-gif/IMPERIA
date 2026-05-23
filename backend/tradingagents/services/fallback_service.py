"""FallbackService -- generates a safe LLM fallback response when providers fail."""

from __future__ import annotations

import logging
from typing import Any

from tradingagents.schemas.research import Citation, DataQuality, FallbackResponse
from tradingagents.core.agents.validation import validate_no_investment_advice

logger = logging.getLogger(__name__)


class FallbackService:
    """Generates a safe fallback response using general financial reasoning."""

    def generate_fallback(
        self,
        question: str,
        ticker: str | None,
        company_name: str | None,
        intent: str,
        failed_categories: list[str],
        available_context: dict[str, Any] | None = None,
    ) -> FallbackResponse:
        """Call DeepSeek to generate a cautious limited-data fallback, or use a static fallback.

        Args:
            question: The user's query.
            ticker: The resolved stock ticker or None/UNKNOWN.
            company_name: Resolved company name or None.
            intent: Query intent.
            failed_categories: List of data provider categories that failed.
            available_context: Optional partial context available from successful calls.

        Returns:
            FallbackResponse containing general financial framework reasoning.
        """
        ticker_str = ticker if (ticker and ticker != "UNKNOWN") else None
        company_str = company_name or ""
        context = available_context or {}

        # 1. Try to get LLM client
        client = None
        try:
            from tradingagents.infra.llm.llm_client import get_llm_client
            client = get_llm_client()
        except Exception as exc:
            logger.debug("Failed to get LLM client: %s", exc)

        # 2. If no client is configured, return static fallback
        if not client:
            logger.info("No LLM client configured for fallback. Returning static response.")
            return self._build_static_fallback(
                question, ticker_str, company_str, intent, failed_categories
            )

        # 3. Call LLM to generate response
        system_prompt = (
            "You are the safety fallback agent for IMPERIA.\n"
            "All live financial data providers failed to retrieve information for the stock/company.\n"
            "Generate a helpful, highly cautious research fallback answer based on general macroeconomic, "
            "sector-specific, and financial reasoning.\n\n"
            "CRITICAL SAFETY DIRECTIVES:\n"
            "1. Do NOT invent or estimate live prices, daily percentage moves, market caps, earnings dates, "
            "SEC filing details, or recent news.\n"
            "2. Do NOT fabricate citations or URLs.\n"
            "3. Do NOT say 'today' or 'recently' with specific news/price claims.\n"
            "4. Avoid time-sensitive claims unless they are established, long-term historical facts.\n"
            "5. Use general frameworks (e.g. macro transmission channels, sector sensitivities, common risk factors) "
            "to discuss the sector or general business structure of the company.\n"
            "6. Clearly state what data is missing (e.g. current quotes, latest earnings reports, recent filings).\n"
            "7. Suggest concrete next steps for what the user should verify manually.\n"
            "8. NEVER recommend buying, selling, holding, or changing allocations (no investment advice).\n"
            "9. Output a single JSON object matching the requested schema exactly. Do NOT add any markdown "
            "formatting or explanations outside the JSON object.\n"
        )

        user_payload = {
            "user_question": question,
            "resolved_ticker": ticker_str,
            "resolved_company_name": company_str,
            "intent": intent,
            "partial_evidence_summary": self._summarize_partial_context(context),
            "failed_categories": failed_categories,
            "available_context": context,
            "instructions": [
                "Do not invent live prices, recent headlines, filing details, or financial figures.",
                "Do not fabricate citations.",
                "Use cautious, general research language.",
                "Explain exactly what data is missing.",
                "Provide a useful framework and what the user should verify.",
                "Do not provide buy/sell/hold advice.",
                "Return structured JSON matching the fallback output shape."
            ],
            "expected_schema": {
                "answer": "A detailed, cautious explanation of general factors affecting this stock/topic",
                "key_takeaways": ["Takeaway 1", "Takeaway 2"],
                "what_to_verify": ["Verify 1", "Verify 2"],
                "data_gaps": ["Data gap 1", "Data gap 2"],
                "risks": ["Risk 1", "Risk 2"],
                "follow_up_questions": ["Follow-up 1", "Follow-up 2"]
            }
        }

        try:
            llm_json = client.complete_json(
                system_prompt=system_prompt,
                user_payload=user_payload,
                temperature=0.1,
            )
        except Exception as exc:
            logger.error("LLM fallback call failed: %s", exc)
            return self._build_static_fallback(
                question, ticker_str, company_str, intent, failed_categories
            )

        # 4. Parse & sanitize LLM output
        answer = llm_json.get("answer") or ""
        key_takeaways = llm_json.get("key_takeaways") or []
        what_to_verify = llm_json.get("what_to_verify") or []
        data_gaps = llm_json.get("data_gaps") or []
        risks = llm_json.get("risks") or []
        follow_ups = llm_json.get("follow_up_questions") or []

        # Programmatically sanitize against advice language
        sanitized_json = {
            "answer": answer,
            "key_takeaways": key_takeaways,
            "what_to_verify": what_to_verify,
            "risks": risks,
        }
        violations = validate_no_investment_advice(sanitized_json)
        if violations:
            logger.warning("LLM fallback generated investment advice violations: %s", violations)
            # Basic redaction: clean statements containing buy/sell/hold recommendation phrases
            answer = self._redact_advice(answer)
            key_takeaways = [self._redact_advice(t) for t in key_takeaways if t]

        # Enforce exact warnings and schema invariants
        warnings = [
            "Live data retrieval failed or was insufficient. This fallback answer is generated from general reasoning and should be verified against primary sources."
        ]

        data_quality = DataQuality(
            overall="insufficient",
            missing_sources=failed_categories[:5],
            provider_warnings=warnings,
            warnings=warnings,
            auditor_notes=["Live data retrieval failed. Triggered DeepSeek fallback service."],
            citation_coverage=0.0,
            fabrication_risk="low",
        )

        from tradingagents.utils.formatting import sanitize_response_output
        return sanitize_response_output(
            FallbackResponse(
                ticker=ticker_str,
                company_name=company_str,
                question=question,
                answer=answer,
                key_takeaways=key_takeaways,
                what_to_verify=what_to_verify,
                data_gaps=data_gaps or [f"Missing {cat}" for cat in failed_categories],
                risks=risks,
                follow_up_questions=follow_ups,
                warnings=warnings,
                citations=[],
                data_quality=data_quality,
                not_investment_advice=True,
            )
        )

    def _build_static_fallback(
        self,
        question: str,
        ticker: str | None,
        company_name: str,
        intent: str,
        failed_categories: list[str],
    ) -> FallbackResponse:
        ticker_label = f" ({ticker})" if ticker else ""
        company_label = company_name or ticker or "the company"
        answer = (
            f"Live market, news, and fundamentals data retrieval failed or was insufficient for {company_label}{ticker_label}. "
            "In limited-data fallback mode, we cannot provide real-time updates or specific financial figures. "
            "To analyze this company's prospects, you should evaluate general sector-level dynamics, macro transmission channels "
            "(such as input costs, interest rate sensitivity, and supply chain integrity), and recent regulatory filings."
        )

        key_takeaways = [
            f"Unable to retrieve current price or news data for {company_label}.",
            "Macroeconomic factors and sector-level dynamics should be verified independently.",
            "Verify upcoming earnings dates and SEC filings directly via official channels."
        ]

        what_to_verify = [
            f"Check current price action and trading volume for {ticker or company_label}.",
            "Search for recent press releases or material events on the company's investor relations page.",
            "Review the latest 10-K or 10-Q filings on SEC EDGAR for updated risk factors."
        ]

        warnings = [
            "Live data retrieval failed or was insufficient. This fallback answer is generated from general reasoning and should be verified against primary sources."
        ]

        data_quality = DataQuality(
            overall="insufficient",
            missing_sources=failed_categories[:5],
            provider_warnings=warnings,
            warnings=warnings,
            auditor_notes=["Fallback triggered. Static fallback generated."],
            citation_coverage=0.0,
            fabrication_risk="low",
        )

        from tradingagents.utils.formatting import sanitize_response_output
        return sanitize_response_output(
            FallbackResponse(
                ticker=ticker,
                company_name=company_name,
                question=question,
                answer=answer,
                key_takeaways=key_takeaways,
                what_to_verify=what_to_verify,
                data_gaps=[f"Missing {cat} data" for cat in failed_categories] or ["All data providers failed"],
                risks=["Live data feeds currently unavailable.", "Potential macro headwinds/sector rotation."],
                follow_up_questions=[
                    f"What is the general business model of {company_label}?",
                    "How do interest rate cycles typically affect this sector?",
                    "What are the standard risk factors for companies in this industry?"
                ],
                warnings=warnings,
                citations=[],
                data_quality=data_quality,
                not_investment_advice=True,
            )
        )

    def _summarize_partial_context(self, context: dict[str, Any]) -> str:
        """Create a short description of any partial context we managed to collect."""
        parts = []
        profile = context.get("profile") or {}
        if profile.get("name"):
            parts.append(f"Company Name: {profile.get('name')}")
        if profile.get("sector"):
            parts.append(f"Sector: {profile.get('sector')}")
        if profile.get("industry"):
            parts.append(f"Industry: {profile.get('industry')}")
        return ", ".join(parts) if parts else "No partial data available."

    def _redact_advice(self, text: str) -> str:
        """Remove clear investment recommendations from text."""
        import re
        patterns = [
            r"\b(?:you should|we recommend|i recommend)\s+(?:buy|sell|hold|purchase|buying|selling|holding)\b",
            r"\b(?:strong buy|best stock to buy)\b",
        ]
        cleaned = text
        for pat in patterns:
            cleaned = re.sub(pat, "[redacted recommendation]", cleaned, flags=re.IGNORECASE)
        return cleaned
