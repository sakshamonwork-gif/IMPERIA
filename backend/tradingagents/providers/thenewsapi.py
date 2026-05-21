"""TheNewsAPI provider adapter.

Provides: get_thenewsapi_articles()

TheNewsAPI docs: https://www.thenewsapi.com/documentation
Free tier: 100 requests/day. Graceful degradation on missing token.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

_THENEWSAPI_BASE = "https://api.thenewsapi.com/v1"


def get_thenewsapi_articles(ticker: str, *, limit: int = 10) -> list[dict[str, Any]]:
    """Return news articles from TheNewsAPI or [] on failure/unconfigured."""
    from tradingagents.infra.config import get_thenewsapi_token

    api_token = get_thenewsapi_token()
    if not api_token:
        return []

    from tradingagents.infra.http import safe_get_json

    symbol = ticker.upper().strip()
    data = safe_get_json(
        f"{_THENEWSAPI_BASE}/news/all",
        params={
            "search": symbol,
            "language": "en",
            "limit": min(limit, 25),
            "api_token": api_token,
        },
        source="thenewsapi_articles",
        attempts=2,
    )
    if not data or not isinstance(data, dict):
        return []

    articles = data.get("data", []) or []
    results: list[dict[str, Any]] = []
    for item in articles[:limit]:
        results.append({
            "title": item.get("title"),
            "headline": item.get("title"),
            "summary": item.get("description") or item.get("snippet") or "",
            "url": item.get("url"),
            "published_at": item.get("published_at"),
            "source": item.get("source") or "thenewsapi",
            "provider": "thenewsapi",
        })
    return results
