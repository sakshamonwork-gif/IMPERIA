"""News provider with demo fallback.

Primary source: yfinance (no key required)
Demo mode: deterministic sample news
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def get_news(ticker: str, *, limit: int = 10) -> list[dict[str, Any]]:
    """Return news items for ticker. Falls back gracefully."""
    from tradingagents.providers.demo.provider import is_demo_mode, get_demo_news

    symbol = ticker.upper().strip()

    if is_demo_mode():
        return get_demo_news(symbol, limit=limit)

    try:
        import yfinance as yf

        raw_news = yf.Ticker(symbol).news or []
        items: list[dict[str, Any]] = []
        for item in raw_news[:limit]:
            items.append({
                "title": item.get("title", ""),
                "headline": item.get("title", ""),
                "url": item.get("link"),
                "source": item.get("publisher", "yfinance"),
                "provider": "yfinance",
                "published_at": str(item.get("providerPublishTime", "")),
                "summary": item.get("summary") or item.get("title", ""),
                "tickers_mentioned": [symbol],
            })
        if items:
            return items
    except ImportError:
        pass
    except Exception as exc:
        logger.debug("yfinance news failed for %s: %s", symbol, exc)

    return []
