"""NewsAPI.org provider adapter.

Provides: get_newsapi_articles()

NewsAPI docs: https://newsapi.org/docs
Free tier: 100 requests/day, developer plan for more.
Graceful degradation on missing key.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

_NEWSAPI_BASE = "https://newsapi.org/v2"


def get_newsapi_articles(ticker: str, *, limit: int = 10) -> list[dict[str, Any]]:
    """Return news articles from NewsAPI or [] on failure/unconfigured."""
    from tradingagents.infra.config import get_newsapi_key

    api_key = get_newsapi_key()
    if not api_key:
        return []

    from tradingagents.infra.http import safe_get_json

    symbol = ticker.upper().strip()
    data = safe_get_json(
        f"{_NEWSAPI_BASE}/everything",
        params={
            "q": symbol,
            "sortBy": "publishedAt",
            "pageSize": min(limit, 20),
            "language": "en",
            "apiKey": api_key,
        },
        source="newsapi_articles",
        attempts=2,
    )
    if not data or not isinstance(data, dict):
        return []

    status = data.get("status")
    if status != "ok":
        logger.debug("newsapi returned status=%s for ticker=%s", status, symbol)
        return []

    articles = data.get("articles", []) or []
    results: list[dict[str, Any]] = []
    for item in articles[:limit]:
        source = item.get("source", {}) or {}
        results.append({
            "title": item.get("title"),
            "headline": item.get("title"),
            "summary": item.get("description") or "",
            "url": item.get("url"),
            "published_at": item.get("publishedAt"),
            "source": source.get("name") or "newsapi",
            "provider": "newsapi",
        })
    return results
