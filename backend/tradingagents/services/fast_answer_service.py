"""FastAnswerService -- quick evidence-first research response.

Fast Answer flow:
  user question
    -> ticker resolver
    -> query router
    -> fast evidence bundle    (EvidenceService.build_fast_evidence)
    -> selected intent-specific agents + final synthesis
    -> deterministic quality gate and evidence audit
    -> FastAnswerResponse

FastAnswerService must NEVER call ExpertAgentRuntime.
FastAnswerService must NEVER return a DeepResearchResponse.
"""

from __future__ import annotations

import logging
from typing import Any

from tradingagents.core.query.query_plan import QueryPlan
from tradingagents.core.query.query_router import QueryRoute
from tradingagents.schemas.research import (
    Citation,
    DataQuality,
    FastAnswerResponse,
    FallbackResponse,
    MovementDriver,
    Scenario,
)
from tradingagents.services.evidence_service import EvidenceService
from tradingagents.core.research.fast_agent_runtime import FastAgentResearch, run_fast_selected_agents
from tradingagents.services.ticker_resolver_service import resolve_ticker
from tradingagents.utils.formatting import (
    clean_summary,
    direction_enum,
    direction_word,
    fmt_pct,
    fmt_price,
    magnitude_enum,
    sanitize_response_output,
)

logger = logging.getLogger(__name__)

_EVIDENCE_SVC = EvidenceService()

# Follow-up questions per intent
_FOLLOW_UPS: dict[str, list[str]] = {
    "price_movement": [
        "What are the key risks for this ticker right now?",
        "Which recent news items look most relevant?",
        "What are the constructive and cautious scenarios?",
    ],
    "risk_review": [
        "Which risks show up in recent SEC filings?",
        "How do fundamentals affect the risk picture?",
        "What should I watch next?",
    ],
    "earnings": [
        "How did the company perform last quarter?",
        "What should investors watch before earnings?",
        "What are the biggest earnings risks?",
    ],
    "pre_earnings": [
        "What are the key metrics to watch for?",
        "How has the stock performed around past earnings?",
        "What are the consensus estimates?",
    ],
    "company_overview": [
        "What are the main growth drivers?",
        "What are the biggest risks?",
        "How does valuation compare to peers?",
    ],
    "why_moving": [
        "What are the key risks for this ticker right now?",
        "How does this compare to sector peers?",
        "What do recent SEC filings say?",
        "What are the bull and bear research scenarios?",
    ],
    "price_action": [
        "What news is driving this price move?",
        "What are the fundamentals saying?",
        "What are the top risks?",
    ],
    "latest_news": [
        "How does this news affect the fundamentals?",
        "What do analysts think?",
        "What are the key risks from this news?",
    ],
    "fundamentals_snapshot": [
        "How does the valuation compare to peers?",
        "What is the earnings growth trajectory?",
        "What are the balance sheet risks?",
    ],
    "macro_summary": [
        "How do current macro conditions affect equities?",
        "Which sectors are most sensitive to rate changes?",
        "What are the key macro risks right now?",
    ],
    "macro_impact": [
        "How does this macro trend affect the specific sector?",
        "What are the transmission vectors for this company?",
        "Which defensive positions might offset macro headwinds?",
    ],
    "geopolitical_impact": [
        "Which sectors face the most geopolitical exposure?",
        "What supply chain risks are most acute?",
        "How have similar geopolitical events affected this stock historically?",
    ],
    "filings": [
        "What are the most recent material filings?",
        "Are there any risk factor updates in the latest 10-K?",
        "What do recent 8-K filings disclose?",
    ],
    "comparison": [
        "Which company has stronger fundamentals?",
        "How do valuations compare?",
        "What are the relative growth trajectories?",
    ],
    "valuation": [
        "How does the valuation compare to sector peers?",
        "Is the current multiple justified by growth?",
        "What are the key valuation risks?",
    ],
    "general": [
        "What are the top risks for this ticker?",
        "What do recent earnings suggest?",
        "What are the bull and bear research scenarios?",
    ],
}


# ── Intent-specific synthesizer dispatch ──────────────────────────

_PRICE_INTENTS = {"price_movement", "why_moving", "price_action"}
_MACRO_INTENTS = {"macro_impact", "macro_summary", "geopolitical_impact"}
_FILINGS_INTENTS = {"filings"}
_COMPARISON_INTENTS = {"comparison", "compare_quick"}


