"""ScreenerService -- natural language stock screener.

POST /api/screener/nl

Phase 6: Richer stub results matching frontend ScreenerResult schema.
Full NL -> live filter pipeline is a future improvement.

Research-only. No buy/sell/hold rankings. Neutral phrasing.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# ─── Research-candidate stub database ─────────────────────────────────────────
# Each entry represents a research candidate for a given screener query category.
# Phrasing is intentionally neutral: "matched criteria", "factors to review".
# NOT "best buy", "top pick", "recommended".

_STUB_DB: list[dict[str, Any]] = [
    # AI / semiconductors
    {
        "ticker": "NVDA",
        "company": "NVIDIA Corporation",
        "sector": "Technology",
        "market_cap": 2_800_000_000_000,
        "pe_ratio": 46.2,
        "revenue_growth": 0.122,
        "gross_margin": 0.745,
        "tags": ["ai", "semiconductor", "gpu", "infrastructure", "high growth", "data center", "tech"],
        "match_reason": "NVIDIA matched criteria: significant AI/GPU revenue exposure, high gross margins, strong data center growth. Review valuation and competitive factors.",
    },
    {
        "ticker": "AMD",
        "company": "Advanced Micro Devices",
        "sector": "Technology",
        "market_cap": 245_000_000_000,
        "pe_ratio": 108.5,
        "revenue_growth": 0.178,
        "gross_margin": 0.532,
        "tags": ["ai", "semiconductor", "gpu", "infrastructure", "high growth", "tech"],
        "match_reason": "AMD matched criteria: growing AI GPU segment (MI300X), expanding data center revenue, notable margin improvement. Review competitive dynamics vs NVDA.",
    },
    {
        "ticker": "MSFT",
        "company": "Microsoft Corporation",
        "sector": "Technology",
        "market_cap": 3_100_000_000_000,
        "pe_ratio": 35.4,
        "revenue_growth": 0.158,
        "gross_margin": 0.698,
        "tags": ["ai", "cloud", "infrastructure", "high growth", "tech", "saas"],
        "match_reason": "Microsoft matched criteria: Azure AI cloud revenue growth, Copilot AI product integration, high margins. Review Azure growth rate and capital expenditure trajectory.",
    },
    {
        "ticker": "GOOGL",
        "company": "Alphabet Inc.",
        "sector": "Communication Services",
        "market_cap": 2_000_000_000_000,
        "pe_ratio": 22.8,
        "revenue_growth": 0.147,
        "gross_margin": 0.581,
        "tags": ["ai", "cloud", "infrastructure", "high growth", "tech", "ads", "search"],
        "match_reason": "Alphabet matched criteria: Google Cloud AI services growth, Gemini model deployment, strong search cash generation. Review AI monetization and antitrust risk.",
    },
    {
        "ticker": "META",
        "company": "Meta Platforms Inc.",
        "sector": "Communication Services",
        "market_cap": 1_450_000_000_000,
        "pe_ratio": 26.2,
        "revenue_growth": 0.211,
        "gross_margin": 0.815,
        "tags": ["ai", "social", "high growth", "tech", "ads", "llama"],
        "match_reason": "Meta matched criteria: strong revenue growth, very high gross margins, significant AI infrastructure investment. Review capex trajectory and regulatory risk.",
    },
    {
        "ticker": "AVGO",
        "company": "Broadcom Inc.",
        "sector": "Technology",
        "market_cap": 920_000_000_000,
        "pe_ratio": 32.1,
        "revenue_growth": 0.443,
        "gross_margin": 0.692,
        "tags": ["ai", "semiconductor", "infrastructure", "high growth", "data center"],
        "match_reason": "Broadcom matched criteria: AI networking chips demand, VMware integration revenue, strong ASIC design custom AI chip exposure. Review debt levels post-VMware acquisition.",
    },
    # Value / dividend
    {
        "ticker": "JNJ",
        "company": "Johnson & Johnson",
        "sector": "Healthcare",
        "market_cap": 385_000_000_000,
        "pe_ratio": 16.2,
        "revenue_growth": 0.042,
        "gross_margin": 0.681,
        "tags": ["dividend", "value", "healthcare", "defensive", "low pe"],
        "match_reason": "J&J matched criteria: consistent dividend history, defensive healthcare revenue, moderate valuation. Review talc litigation exposure and pharma pipeline.",
    },
    {
        "ticker": "KO",
        "company": "Coca-Cola Company",
        "sector": "Consumer Staples",
        "market_cap": 268_000_000_000,
        "pe_ratio": 23.7,
        "revenue_growth": 0.031,
        "gross_margin": 0.601,
        "tags": ["dividend", "value", "consumer staples", "defensive", "low growth"],
        "match_reason": "Coca-Cola matched criteria: dividend aristocrat status, pricing power, global distribution. Review debt levels and emerging market FX exposure.",
    },
    {
        "ticker": "VZ",
        "company": "Verizon Communications",
        "sector": "Communication Services",
        "market_cap": 172_000_000_000,
        "pe_ratio": 10.1,
        "revenue_growth": 0.009,
        "gross_margin": 0.593,
        "tags": ["dividend", "value", "telecom", "defensive", "low pe", "high yield"],
        "match_reason": "Verizon matched criteria: high dividend yield, low P/E, stable subscriber base. Review debt load and 5G capital expenditure requirements.",
    },
    # Small/mid cap
    {
        "ticker": "PLTR",
        "company": "Palantir Technologies",
        "sector": "Technology",
        "market_cap": 155_000_000_000,
        "pe_ratio": 218.4,
        "revenue_growth": 0.271,
        "gross_margin": 0.808,
        "tags": ["ai", "data analytics", "government", "high growth", "tech", "small cap"],
        "match_reason": "Palantir matched criteria: rapid US commercial and government AI platform growth, high gross margins. Review elevated valuation multiples and profitability trajectory.",
    },
    {
        "ticker": "CRWD",
        "company": "CrowdStrike Holdings",
        "sector": "Technology",
        "market_cap": 87_000_000_000,
        "pe_ratio": 94.2,
        "revenue_growth": 0.291,
        "gross_margin": 0.778,
        "tags": ["cybersecurity", "cloud", "high growth", "tech", "saas"],
        "match_reason": "CrowdStrike matched criteria: strong ARR growth, high-margin SaaS model, expanding platform breadth. Review post-outage customer retention and competitive positioning.",
    },
]


class ScreenerService:
    """Natural language stock screener."""

    def screen(self, query: str, max_results: int = 10) -> dict[str, Any]:
        """Run a natural language screener query.

        Returns research candidates that match the query using keyword
        matching against the stub database. Not live screening logic.

        Args:
            query: Natural language screener query.
            max_results: Maximum results to return.

        Returns:
            Dict with results, metadata, and not_investment_advice=True.
        """
        query_lower = query.lower()

        # Score each stock against the query
        scored: list[tuple[int, dict[str, Any]]] = []
        for stock in _STUB_DB:
            score = _score_match(query_lower, stock)
            if score > 0:
                scored.append((score, stock))

        # Sort by score descending, take top max_results
        scored.sort(key=lambda x: x[0], reverse=True)
        matched = [s for _, s in scored[:max_results]]

        # Build result list matching frontend ScreenerResult schema
        results: list[dict[str, Any]] = []
        for stock in matched:
            results.append({
                "ticker": stock["ticker"],
                "company": stock["company"],
                "sector": stock.get("sector"),
                "market_cap": stock.get("market_cap"),
                "pe_ratio": stock.get("pe_ratio"),
                "revenue_growth": stock.get("revenue_growth"),
                "gross_margin": stock.get("gross_margin"),
                "match_reason": stock["match_reason"],
            })

        # Fallback: if nothing matched, return first 3 with a note
        if not results:
            for stock in _STUB_DB[:3]:
                results.append({
                    "ticker": stock["ticker"],
                    "company": stock["company"],
                    "sector": stock.get("sector"),
                    "market_cap": stock.get("market_cap"),
                    "pe_ratio": stock.get("pe_ratio"),
                    "revenue_growth": stock.get("revenue_growth"),
                    "gross_margin": stock.get("gross_margin"),
                    "match_reason": f"Showing illustrative research candidates. Live screening for '{query}' requires Phase 7 NLP pipeline.",
                })

        warnings = [
            "screener_stub: Results are based on a curated research-candidate database, not live screening against all US equities.",
            "screener_research_only: These are research candidates, not buy/sell recommendations. Verify all data independently.",
        ]

        return {
            "query": query,
            "results": results,
            "not_investment_advice": True,
            "warnings": warnings,
        }


def _score_match(query: str, stock: dict[str, Any]) -> int:
    """Score a stock against a query using tag and text matching."""
    score = 0
    tags = stock.get("tags", [])

    # Tag matching (most reliable)
    for tag in tags:
        if tag in query:
            score += 3

    # Company / ticker name matching
    if stock["ticker"].lower() in query:
        score += 5
    if stock["company"].lower().split()[0].lower() in query:
        score += 2

    # Keyword clusters
    ai_keywords = ["ai", "artificial intelligence", "machine learning", "llm", "gpu", "data center"]
    growth_keywords = ["growth", "high growth", "revenue growth", "fast growing", "expanding"]
    value_keywords = ["value", "cheap", "low pe", "dividend", "undervalued", "defensive"]
    tech_keywords = ["tech", "technology", "software", "saas", "cloud", "semiconductor"]
    small_keywords = ["small cap", "small", "emerging", "micro cap"]

    for cluster, keywords in [
        (ai_keywords, ai_keywords),
        (growth_keywords, growth_keywords),
        (value_keywords, value_keywords),
        (tech_keywords, tech_keywords),
        (small_keywords, small_keywords),
    ]:
        _ = cluster  # used below
        for kw in keywords:
            if kw in query:
                matching_tags = [t for t in tags if any(k in t for k in keywords)]
                if matching_tags:
                    score += 2
                    break

    # Sector matching
    sector = (stock.get("sector") or "").lower()
    if sector and sector in query:
        score += 3

    return score
