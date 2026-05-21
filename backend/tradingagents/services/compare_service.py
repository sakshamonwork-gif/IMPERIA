"""CompareService -- side-by-side ticker comparison.

POST /api/compare
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


class CompareService:
    """Returns side-by-side fundamental and market data for multiple tickers."""

    def compare(self, tickers: list[str], question: str = "") -> dict[str, Any]:
        """Fetch and compare data for a list of tickers.

        Args:
            tickers: List of ticker symbols (will be uppercased).
            question: Optional comparison question for context.

        Returns:
            Dict with per-ticker data and not_investment_advice=True.
        """
        tickers = [t.upper() for t in tickers[:5]]  # cap at 5 tickers
        comparisons: dict[str, Any] = {}
        all_warnings: list[str] = []

        for ticker in tickers:
            entry: dict[str, Any] = {"ticker": ticker}
            try:
                from tradingagents.providers.market_data import get_quote, get_profile
                from tradingagents.providers.fundamentals import get_fundamentals
                quote = get_quote(ticker)
                profile = get_profile(ticker)
                fund = get_fundamentals(ticker)
                entry["price"] = quote.get("price")
                entry["change_pct"] = quote.get("change_pct")
                entry["market_cap"] = fund.get("market_cap") or fund.get("marketCap")
                entry["pe_ratio"] = fund.get("pe_ratio") or fund.get("trailingPE")
                entry["name"] = profile.get("name") or ticker
                entry["sector"] = profile.get("sector") or ""
                warnings = quote.get("warnings", []) + fund.get("warnings", [])
                if warnings:
                    all_warnings.extend(warnings)
            except Exception as exc:
                logger.debug("compare_failed ticker=%s error=%s", ticker, exc)
                all_warnings.append(f"{ticker}_unavailable: {type(exc).__name__}")
                entry["error"] = type(exc).__name__
            comparisons[ticker] = entry

        return {
            "tickers": tickers,
            "question": question,
            "comparison": comparisons,
            "warnings": all_warnings,
            "not_investment_advice": True,
            "research_note": "Data is for research purposes only. Verify against primary sources.",
        }
