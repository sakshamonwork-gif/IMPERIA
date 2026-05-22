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
    "general": [
        "What are the top risks for this ticker?",
        "What do recent earnings suggest?",
        "What are the bull and bear research scenarios?",
    ],
}


# ── Formatting helpers ────────────────────────────────────────────────

def _fmt_price(value: float | int | None) -> str:
    """Format price as $219.51."""
    if value is None:
        return "--"
    return f"${value:,.2f}"


def _fmt_pct(value: float | int | None) -> str:
    """Format percent as +0.52% or -0.52%."""
    if value is None:
        return "--"
    sign = "+" if value >= 0 else ""
    return f"{sign}{value:.2f}%"


def _direction_word(change_pct: float | None) -> str:
    """Return 'up', 'down', or 'flat'."""
    if change_pct is None:
        return "flat"
    if change_pct > 0.01:
        return "up"
    if change_pct < -0.01:
        return "down"
    return "flat"


def _direction_enum(change_pct: float | None) -> str:
    """Return bullish/bearish/neutral for the frontend."""
    if change_pct is None:
        return "neutral"
    if change_pct > 0.01:
        return "bullish"
    if change_pct < -0.01:
        return "bearish"
    return "neutral"


def _magnitude_enum(change_pct: float | None) -> str:
    """Return large/moderate/small based on |change_pct|."""
    if change_pct is None:
        return "small"
    abs_pct = abs(change_pct)
    if abs_pct >= 3.0:
        return "large"
    if abs_pct >= 1.0:
        return "moderate"
    return "small"


def _clean_summary(text: str | None, max_len: int = 150) -> str:
    """Clean and truncate a provider text snippet for display."""
    if not text:
        return ""
    # Remove leading/trailing whitespace, collapse internal whitespace
    cleaned = " ".join(text.split())
    if len(cleaned) > max_len:
        return cleaned[:max_len - 3].rstrip() + "..."
    return cleaned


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

        # --- Extract quote data ---
        quote_data = quote_items[0].data if quote_items else {}
        profile_data = profile_items[0].data if profile_items else {}
        price = quote_data.get("price")
        change_pct = quote_data.get("change_pct")
        company = profile_data.get("name") or company_name_from_plan(plan)
        direction = _direction_word(change_pct)

        # --- Build answer with proper formatting ---
        if price is not None and change_pct is not None:
            answer = (
                f"{company or ticker} ({ticker}) is trading at "
                f"{_fmt_price(price)}, {direction} {_fmt_pct(change_pct)} today. "
            )
        elif price is not None:
            answer = f"{company or ticker} ({ticker}) is trading at {_fmt_price(price)}. "
        else:
            answer = f"Evidence collected for {ticker}. "

        # Add top news headline to answer (cleaned, not raw)
        if news_items:
            top_news_title = _clean_summary(news_items[0].title, max_len=120)
            if top_news_title:
                answer += f"Latest headline: {top_news_title}."

        answer += " This is research information only — not investment advice."

        # --- Key takeaways (synthesized, not raw snippets) ---
        key_takeaways: list[str] = []
        # Price takeaway
        if price is not None and change_pct is not None:
            magnitude = _magnitude_enum(change_pct)
            if magnitude == "large":
                key_takeaways.append(
                    f"{ticker} is seeing a significant {direction} move of {_fmt_pct(change_pct)} today."
                )
            elif magnitude == "moderate":
                key_takeaways.append(
                    f"{ticker} is {direction} {_fmt_pct(change_pct)} today, a moderate move."
                )
            else:
                key_takeaways.append(
                    f"{ticker} is relatively flat today ({_fmt_pct(change_pct)})."
                )

        # News takeaways (clean titles, not raw snippets)
        for news_item in news_items[:3]:
            title = _clean_summary(news_item.title, max_len=120)
            if title:
                key_takeaways.append(f"Recent headline: {title}")

        # Profile takeaway
        if profile_data.get("sector"):
            key_takeaways.append(
                f"Sector: {profile_data['sector']}."
            )

        if not key_takeaways:
            key_takeaways.append(
                "Evidence gathered from available data sources. "
                "Run Deep Search for comprehensive research."
            )

        # --- Movement drivers (with direction/magnitude, no empty bullets) ---
        movement_drivers: list[MovementDriver] = []
        if quote_items and price is not None:
            driver_text = f"{ticker} is trading at {_fmt_price(price)}"
            if change_pct is not None:
                driver_text += f", {direction} {_fmt_pct(change_pct)}"
            market_citations = [c.id for c in citations if c.source_type == "market"][:2]
            movement_drivers.append(
                MovementDriver(
                    label="Price Action",
                    summary=driver_text,
                    driver=driver_text,
                    direction=_direction_enum(change_pct),
                    magnitude=_magnitude_enum(change_pct),
                    evidence=[quote_items[0].summary or driver_text],
                    citations=market_citations,
                    citation_ids=market_citations,
                )
            )

        for news_item in news_items[:3]:
            title = _clean_summary(news_item.title, max_len=120)
            if title:  # Skip if title is empty
                news_cids = [news_item.citation_id] if news_item.citation_id else []
                movement_drivers.append(
                    MovementDriver(
                        label="News",
                        summary=title,
                        driver=title,
                        direction="neutral",
                        magnitude="moderate",
                        evidence=[_clean_summary(news_item.summary, max_len=120)] if news_item.summary else [],
                        citations=news_cids,
                        citation_ids=news_cids,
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

        # --- Scenarios (with thesis/key_factors for frontend) ---
        constructive_drivers = [d.summary for d in movement_drivers if d.direction == "bullish"][:2]
        cautious_drivers = [w for w in warnings[:2]]
        constructive_cids = [c.id for c in citations if c.source_type in {"market", "news"}][:2]

        scenarios: list[Scenario] = [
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

        # --- Follow-up questions ---
        follow_ups = _FOLLOW_UPS.get(plan.intent, _FOLLOW_UPS["general"])

        # --- Data quality ---
        providers_used = list({item.provider for item in evidence if item.provider})
        available_types = set(by_type.keys())
        all_types = {"market", "profile", "news", "macro", "fundamentals", "filings", "earnings", "sentiment", "insider"}
        missing_types = sorted(all_types - available_types)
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


def company_name_from_plan(plan: QueryPlan) -> str:
    return plan.company_name or ""
