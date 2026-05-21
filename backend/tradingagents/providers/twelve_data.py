"""Twelve Data provider adapter.

Provides: get_twelve_data_quote()

Twelve Data REST API docs: https://twelvedata.com/docs
Free tier supports 800 API credits/day. Graceful degradation on missing key.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

_TWELVE_BASE = "https://api.twelvedata.com"


def get_twelve_data_quote(ticker: str) -> dict[str, Any] | None:
    """Return live quote from Twelve Data or None on failure/unconfigured."""
    from tradingagents.infra.config import get_twelve_data_api_key

    api_key = get_twelve_data_api_key()
    if not api_key:
        return None

    from tradingagents.infra.http import safe_get_json

    symbol = ticker.upper().strip()
    data = safe_get_json(
        f"{_TWELVE_BASE}/quote",
        params={"symbol": symbol, "apikey": api_key},
        source="twelve_data_quote",
        attempts=2,
    )
    if not data or not isinstance(data, dict):
        return None

    # Twelve Data returns {"code": 400, "message": "..."} on invalid symbols
    if data.get("code") or data.get("status") == "error":
        logger.debug("twelve_data_quote error ticker=%s message=%s", symbol, data.get("message"))
        return None

    try:
        price = float(data.get("close") or data.get("price") or 0) or None
        prev = float(data.get("previous_close") or 0) or None
        change = (price - prev) if price and prev else None
        change_pct = (change / prev * 100) if change and prev else None
        return {
            "ticker": symbol,
            "price": price,
            "change": change,
            "change_pct": change_pct,
            "volume": data.get("volume"),
            "day_high": data.get("high"),
            "day_low": data.get("low"),
            "name": data.get("name"),
            "exchange": data.get("exchange"),
            "currency": data.get("currency"),
            "fifty_two_week_high": data.get("fifty_two_week", {}).get("high") if data.get("fifty_two_week") else None,
            "fifty_two_week_low": data.get("fifty_two_week", {}).get("low") if data.get("fifty_two_week") else None,
            "source": "twelve_data",
            "warnings": [],
        }
    except Exception as exc:
        logger.debug("twelve_data_quote parse failed ticker=%s error=%s", symbol, exc)
        return None
