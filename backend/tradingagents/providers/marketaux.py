"""Marketaux finance news provider adapter."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

_MARKETAUX_BASE = "https://api.marketaux.com/v1/news/all"
_MARKETAUX_STATS_AGG_BASE = "https://api.marketaux.com/v1/entity/stats/aggregation"


def get_marketaux_news(ticker: str, *, limit: int = 10) -> list[dict[str, Any]]:
    """Return entity-matched stock news from Marketaux or [] when unavailable."""
    from tradingagents.infra.config import get_marketaux_api_key

    api_key = get_marketaux_api_key()
    if not api_key:
        return []

    from tradingagents.infra.http import safe_get_json

    symbol = ticker.upper().strip()
    data = safe_get_json(
        _MARKETAUX_BASE,
        params={
            "api_token": api_key,
            "symbols": symbol,
            "limit": limit,
            "language": "en",
            "filter_entities": "true",
        },
        source="marketaux_news",
        attempts=2,
    )
    raw_items = data.get("data") if isinstance(data, dict) else None
    if not isinstance(raw_items, list):
        return []

    items: list[dict[str, Any]] = []
    for raw in raw_items[:limit]:
        if not isinstance(raw, dict):
            continue
        entities = raw.get("entities") if isinstance(raw.get("entities"), list) else []
        tickers = [
            str(entity.get("symbol")).upper()
            for entity in entities
            if isinstance(entity, dict) and entity.get("symbol")
        ]
        title = raw.get("title") or ""
        items.append(
            {
                "title": title,
                "headline": title,
                "summary": raw.get("description") or raw.get("snippet") or title,
                "url": raw.get("url"),
                "source": raw.get("source") or "marketaux",
                "provider": "marketaux",
                "published_at": raw.get("published_at"),
                "tickers_mentioned": tickers or [symbol],
                "entities": entities,
                "sentiment": raw.get("sentiment"),
            }
        )
    return items


def get_marketaux_market_news(*, limit: int = 10, published_after: str = "2026-05-21T18:49") -> list[dict[str, Any]]:
    """Return general US market news."""
    from tradingagents.infra.config import get_marketaux_api_key
    from tradingagents.infra.http import safe_get_json

    api_key = get_marketaux_api_key()
    if not api_key:
        return []

    data = safe_get_json(
        _MARKETAUX_BASE,
        params={
            "api_token": api_key,
            "countries": "us",
            "filter_entities": "true",
            "limit": limit,
            "published_after": published_after,
        },
        source="marketaux_market_news",
        attempts=2,
    )
    raw_items = data.get("data") if isinstance(data, dict) else None
    if not isinstance(raw_items, list):
        return []
    
    return raw_items


def get_marketaux_entity_stats_aggregation(*, limit: int = 10, published_after: str = "2026-05-21T18:49") -> list[dict[str, Any]]:
    """Return entity stats aggregation."""
    from tradingagents.infra.config import get_marketaux_api_key
    from tradingagents.infra.http import safe_get_json

    api_key = get_marketaux_api_key()
    if not api_key:
        return []

    data = safe_get_json(
        _MARKETAUX_STATS_AGG_BASE,
        params={
            "api_token": api_key,
            "countries": "us",
            "group_by": "country",
            "limit": limit,
            "published_after": published_after,
        },
        source="marketaux_stats_aggregation",
        attempts=2,
    )
    raw_items = data.get("data") if isinstance(data, dict) else None
    if not isinstance(raw_items, list):
        return []
    
    return raw_items