class FastAnswerService:
    """Builds a structured fast research response from evidence -- no agent runtime."""

    def __init__(self) -> None:
        self._evidence_svc = _EVIDENCE_SVC

    def run(
        self,
        question: str,
        ticker: str,
        company_name: str = "",
        intent: str = "general",
        time_window: str = "1mo",
    ) -> FastAnswerResponse | FallbackResponse:
        """Build a FastAnswerResponse from evidence only.

        Args:
            question: User question string.
            ticker: Resolved ticker symbol (uppercase).
            company_name: Human-readable company name.
            intent: Routing intent from QueryRouter.
            time_window: Time window string (e.g. "1d", "1mo").

        Returns:
            FastAnswerResponse or FallbackResponse -- always includes not_investment_advice=True.
        """
        try:
            plan = QueryPlan(
                mode="fast",
                intent=intent,
                ticker=ticker,
                company_name=company_name,
                question=question,
                time_window=time_window,
            )
            bundle = self._evidence_svc.build_fast_evidence(plan)

            # Determine failed categories
            failed_categories = []
            has_quote = any(item.source_type == "market" for item in bundle.evidence)
            has_profile = any(item.source_type == "profile" for item in bundle.evidence)
            has_news = any(item.source_type == "news" for item in bundle.evidence)

            if not has_quote:
                failed_categories.append("quote")
            if not has_profile:
                failed_categories.append("profile")
            if not has_news:
                failed_categories.append("news")

            if len(bundle.evidence) == 0 or (not has_quote and not has_news):
                logger.warning(
                    "Fast answer evidence insufficient: evidence_len=%d, has_quote=%s, has_news=%s. Triggering fallback.",
                    len(bundle.evidence), has_quote, has_news
                )
                from tradingagents.services.fallback_service import FallbackService

                available_context = {}
                for item in bundle.evidence:
                    if item.source_type == "profile":
                        available_context["profile"] = item.data
                    elif item.source_type == "market":
                        available_context["quote"] = item.data

                return sanitize_response_output(
                    FallbackService().generate_fallback(
                        question=question,
                        ticker=ticker,
                        company_name=company_name,
                        intent=intent,
                        failed_categories=failed_categories,
                        available_context=available_context,
                    )
                )

            agent_research = run_fast_selected_agents(
                question=question,
                intent=intent,
                evidence_bundle=bundle,
            )
            response = self._synthesize(plan, bundle)
            return sanitize_response_output(self._apply_agent_research_brief(response, agent_research))

        except Exception as exc:
            logger.error("Unexpected error in FastAnswerService.run: %s. Falling back.", exc, exc_info=True)
            from tradingagents.services.fallback_service import FallbackService
            return sanitize_response_output(
                FallbackService().generate_fallback(
                    question=question,
                    ticker=ticker,
                    company_name=company_name,
                    intent=intent,
                    failed_categories=["quote", "profile", "news"],
                )
            )

    def _synthesize(self, plan: QueryPlan, bundle: Any) -> FastAnswerResponse:
        """Route to intent-specific blueprint or fall back to default."""
        if plan.intent in _PRICE_INTENTS:
            return self._synthesize_price_movement(plan, bundle)
        if plan.intent in _MACRO_INTENTS:
            return self._synthesize_macro(plan, bundle)
        if plan.intent in _FILINGS_INTENTS:
            return self._synthesize_filings(plan, bundle)
        if plan.intent in _COMPARISON_INTENTS:
            return self._synthesize_comparison(plan, bundle)
        return self._synthesize_default(plan, bundle)

    # ── Price Movement blueprint ──────────────────────────────────

    def _synthesize_price_movement(self, plan: QueryPlan, bundle: Any) -> FastAnswerResponse:
        """Price Movement: Direct Answer | Price Action | True News Catalysts | Market Context | Core Risks | Sources."""
        ticker, evidence, citations, warnings = self._unpack_bundle(bundle)
        by_type = self._group_evidence(evidence)
        quote_data, profile_data, news_items = self._extract_core(by_type)

        price = quote_data.get("price")
        change_pct = quote_data.get("change_pct")
        company = profile_data.get("name") or company_name_from_plan(plan)
        direction = direction_word(change_pct)

        # --- Direct Answer ---
        answer = self._build_price_answer(company, ticker, price, change_pct, direction)

        # --- True News Catalysts (only items that are genuine news) ---
        catalyst_items = self._filter_catalysts(news_items, ticker, company)
        if catalyst_items:
            top_title = clean_summary(catalyst_items[0].title, max_len=120)
            if top_title:
                answer += f" Latest headline: {top_title}."
        else:
            answer += (
                " The available sources do not show a clear company-specific news catalyst."
                " The move may reflect normal volatility or macro sector rotation."
            )

        answer += " This is research information only — not investment advice."

        # --- Key takeaways ---
        key_takeaways = self._build_price_takeaways(ticker, price, change_pct, catalyst_items, profile_data)

        # --- Movement drivers ---
        movement_drivers = self._build_movement_drivers(ticker, price, change_pct, quote_data, citations, catalyst_items)

        # --- Evidence-gated scenarios (Task 8) ---
        scenarios = self._build_evidence_gated_scenarios(ticker, price, change_pct, catalyst_items, citations, warnings, key_takeaways)

        return self._assemble_response(
            plan, bundle, ticker, company, answer, key_takeaways,
            movement_drivers, scenarios, citations, warnings, evidence,
        )

    # ── Macro / Geopolitical blueprint ────────────────────────────

    def _synthesize_macro(self, plan: QueryPlan, bundle: Any) -> FastAnswerResponse:
        """Macro & Geopolitical Impact: Direct Macro Analysis | Transmission Vectors | Sources."""
        ticker, evidence, citations, warnings = self._unpack_bundle(bundle)
        by_type = self._group_evidence(evidence)
        quote_data, profile_data, news_items = self._extract_core(by_type)
        macro_items = by_type.get("macro", [])

        company = profile_data.get("name") or company_name_from_plan(plan)
        price = quote_data.get("price")
        change_pct = quote_data.get("change_pct")
        sector = profile_data.get("sector", "")

        # --- Direct Macro Analysis ---
        answer = f"Macro context for {company or ticker} ({ticker}). "
        if macro_items:
            macro_data = macro_items[0].data if macro_items else {}
            if macro_data.get("fed_rate") is not None:
                answer += f"Fed funds rate: {macro_data['fed_rate']}%. "
            if macro_data.get("cpi_yoy") is not None:
                answer += f"CPI YoY: {fmt_pct(macro_data['cpi_yoy'], signed=False)}. "
            if macro_data.get("gdp_growth") is not None:
                answer += f"GDP growth: {fmt_pct(macro_data['gdp_growth'], signed=False)}. "
        else:
            answer += "Macro data sources are limited in this evidence set. "

        answer += "This is research information only — not investment advice."

        # --- Transmission vectors ---
        key_takeaways: list[str] = []
        if sector:
            key_takeaways.append(f"Sector: {sector}. Consider sector-specific macro transmission.")
        key_takeaways.append("Transmission vectors to evaluate: input costs, freight, currency exposure, demand pressures.")
        if profile_data.get("industry"):
            key_takeaways.append(f"Industry: {profile_data['industry']}.")
        if price is not None and change_pct is not None:
            key_takeaways.append(f"{ticker} is trading at {fmt_price(price)}, {direction_word(change_pct)} {fmt_pct(change_pct)} today.")

        # --- Defensive / staples risk vector ---
        key_takeaways.append(
            "Defensive/staples exposure: evaluate whether macro headwinds differentially "
            "affect growth vs. value, cyclical vs. defensive positions."
        )

        movement_drivers: list[MovementDriver] = []
        scenarios: list[Scenario] = []

        return self._assemble_response(
            plan, bundle, ticker, company, answer, key_takeaways,
            movement_drivers, scenarios, citations, warnings, evidence,
        )

    # ── Filings blueprint ─────────────────────────────────────────

    def _synthesize_filings(self, plan: QueryPlan, bundle: Any) -> FastAnswerResponse:
        """Filings: Recent Filings Inventory | High-Level Disclosures | Parsing Caveat | Sources."""
        ticker, evidence, citations, warnings = self._unpack_bundle(bundle)
        by_type = self._group_evidence(evidence)
        quote_data, profile_data, news_items = self._extract_core(by_type)
        filing_items = by_type.get("sec_filing", [])

        company = profile_data.get("name") or company_name_from_plan(plan)

        # --- Recent Filings Inventory ---
        answer = f"SEC filings for {company or ticker} ({ticker}). "
        if filing_items:
            answer += f"Found {len(filing_items)} recent filing(s). "
            for fi in filing_items[:3]:
                form = fi.data.get("form_type", fi.source_type)
                desc = clean_summary(fi.title or fi.data.get("description", ""), max_len=80)
                filed = fi.data.get("filed_at", "")
                answer += f"{form}: {desc}"
                if filed:
                    answer += f" (filed {filed})"
                answer += ". "
        else:
            answer += "No recent filings were found in the evidence bundle. "

        answer += "This is research information only — not investment advice."

        # --- Key takeaways ---
        key_takeaways: list[str] = []
        if filing_items:
            key_takeaways.append(f"{len(filing_items)} filing(s) identified in the evidence set.")
            for fi in filing_items[:3]:
                form = fi.data.get("form_type", fi.source_type)
                desc = clean_summary(fi.title or fi.data.get("description", ""), max_len=100)
                key_takeaways.append(f"{form}: {desc}")
        else:
            key_takeaways.append("No recent filings found. Check SEC EDGAR directly for the latest.")

        key_takeaways.append(
            "Caveat: IMPERIA summarizes filing metadata. Full text parsing "
            "of 10-K/10-Q documents requires direct SEC EDGAR access."
        )

        movement_drivers: list[MovementDriver] = []
        scenarios: list[Scenario] = []

        return self._assemble_response(
            plan, bundle, ticker, company, answer, key_takeaways,
            movement_drivers, scenarios, citations, warnings, evidence,
        )

    # ── Comparison blueprint ──────────────────────────────────────

    def _synthesize_comparison(self, plan: QueryPlan, bundle: Any) -> FastAnswerResponse:
        """Comparison Mode: Side-by-side metrics via CompareService."""
        ticker, evidence, citations, warnings = self._unpack_bundle(bundle)
        by_type = self._group_evidence(evidence)
        quote_data, profile_data, news_items = self._extract_core(by_type)

        company = profile_data.get("name") or company_name_from_plan(plan)

        answer = f"Comparison data for {company or ticker} ({ticker}). "
        answer += (
            "For full side-by-side comparison, use the Compare endpoint with multiple tickers. "
            "Fast Answer provides single-ticker evidence only."
        )
        answer += " This is research information only — not investment advice."

        key_takeaways: list[str] = []
        price = quote_data.get("price")
        change_pct = quote_data.get("change_pct")
        if price is not None:
            key_takeaways.append(f"{ticker} is trading at {fmt_price(price)}, {direction_word(change_pct)} {fmt_pct(change_pct)} today.")
        if profile_data.get("sector"):
            key_takeaways.append(f"Sector: {profile_data['sector']}.")
        key_takeaways.append("Run Deep Search for comprehensive multi-ticker comparison.")

        movement_drivers: list[MovementDriver] = []
        scenarios: list[Scenario] = []

        return self._assemble_response(
            plan, bundle, ticker, company, answer, key_takeaways,
            movement_drivers, scenarios, citations, warnings, evidence,
        )

    # ── Default blueprint (preserved original logic) ──────────────

    def _synthesize_default(self, plan: QueryPlan, bundle: Any) -> FastAnswerResponse:
        """Default synthesis for intents without a specialized blueprint."""
        ticker, evidence, citations, warnings = self._unpack_bundle(bundle)
        by_type = self._group_evidence(evidence)
        quote_data, profile_data, news_items = self._extract_core(by_type)

        price = quote_data.get("price")
        change_pct = quote_data.get("change_pct")
        company = profile_data.get("name") or company_name_from_plan(plan)
        direction = direction_word(change_pct)

        # --- Build answer with proper formatting ---
        answer = self._build_price_answer(company, ticker, price, change_pct, direction)

        # Add top news headline to answer (cleaned, not raw)
        if news_items:
            top_news_title = clean_summary(news_items[0].title, max_len=120)
            if top_news_title:
                answer += f" Latest headline: {top_news_title}."

        answer += " This is research information only — not investment advice."

        # --- Key takeaways ---
        key_takeaways: list[str] = []
        if price is not None and change_pct is not None:
            mag = magnitude_enum(change_pct)
            if mag == "large":
                key_takeaways.append(f"{ticker} is seeing a significant {direction} move of {fmt_pct(change_pct)} today.")
            elif mag == "moderate":
                key_takeaways.append(f"{ticker} is {direction} {fmt_pct(change_pct)} today, a moderate move.")
            else:
                key_takeaways.append(f"{ticker} is relatively flat today ({fmt_pct(change_pct)}).")

        for news_item in news_items[:3]:
            title = clean_summary(news_item.title, max_len=120)
            if title:
                key_takeaways.append(f"Recent headline: {title}")

        if profile_data.get("sector"):
            key_takeaways.append(f"Sector: {profile_data['sector']}.")

        if not key_takeaways:
            key_takeaways.append("Evidence gathered from available data sources. Run Deep Search for comprehensive research.")

        # --- Movement drivers ---
        movement_drivers = self._build_movement_drivers(ticker, price, change_pct, quote_data, citations, news_items)

        # --- Evidence-gated scenarios ---
        catalyst_items = self._filter_catalysts(news_items, ticker, company)
        scenarios = self._build_evidence_gated_scenarios(ticker, price, change_pct, catalyst_items, citations, warnings, key_takeaways)

        return self._assemble_response(
            plan, bundle, ticker, company, answer, key_takeaways,
            movement_drivers, scenarios, citations, warnings, evidence,
        )

    # ── Shared helpers ────────────────────────────────────────────

    @staticmethod
    def _unpack_bundle(bundle: Any) -> tuple[str, list[Any], list[Citation], list[str]]:
        """Extract common fields from the evidence bundle."""
        return bundle.ticker, list(bundle.evidence), list(bundle.citations), list(bundle.warnings)

    @staticmethod
    def _group_evidence(evidence: list[Any]) -> dict[str, list[Any]]:
        """Group evidence items by source_type."""
        by_type: dict[str, list[Any]] = {}
        for item in evidence:
            by_type.setdefault(item.source_type, []).append(item)
        return by_type

    @staticmethod
    def _extract_core(by_type: dict[str, list[Any]]) -> tuple[dict, dict, list[Any]]:
        """Extract quote, profile, and news from grouped evidence."""
        quote_items = by_type.get("market", [])
        profile_items = by_type.get("profile", [])
        news_items = by_type.get("news", [])
        quote_data = quote_items[0].data if quote_items else {}
        profile_data = profile_items[0].data if profile_items else {}
        return quote_data, profile_data, news_items

    @staticmethod
    def _build_price_answer(company: str, ticker: str, price: Any, change_pct: Any, direction: str) -> str:
        """Build the opening price sentence."""
        if price is not None and change_pct is not None:
            return (
                f"{company or ticker} ({ticker}) is trading at "
                f"{fmt_price(price)}, {direction} {fmt_pct(change_pct)} today."
            )
        if price is not None:
            return f"{company or ticker} ({ticker}) is trading at {fmt_price(price)}."
        return f"Evidence collected for {ticker}."

    @staticmethod
    def _filter_catalysts(news_items: list[Any], ticker: str, company: str) -> list[Any]:
        """Filter news items to only genuine catalysts (not generic pages).

        Uses classify_source_item from relevance module when available,
        otherwise falls back to basic filtering.
        """
        try:
            from tradingagents.utils.relevance import classify_source_item
            catalysts = []
            for item in news_items:
                item_dict = {
                    "title": item.title or "",
                    "summary": item.summary or "",
                    "url": item.url or "",
                    "source": item.provider,
                }
                classified = classify_source_item(item_dict, ticker, company, "")
                if classified.get("is_news_catalyst", True):
                    catalysts.append(item)
            return catalysts
        except (ImportError, AttributeError):
            # Fallback: return all news items
            return list(news_items)

    def _build_price_takeaways(
        self, ticker: str, price: Any, change_pct: Any,
        catalyst_items: list[Any], profile_data: dict,
    ) -> list[str]:
        """Build key_takeaways list for price movement intents."""
        key_takeaways: list[str] = []
        if price is not None and change_pct is not None:
            mag = magnitude_enum(change_pct)
            direction = direction_word(change_pct)
            if mag == "large":
                key_takeaways.append(f"{ticker} is seeing a significant {direction} move of {fmt_pct(change_pct)} today.")
            elif mag == "moderate":
                key_takeaways.append(f"{ticker} is {direction} {fmt_pct(change_pct)} today, a moderate move.")
            else:
                key_takeaways.append(f"{ticker} is relatively flat today ({fmt_pct(change_pct)}).")

        for item in catalyst_items[:3]:
            title = clean_summary(item.title, max_len=120)
            if title:
                key_takeaways.append(f"News catalyst: {title}")

        if not catalyst_items:
            key_takeaways.append("No clear company-specific news catalyst identified in available sources.")

        if profile_data.get("sector"):
            key_takeaways.append(f"Sector: {profile_data['sector']}.")

        if not key_takeaways:
            key_takeaways.append("Evidence gathered from available data sources. Run Deep Search for comprehensive research.")

        return key_takeaways

    def _build_movement_drivers(
        self, ticker: str, price: Any, change_pct: Any,
        quote_data: dict, citations: list[Citation], news_items: list[Any],
    ) -> list[MovementDriver]:
        """Build movement drivers list."""
        movement_drivers: list[MovementDriver] = []
        if price is not None:
            driver_text = f"{ticker} is trading at {fmt_price(price)}"
            if change_pct is not None:
                driver_text += f", {direction_word(change_pct)} {fmt_pct(change_pct)}"
            market_citations = [c.id for c in citations if c.source_type == "market"][:2]
            movement_drivers.append(
                MovementDriver(
                    label="Price Action",
                    summary=driver_text,
                    driver=driver_text,
                    direction=direction_enum(change_pct),
                    magnitude=magnitude_enum(change_pct),
                    evidence=[driver_text],
                    citations=market_citations,
                    citation_ids=market_citations,
                )
            )

        for news_item in news_items[:3]:
            title = clean_summary(news_item.title, max_len=120)
            if title:
                news_cids = [news_item.citation_id] if news_item.citation_id else []
                movement_drivers.append(
                    MovementDriver(
                        label="News",
                        summary=title,
                        driver=title,
                        direction="neutral",
                        magnitude="moderate",
                        evidence=[clean_summary(news_item.summary, max_len=120)] if news_item.summary else [],
                        citations=news_cids,
                        citation_ids=news_cids,
                    )
                )
        return movement_drivers

    def _build_evidence_gated_scenarios(
        self, ticker: str, price: Any, change_pct: Any,
        catalyst_items: list[Any], citations: list[Citation],
        warnings: list[str], key_takeaways: list[str],
    ) -> list[Scenario]:
        """Build scenarios only if concrete evidence supports them (Task 8).

        If evidence is insufficient, return empty list and add advisory to takeaways.
        """
        has_momentum = price is not None and change_pct is not None and abs(change_pct) >= 0.5
        has_catalysts = len(catalyst_items) >= 1

        if not has_momentum and not has_catalysts:
            # Evidence insufficient — suppress scenarios, add advisory
            key_takeaways.append(
                "Evidence is insufficient to construct research scenarios. "
                f"Watch for: upcoming earnings, SEC filings, and sector trends for {ticker}."
            )
            return []

        # Build evidence-supported scenarios
        constructive_drivers = []
        if has_momentum and change_pct is not None and change_pct > 0:
            constructive_drivers.append(f"Positive momentum: {fmt_pct(change_pct)} move")
        for item in catalyst_items[:2]:
            title = clean_summary(item.title, max_len=80)
            if title:
                constructive_drivers.append(title)

        cautious_drivers = [w for w in warnings[:2]]
        if has_momentum and change_pct is not None and change_pct < 0:
            cautious_drivers.insert(0, f"Negative momentum: {fmt_pct(change_pct)} move")

        constructive_cids = [c.id for c in citations if c.source_type in {"market", "news"}][:2]

        return [
            Scenario(
                label="Constructive case",
                summary=f"Positive momentum and news catalysts could support continued interest in {ticker}.",
                thesis=f"Positive momentum and news catalysts could support continued interest in {ticker}.",
                key_factors=constructive_drivers if constructive_drivers else [f"Price momentum for {ticker}"],
                drivers=constructive_drivers,
                citations=constructive_cids,
                citation_ids=constructive_cids,
            ),
            Scenario(
                label="Cautious case",
                summary=f"Data gaps or adverse news could pressure {ticker}. Verify cited sources before forming a view.",
                thesis=f"Data gaps or adverse news could pressure {ticker}. Verify cited sources before forming a view.",
                key_factors=cautious_drivers if cautious_drivers else ["Limited data coverage"],
                drivers=cautious_drivers,
                citations=[],
                citation_ids=[],
            ),
            Scenario(
                label="Base case",
                summary="Evidence is mixed or incomplete. Cross-reference all cited sources before drawing conclusions.",
                thesis="Evidence is mixed or incomplete. Cross-reference all cited sources before drawing conclusions.",
                key_factors=["Mixed evidence from available sources"],
                drivers=[],
                citations=[],
                citation_ids=[],
            ),
        ]

    def _assemble_response(
        self,
        plan: QueryPlan,
        bundle: Any,
        ticker: str,
        company: str,
        answer: str,
        key_takeaways: list[str],
        movement_drivers: list[MovementDriver],
        scenarios: list[Scenario],
        citations: list[Citation],
        warnings: list[str],
        evidence: list[Any],
    ) -> FastAnswerResponse:
        """Build the final FastAnswerResponse with data quality assessment."""
        from tradingagents.services.chart_payloads import empty_chart_payload

        charts = [empty_chart_payload(ticker, plan.time_window)]

        # --- Risks ---
        risks: list[str] = [
            "Market data may be delayed; verify before acting.",
            "Evidence coverage depends on available data sources.",
        ]
        if warnings:
            risks.append(f"Data quality note: {warnings[0]}")

        # --- Follow-up questions ---
        follow_ups = _FOLLOW_UPS.get(plan.intent, _FOLLOW_UPS["general"])

        # --- Data quality ---
        by_type: dict[str, list[Any]] = {}
        for item in evidence:
            by_type.setdefault(item.source_type, []).append(item)

        providers_used = list({item.provider for item in evidence if item.provider})
        all_types = {"market", "profile", "news", "macro", "fundamentals", "filings", "earnings", "sentiment", "insider"}
        missing_types = sorted(all_types - set(by_type.keys()))
        missing_source_notes = [f"{t} unavailable" for t in missing_types]
        citation_count = len(citations)
        evidence_count = len(evidence)
        coverage = min(1.0, citation_count / max(1, evidence_count))

        data_quality = DataQuality(
            overall="good" if len(evidence) >= 3 and not warnings else "partial",
            missing_sources=missing_source_notes[:5],
            providers_used=providers_used[:10],
            provider_warnings=warnings[:3],
            warnings=warnings[:3],
            auditor_notes=["Fast Answer uses lightweight evidence synthesis — no agent runtime."],
            citation_coverage=round(coverage, 2),
            fabrication_risk="low",
        )

        return FastAnswerResponse(
            ticker=ticker,
            company_name=company or "",
            question=plan.question,
            answer=answer,
            key_takeaways=key_takeaways,
            movement_drivers=movement_drivers,
            charts=charts,
            risks=risks,
            scenarios=scenarios,
            citations=citations,
            follow_up_questions=follow_ups,
            warnings=warnings,
            data_quality=data_quality,
        )

    def _apply_agent_research_brief(
        self,
        response: FastAnswerResponse,
        agent_research: FastAgentResearch,
    ) -> FastAnswerResponse:
        """Overlay selected-agent final synthesis onto the FastAnswerResponse shape."""
        final_report = agent_research.final_report or {}
        audit_result = agent_research.audit_result or {}
        if not final_report:
            return response.model_copy(
                update={"warnings": sorted(set(response.warnings + agent_research.warnings))}
            )

        fabricated = [str(cid) for cid in audit_result.get("fabricated_citation_ids", []) if cid]
        advice_violations = [str(v) for v in audit_result.get("advice_language_violations", []) if v]
        if fabricated or advice_violations:
            warnings = sorted(
                set(
                    response.warnings
                    + agent_research.warnings
                    + ["fast_agent_synthesis_rejected_by_auditor"]
                )
            )
            return response.model_copy(update={"warnings": warnings})

        answer = (
            final_report.get("direct_answer")
            or final_report.get("executive_summary")
            or final_report.get("summary")
            or response.answer
        )
        answer = _ensure_research_only_footer(str(answer))

        key_takeaways = _brief_takeaways(final_report, response.key_takeaways)
        risks = _string_list(final_report.get("key_risks") or final_report.get("risks")) or response.risks
        scenarios = _brief_scenarios(final_report, response.scenarios)
        follow_ups = _string_list(final_report.get("follow_up_questions")) or response.follow_up_questions

        warnings = sorted(
            set(
                response.warnings
                + agent_research.warnings
                + [
                    f"fast_selected_agents:{','.join(agent_research.selected_agents)}",
                ]
            )
        )

        data_quality = response.data_quality.model_copy(
            update={
                "auditor_notes": sorted(
                    set(
                        response.data_quality.auditor_notes
                        + [
                            "Fast Answer used selected specialist agents plus deterministic evidence audit.",
                            audit_result.get("summary", ""),
                        ]
                    )
                    - {""}
                ),
                "provider_warnings": sorted(set(response.data_quality.provider_warnings + warnings[:3])),
                "warnings": warnings[:5],
                "citation_coverage": audit_result.get("citation_coverage", response.data_quality.citation_coverage),
                "fabrication_risk": "low" if not fabricated else "high",
            }
        )

        return response.model_copy(
            update={
                "answer": answer,
                "key_takeaways": key_takeaways,
                "risks": risks[:6],
                "scenarios": scenarios,
                "follow_up_questions": follow_ups[:5],
                "warnings": warnings,
                "data_quality": data_quality,
            }
        )


