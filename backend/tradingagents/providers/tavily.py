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

    # Tavily requires POST with JSON body (not GET with params)
    import time
    import random
    try:
        import requests as _requests
    except ImportError:
        logger.warning("requests not installed; Tavily unavailable")
        return []

    last_err = None
    for attempt in range(2):
        try:
            resp = _requests.post(
                f"{_TAVILY_BASE}/search",
                json={
                    "query": query,
                    "max_results": max_results,
                    "include_answer": False,
                    "search_depth": "basic",
                    "api_key": api_key,
                },
                timeout=(5, 15),
            )
            if resp.status_code in {401, 403, 404}:
                logger.debug("tavily_search http_%d", resp.status_code)
                return []
            if resp.status_code in {429, 500, 502, 503, 504}:
                raise RuntimeError(f"HTTP {resp.status_code}")
            resp.raise_for_status()
            data = resp.json()
            break
        except Exception as exc:
            last_err = exc
            if attempt < 1:
                time.sleep(0.4 + random.uniform(0, 0.15))
    else:
        logger.warning("tavily_search_failed error=%s", type(last_err).__name__)
        return []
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


def get_tavily_news(
    ticker: str,
    *,
    company_name: str = "",
    question: str = "",
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Search for recent news about a ticker using Tavily."""
    company_part = f" {company_name}" if company_name else ""
    question_part = f" {question}" if question else ""
    query = f"{ticker}{company_part} stock news latest{question_part}"
    return search_tavily(query, max_results=limit)
