"""FastAnswerService -- quick evidence-first research response.

Fast Answer flow:
  user question
    -> ticker resolver
    -> query router
    -> fast evidence bundle    (EvidenceService.build_fast_evidence)
    -> lightweight synthesis   (deterministic, no agent runtime)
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
    MovementDriver,
    Scenario,
)
from tradingagents.services.evidence_service import EvidenceService
from tradingagents.services.ticker_resolver_service import resolve_ticker

logger = logging.getLogger(__name__)

_EVIDENCE_SVC = EvidenceService()

# Follow-up questions per intent
_FOLLOW_UPS: dict[str, list[str]] = {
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
    "general": [
        "What are the top risks for this ticker?",
        "What do recent earnings suggest?",
        "What are the bull and bear research scenarios?",
    ],
}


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
    ) -> FastAnswerResponse:
        """Build a FastAnswerResponse from evidence only.

        Args:
            question: User question string.
            ticker: Resolved ticker symbol (uppercase).
            company_name: Human-readable company name.
            intent: Routing intent from QueryRouter.
            time_window: Time window string (e.g. "1d", "1mo").

        Returns:
            FastAnswerResponse -- always includes not_investment_advice=True.
        """
        plan = QueryPlan(
            mode="fast",
            intent=intent,
            ticker=ticker,
            company_name=company_name,
            question=question,
            time_window=time_window,
        )
        bundle = self._evidence_svc.build_fast_evidence(plan)
        return self._synthesize(plan, bundle)

    def _synthesize(self, plan: QueryPlan, bundle: Any) -> FastAnswerResponse:
        """Convert an EvidenceBundle into a FastAnswerResponse."""
        from tradingagents.services.chart_payloads import price_history_to_chart_payload, empty_chart_payload

        ticker = bundle.ticker
        evidence = bundle.evidence
        citations = list(bundle.citations)
        warnings = list(bundle.warnings)

        # Separate evidence items by type
        by_type: dict[str, list[Any]] = {}
        for item in evidence:
            by_type.setdefault(item.source_type, []).append(item)

        quote_items = by_type.get("market", [])
        profile_items = by_type.get("profile", [])
        news_items = by_type.get("news", [])

        # --- Build answer ---
        quote_data = quote_items[0].data if quote_items else {}
        profile_data = profile_items[0].data if profile_items else {}
        price = quote_data.get("price")
        change_pct = quote_data.get("change_pct")
        company = profile_data.get("name") or company_name_from_plan(plan)
        direction = "up" if (change_pct or 0) > 0 else "down" if (change_pct or 0) < 0 else "unchanged"

        if price is not None and change_pct is not None:
            answer = (
                f"{company or ticker} ({ticker}) is trading at {price}, "
                f"{direction} {abs(change_pct):.2f}% today. "
            )
        elif price is not None:
            answer = f"{company or ticker} ({ticker}) is trading at {price}. "
        else:
            answer = f"Evidence collected for {ticker}. "

        # Add top news headline to answer
        if news_items:
            top_news_title = news_items[0].title or ""
            if top_news_title:
                answer += f"Latest news: {top_news_title}."

        answer += " This is research information only -- not investment advice."

        # --- Key takeaways ---
        key_takeaways: list[str] = []
        for item in evidence[:6]:
            if item.summary:
                key_takeaways.append(item.summary[:120])

        # --- Movement drivers ---
        movement_drivers: list[MovementDriver] = []
        if quote_items and price is not None:
            driver_summary = f"{ticker} price: {price}"
            if change_pct is not None:
                driver_summary += f", {direction} {abs(change_pct):.2f}%"
            movement_drivers.append(
                MovementDriver(
                    label="Price Action",
                    summary=driver_summary,
                    evidence=[quote_items[0].summary or driver_summary],
                    citations=[c.id for c in citations if c.source_type == "market"][:2],
                )
            )
        for news_item in news_items[:3]:
            title = news_item.title or ""
            if title:
                movement_drivers.append(
                    MovementDriver(
                        label="News",
                        summary=title[:120],
                        evidence=[news_item.summary or ""][:1],
                        citations=[news_item.citation_id] if news_item.citation_id else [],
                    )
                )

        # --- Charts (empty; chart data can be added by stock_service) ---
        charts = [empty_chart_payload(ticker, plan.time_window)]

        # --- Risks ---
        risks: list[str] = [
            "Market data may be delayed; verify before acting.",
            "Evidence coverage depends on available data sources.",
        ]
        if warnings:
            risks.append(f"Data quality note: {warnings[0]}")

        # --- Scenarios ---
        scenarios: list[Scenario] = [
            Scenario(
                label="Constructive case",
                summary=f"Positive price momentum and news catalysts could support continued interest in {ticker}.",
                drivers=[d.summary for d in movement_drivers if "Price" in d.label][:2],
                citations=[c.id for c in citations if c.source_type in {"market", "news"}][:2],
            ),
            Scenario(
                label="Cautious case",
                summary=f"Data gaps or adverse news could pressure {ticker}. Verify cited sources before forming a view.",
                drivers=[w for w in warnings[:2]],
                citations=[],
            ),
            Scenario(
                label="Base case",
                summary="Evidence is mixed or incomplete. Cross-reference all cited sources before drawing conclusions.",
                drivers=[],
                citations=[],
            ),
        ]

        # --- Follow-up questions ---
        follow_ups = _FOLLOW_UPS.get(plan.intent, _FOLLOW_UPS["general"])

        # --- Data quality ---
        data_quality = DataQuality(
            overall="good" if len(evidence) >= 3 and not warnings else "partial",
            provider_warnings=warnings[:3],
            auditor_notes=["Fast Answer uses lightweight evidence synthesis -- no agent runtime."],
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


def company_name_from_plan(plan: QueryPlan) -> str:
    return plan.company_name or ""