def company_name_from_plan(plan: QueryPlan) -> str:
    return plan.company_name or ""


def _ensure_research_only_footer(text: str) -> str:
    lower = text.lower()
    if "not investment advice" in lower or "research information only" in lower:
        return text
    return f"{text} This is research information only -- not investment advice."


def _brief_takeaways(final_report: dict[str, Any], fallback: list[str]) -> list[str]:
    takeaways: list[str] = []
    for key in ("what_happened", "price_action", "fundamentals_context", "macro_context", "earnings_context", "filings_context"):
        value = final_report.get(key)
        if isinstance(value, str) and value.strip():
            takeaways.append(clean_summary(value, max_len=220))
    takeaways.extend(_string_list(final_report.get("key_drivers"))[:3])
    takeaways.extend(_claim_texts(final_report.get("key_findings"))[:3])
    result = [item for item in takeaways if item]
    return list(dict.fromkeys(result or fallback))[:8]


def _brief_scenarios(final_report: dict[str, Any], fallback: list[Scenario]) -> list[Scenario]:
    scenarios: list[Scenario] = []
    for label, key in (
        ("Constructive case", "bull_case"),
        ("Base case", "base_case"),
        ("Cautious case", "bear_case"),
    ):
        scenario = _scenario_from_value(label, final_report.get(key))
        if scenario:
            scenarios.append(scenario)
    return scenarios or fallback


