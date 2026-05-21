"""Financial fundamentals provider with demo fallback.

Primary source: yfinance (no key required)
Demo mode: deterministic sample data
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def get_fundamentals(ticker: str) -> dict[str, Any]:
    """Return basic fundamentals. Falls back gracefully."""
    from tradingagents.providers.demo.provider import (
        is_demo_mode,
        get_demo_fundamentals,
        DEMO_WARNING,
    )

    symbol = ticker.upper().strip()

    if is_demo_mode():
        demo = get_demo_fundamentals(symbol)
        if demo:
            return demo
        return {
            "ticker": symbol,
            "source": "demo_unavailable",
            "warnings": [f"{symbol} not in demo universe.", DEMO_WARNING],
        }

    try:
        import yfinance as yf

        info = yf.Ticker(symbol).info or {}
        if info:
            return {
                "ticker": symbol,
                "market_cap": info.get("marketCap"),
                "pe_ratio": info.get("trailingPE"),
                "forward_pe": info.get("forwardPE"),
                "peg_ratio": info.get("pegRatio"),
                "eps": info.get("trailingEps"),
                "revenue": info.get("totalRevenue"),
                "gross_margin": info.get("grossMargins"),
                "profit_margin": info.get("profitMargins"),
                "return_on_equity": info.get("returnOnEquity"),
                "debt_to_equity": info.get("debtToEquity"),
                "free_cashflow": info.get("freeCashflow"),
                "source": "yfinance",
                "warnings": [],
            }
    except ImportError:
        pass
    except Exception as exc:
        logger.debug("yfinance fundamentals failed for %s: %s", symbol, exc)

    return {
        "ticker": symbol,
        "source": "unavailable",
        "warnings": ["Fundamentals data unavailable."],
    }
