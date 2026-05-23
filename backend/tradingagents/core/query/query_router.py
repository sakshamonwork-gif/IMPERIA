"""QueryRouter -- deterministic intent classification and mode selection.

Routes a user question to Fast Answer or Deep Search mode based on keyword
signals. The router is fully deterministic and never calls an LLM. LLM
enhancement can be layered on top in a future phase.

Fast Answer intents (no agent runtime required):
  price_action, why_moving, latest_news, earnings_date, earnings_snapshot,
  fundamentals_snapshot, risks_snapshot, sentiment_snapshot, market_summary,
  compare_quick, screener, macro_summary

Deep Search intents (agent runtime required):
  deep_research, full_report, bull_bear_thesis, risk_report, earnings_deep_dive,
  filing_deep_dive, valuation_analysis, scenario_analysis, macro_exposure,
  sentiment_analysis, insider_institutional_analysis, compare_deep,
  pre_earnings, macro_impact, geopolitical_impact
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# ---------------------------------------------------------------------------
# Output model
# ---------------------------------------------------------------------------

_ModeType = Literal["fast", "deep"]


class QueryRoute(BaseModel):
    """Routing decision output from QueryRouter."""

    model_config = ConfigDict(extra="forbid")

    mode: _ModeType = "fast"
    intent: str = "general"
    tickers: list[str] = Field(default_factory=list)
    company_names: list[str] = Field(default_factory=list)
    time_window: str = "1mo"
    requires_agents: bool = False
    required_sources: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    reason: str = ""


# ---------------------------------------------------------------------------
# Keyword tables
# ---------------------------------------------------------------------------

# Phrases that force Deep Search mode
_DEEP_TRIGGERS: list[str] = [
    r"\bdeep\b",
    r"\bfull report\b",
    r"\bcomprehensive\b",
    r"\bthesis\b",
    r"\bbull\s*(?:and|&|vs\.?|or|/)\s*bear\b",
    r"\bbull case\b",
    r"\bbear case\b",
    r"\brisk report\b",
    r"\bdetailed analysis\b",
    r"\bin-?depth\b",
    r"\bdeep dive\b",
    r"\bfull analysis\b",
    r"\bscenario analysis\b",
    r"\bvaluation analysis\b",
    r"\bmacro exposure\b",
    r"\binsider\b",
    r"\binstitutional\b",
    r"\bfiling analysis\b",
    r"\bearnings deep\b",
    r"\bsocial sentiment analysis\b",
]

# Intent patterns: (regex, intent_name, mode, required_sources, time_window_hint)
# IMPORTANT: More specific patterns must come BEFORE generic catch-alls.
_INTENT_RULES: list[tuple[str, str, _ModeType, list[str], str]] = [
    # --- Specific intents first (prevent shadowing by generic patterns) ---

    # Comparison -- multi-ticker queries with "vs", "and", "versus", "compare"
    (r"\bcompare\b.*\b(?:and|vs\.?|versus)\b|\bvs\.?\s+\w+\b|\bversus\b|\b\w+\s+(?:vs\.?|versus)\s+\w+\b", "comparison", "fast", ["market", "fundamentals"], "1mo"),

    # Macro & Geopolitical (deep intents)
    (r"\bmacro\s+impact\b|\binterest\s+rate\b|\brates?\s+impact\b|\bfed\b.*\b(?:impact|effect|affect)\b", "macro_impact", "deep", ["macro", "market", "fundamentals"], "1y"),
    (r"\bwar\b|\bgeopolitical\b|\bconflict\b|\bsanctions?\b|\btariffs?\b|\bsupply\s+chain\b|\bmiddle\s+east\b|\btrade\s+war\b", "geopolitical_impact", "deep", ["macro", "news", "fundamentals", "risk"], "3mo"),

    # Macro summary (fast intent for standalone macro queries)
    (r"\b(?:inflation|interest\s+rates?|rates|gdp|unemployment|dollar|usd|macroeconomic|macro\s+(?:outlook|conditions?|environment))\b", "macro_summary", "fast", ["macro", "market"], "1mo"),

    # Filings (deep)
    (r"\bfilings?\b|\bsec\b|\b10-k\b|\b10-q\b|\b8-k\b|\bannual\s+report\b", "filings", "deep", ["filings"], "1y"),

    # Earnings (deep pre-earnings, fast for date/snapshot)
    (r"\bpre[-\s]?earnings\b|\bbefore\s+earnings\b|\banaly[sz]e\s+\w+\s+before\s+earnings\b", "pre_earnings", "deep", ["earnings", "fundamentals", "news"], "3mo"),
    (r"\bearnings\s+date\b|\bnext\s+earnings\b|\bwhen\s+(?:does|is)\s+\w+\s+(?:report|reporting)\b", "earnings", "fast", ["earnings"], "1mo"),
    (r"\b(?:EPS|guidance|quarterly\s+results?|annual\s+results?)\b|\bearnings\s+(?:snap|sum|over|quick|last)\b|\blast\s+(?:quarter|q[1-4])\s+earnings\b", "earnings", "fast", ["earnings"], "3mo"),

    # Valuation (deep)
    (r"\bvaluation\b|\bvalued\b|\bmultiple\b|\bp\/e\b|\bpe ratio\b|\bexpensive\b|\bcheap\b", "valuation", "deep", ["fundamentals", "market", "profile"], "3mo"),

    # Risk review (fast)
    (r"\bbiggest\s+risks?\b|\btop\s+risks?\b|\bmain\s+risks?\b|\brisk\s+review\b", "risk_review", "fast", ["fundamentals", "news", "filings"], "1mo"),

    # --- Product-facing normal-investor intents ---
    (r"\bwhy\s+(?:is\s+)?(?:\w+\s+)?(?:moving|up|down|dropping|rising|falling|surging|rallying|crashing)\b|\bwhat\s+happened\s+to\b", "price_movement", "fast", ["market", "news"], "1d"),
    (r"\bcompany\s+overview\b|\bwhat\s+does\s+\w+\s+do\b|\boverview\s+of\b", "company_overview", "fast", ["profile", "fundamentals"], "1mo"),

    # --- Fast intents ---
    (r"\bwhy\s+(?:is\s+)?(?:\w+\s+)?(?:moving|up|down|dropping|rising|falling|surging|rallying|crashing)\b", "why_moving", "fast", ["market", "news"], "1d"),
    (r"\bprice\s+action\b", "price_action", "fast", ["market"], "1d"),
    (r"\bcurrent\s+price\b|\bstock\s+price\b|\btrading\s+at\b|\bquote\b", "price_action", "fast", ["market"], "1d"),
    (r"\blatest\s+news\b|\brecent\s+news\b|\bnews\s+for\b|\bnews\s+about\b|\bheadlines\b", "latest_news", "fast", ["news"], "3d"),
    (r"\bearnings\s+date\b|\bnext\s+earnings\b|\bwhen\s+(?:does|is)\s+\w+\s+(?:report|reporting)\b", "earnings_date", "fast", ["earnings"], "1mo"),
    (r"\bearnings\s+(?:snap|sum|over|quick|last)\b|\blast\s+(?:quarter|q[1-4])\s+earnings\b", "earnings_snapshot", "fast", ["earnings"], "3mo"),
    (r"\bfundamentals?\s*(?:snap|over|quick|summary)\b|\bp\/e\b|\bpe ratio\b|\bmarket cap\b|\brevenue\b", "fundamentals_snapshot", "fast", ["fundamentals"], "1mo"),
    (r"\brisk[s]?\s*(?:snap|sum|over|quick)\b|\btop risks?\b|\bmain risks?\b", "risks_snapshot", "fast", ["fundamentals", "market"], "1mo"),
    (r"\bsentiment\s*(?:snap|sum|over|quick)\b|\bmarket mood\b|\bhow.*sentiment\b", "sentiment_snapshot", "fast", ["sentiment", "news"], "1d"),
    (r"\bmarket\s+summary\b|\bmarket\s+overview\b|\bmarket\s+today\b|\boverall\s+market\b", "market_summary", "fast", ["macro", "market"], "1d"),
    (r"\bcompare\b.*\band\b|\bvs\.?\s+\w+\b|\bversus\b", "compare_quick", "fast", ["market", "fundamentals"], "1mo"),
    (r"\bscreen\b|\bfind\s+stocks?\b|\blist\s+stocks?\b|\bfilter\s+stocks?\b", "screener", "fast", ["market"], "1d"),
    # --- Deep intents ---
    (r"\bdeep\s+research\b|\bfull\s+report\b|\bcomprehensive\s+(?:research|analysis|report)\b", "deep_research", "deep", ["market", "news", "fundamentals", "macro", "filings", "earnings", "sentiment", "insider"], "3mo"),
    (r"\bbull\s*(?:and|&|\/)\s*bear\b|\bbull.*bear\s+thesis\b|\bthesis\b", "bull_bear_thesis", "deep", ["market", "news", "fundamentals", "macro"], "3mo"),
    (r"\brisk\s+report\b|\bdetailed\s+risk\b|\bfull\s+risk\s+analysis\b", "risk_report", "deep", ["market", "fundamentals", "macro", "filings"], "3mo"),
    (r"\bearnings\s+deep\s+dive\b|\bearnings\s+analysis\b|\bearnings\s+trend\b", "earnings_deep_dive", "deep", ["earnings", "fundamentals"], "1y"),
    (r"\bfiling\s+analysis\b|\bsec\s+filing\b|\bregulatory\b", "filing_deep_dive", "deep", ["filings"], "1y"),
    (r"\bvaluation\s+analysis\b|\bfull\s+valuation\b|\bvalue\s+the\s+stock\b", "valuation_analysis", "deep", ["fundamentals", "market"], "3mo"),
    (r"\bscenario\s+analysis\b|\bscenario\s+framework\b", "scenario_analysis", "deep", ["market", "fundamentals", "macro"], "3mo"),
    (r"\bmacro\s+exposure\b|\bmacro\s+impact\b|\binterest\s+rate\s+sensitivity\b", "macro_exposure", "deep", ["macro", "fundamentals"], "1y"),
    (r"\bsentiment\s+analysis\b|\bsocial\s+sentiment\b|\bmarket\s+sentiment\s+analysis\b", "sentiment_analysis", "deep", ["sentiment", "news"], "1mo"),
    (r"\binsider\s+(?:activity|trading|analysis)\b|\binstitutional\s+(?:holders?|activity)\b", "insider_institutional_analysis", "deep", ["insider"], "3mo"),
    (r"\bcompare\s+deep\b|\bdeep\s+compare\b|\bdetailed\s+comparison\b", "compare_deep", "deep", ["market", "fundamentals", "earnings"], "3mo"),
]

# Time window keywords
_WINDOW_MAP: list[tuple[str, str]] = [
    (r"\btoday\b|\bintraday\b|\b1\s*d(?:ay)?\b", "1d"),
    (r"\bthis\s+week\b|\bpast\s+week\b|\b5\s*d(?:ay)s?\b|\bweekly\b", "5d"),
    (r"\bthis\s+month\b|\bmonthly\b|\b1\s*mo(?:nth)?\b", "1mo"),
    (r"\bquarterly\b|\bthis\s+quarter\b|\b3\s*mo(?:nth)s?\b|\bq[1-4]\b", "3mo"),
    (r"\b6\s*mo(?:nth)s?\b|\bhalf\s+year\b", "6mo"),
    (r"\bthis\s+year\b|\byear\s+to\s+date\b|\bytd\b|\b1\s*yr?\b", "1y"),
    (r"\b5\s*yr?s?\b|\bfive\s+years?\b", "5y"),
]

_DEEP_RE = [re.compile(p, re.IGNORECASE) for p in _DEEP_TRIGGERS]
_INTENT_RE = [(re.compile(pattern, re.IGNORECASE), intent, mode, sources, window) for pattern, intent, mode, sources, window in _INTENT_RULES]
_WINDOW_RE = [(re.compile(pattern, re.IGNORECASE), window) for pattern, window in _WINDOW_MAP]


class QueryRouter:
    """Deterministic question -> QueryRoute classifier."""

    def route(
        self,
        question: str,
        *,
        ticker: str | None = None,
        mode_hint: str | None = None,
        company_name: str | None = None,
    ) -> QueryRoute:
        """Route a user question to the appropriate mode and intent.

        Args:
            question: The raw user question string.
            ticker: Pre-resolved ticker symbol (if known).
            mode_hint: Explicit mode override ("fast" or "deep").
            company_name: Company name corresponding to ticker.

        Returns:
            QueryRoute with mode, intent, required_sources, etc.
        """
        q = question.strip()
        lower = q.lower()

        # Explicit mode override always wins
        if mode_hint in {"deep", "deep_search"}:
            forced_deep = True
        else:
            forced_deep = any(r.search(lower) for r in _DEEP_RE)

        # Detect time window from question
        time_window = "1mo"
        for pattern, window in _WINDOW_RE:
            if pattern.search(lower):
                time_window = window
                break

        # Match intent rules
        matched_intent = "general"
        matched_mode: _ModeType = "deep" if forced_deep else "fast"
        matched_sources: list[str] = []
        matched_window = time_window
        confidence = 0.5
        reason = "No specific intent pattern matched."

        for pattern, intent, mode, sources, window in _INTENT_RE:
            if pattern.search(lower):
                if forced_deep and mode == "fast":
                    # Escalate to the deep equivalent if one exists
                    matched_intent = _FAST_TO_DEEP_INTENT.get(intent, "deep_research")
                    matched_mode = "deep"
                else:
                    matched_intent = intent
                    matched_mode = "deep" if forced_deep else mode
                matched_sources = sources
                matched_window = window
                confidence = 0.85
                reason = f"Matched intent pattern for '{intent}'."
                break

        if matched_intent == "general" and forced_deep:
            matched_intent = "deep_research"
            matched_mode = "deep"
            matched_sources = ["market", "news", "fundamentals", "macro", "filings", "earnings", "sentiment"]
            reason = "Deep search keyword detected; defaulting to full deep_research intent."

        # Apply explicit mode_hint override
        if mode_hint in {"fast"}:
            matched_mode = "fast"
            reason += " (mode forced to fast by caller)"
        elif mode_hint in {"deep", "deep_search"}:
            matched_mode = "deep"
            reason += " (mode forced to deep by caller)"

        tickers = [ticker.upper()] if ticker else []
        company_names = [company_name] if company_name else []

        return QueryRoute(
            mode=matched_mode,
            intent=matched_intent,
            tickers=tickers,
            company_names=company_names,
            time_window=matched_window,
            requires_agents=matched_mode == "deep",
            required_sources=matched_sources,
            confidence=confidence,
            reason=reason,
        )


# Mapping from fast intent to its deep equivalent (used when deep is forced)
_FAST_TO_DEEP_INTENT: dict[str, str] = {
    "price_movement": "price_movement",
    "company_overview": "company_overview",
    "earnings": "earnings",
    "pre_earnings": "pre_earnings",
    "macro_impact": "macro_impact",
    "macro_summary": "macro_exposure",
    "geopolitical_impact": "geopolitical_impact",
    "risk_review": "risk_review",
    "comparison": "comparison",
    "valuation": "valuation",
    "filings": "filings",
    "why_moving": "bull_bear_thesis",
    "price_action": "deep_research",
    "latest_news": "deep_research",
    "earnings_date": "earnings_deep_dive",
    "earnings_snapshot": "earnings_deep_dive",
    "fundamentals_snapshot": "valuation_analysis",
    "risks_snapshot": "risk_report",
    "sentiment_snapshot": "sentiment_analysis",
    "market_summary": "macro_exposure",
    "compare_quick": "compare_deep",
    "screener": "deep_research",
    "general": "deep_research",
}