def _scenario_from_value(label: str, value: Any) -> Scenario | None:
    if isinstance(value, str):
        summary = clean_summary(value, max_len=260)
        return Scenario(label=label, summary=summary, thesis=summary, key_factors=[], drivers=[], citations=[], citation_ids=[]) if summary else None
    if not isinstance(value, dict):
        return None
    summary = clean_summary(
        value.get("thesis_summary") or value.get("summary") or value.get("thesis") or "",
        max_len=260,
    )
    factors = _claim_texts(value.get("supporting_claims") or value.get("supporting_evidence") or value.get("key_factors"))
    citations = _string_list(value.get("citation_ids") or value.get("citations"))
    return Scenario(
        label=label,
        summary=summary or label,
        thesis=summary or label,
        key_factors=factors[:4],
        drivers=factors[:4],
        citations=citations[:4],
        citation_ids=citations[:4],
    )


def _claim_texts(items: Any) -> list[str]:
    if not isinstance(items, list):
        return []
    result: list[str] = []
    for item in items:
        if isinstance(item, str):
            result.append(clean_summary(item, max_len=220))
        elif isinstance(item, dict):
            text = item.get("claim") or item.get("summary") or item.get("description") or item.get("title")
            if text:
                result.append(clean_summary(str(text), max_len=220))
    return [item for item in result if item]


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    result: list[str] = []
    for item in value:
        if isinstance(item, str) and item.strip():
            result.append(clean_summary(item, max_len=220))
        elif isinstance(item, dict):
            text = item.get("summary") or item.get("claim") or item.get("description") or item.get("title")
            if text:
                result.append(clean_summary(str(text), max_len=220))
    return [item for item in result if item]
