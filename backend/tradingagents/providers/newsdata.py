"""NewsData.io provider adapter.

Provides: get_newsdata_articles()

NewsData API docs: https://newsdata.io/docs
Free tier: 200 requests/day. Graceful degradation on missing key.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

_NEWSDATA_BASE = "https://newsdata.io/api/1"


def get_newsdata_articles(ticker: str, *, limit: int = 10) -> list[dict[str, Any]]:
    """Return news articles from NewsData.io or [] on failure/unconfigured."""
    from tradingagents.infra.config import get_newsdata_key

    api_key = get_newsdata_key()
    if not api_key:
        return []

    from tradingagents.infra.http import safe_get_json

    symbol = ticker.upper().strip()
    data = safe_get_json(
        f"{_NEWSDATA_BASE}/news",
        params={
            "q": symbol,
            "language": "en",
            "apikey": api_key,
        },
        source="newsdata_articles",
        attempts=2,
    )
    if not data or not isinstance(data, dict):
        return []

    status = data.get("status")
    if status != "success":
        logger.debug("newsdata returned status=%s for ticker=%s", status, symbol)
        return []

    articles = data.get("results", []) or []
    results: list[dict[str, Any]] = []
    for item in articles[:limit]:
        source_ids = item.get("source_id") or "newsdata"
        results.append({
            "title": item.get("title"),
            "headline": item.get("title"),
            "summary": item.get("description") or "",
            "url": item.get("link"),
            "published_at": item.get("pubDate"),
            "source": source_ids,
            "provider": "newsdata",
        })
    return results
