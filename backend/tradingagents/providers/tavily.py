"""Tavily web search provider adapter.

Provides: search_tavily()

Tavily API docs: https://docs.tavily.com/
Graceful degradation on missing key.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

_TAVILY_BASE = "https://api.tavily.com"


def search_tavily(query: str, *, max_results: int = 5) -> list[dict[str, Any]]:
    """Return web search results from Tavily or [] on failure/unconfigured."""
    from tradingagents.infra.config import get_tavily_api_key

    api_key = get_tavily_api_key()
    if not api_key:
        return []

    from tradingagents.infra.http import safe_get_json

    data = safe_get_json(
        f"{_TAVILY_BASE}/search",
        params={
            "query": query,
            "max_results": max_results,
            "include_answer": False,
            "search_depth": "basic",
            "api_key": api_key,
        },
        source="tavily_search",
        attempts=2,
    )
    if not data or not isinstance(data, dict):
        return []

    raw_results = data.get("results", []) or []
    results: list[dict[str, Any]] = []
    for item in raw_results[:max_results]:
        results.append({
            "title": item.get("title"),
            "headline": item.get("title"),
            "summary": item.get("content") or "",
            "url": item.get("url"),
            "score": item.get("score"),
            "source": "tavily",
            "provider": "tavily",
        })
    return results


def get_tavily_news(ticker: str, *, limit: int = 5) -> list[dict[str, Any]]:
    """Search for recent news about a ticker using Tavily."""
    query = f"{ticker} stock news latest"
    return search_tavily(query, max_results=limit)
