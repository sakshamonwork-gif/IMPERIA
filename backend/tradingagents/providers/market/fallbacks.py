"""Optional free-tier provider fallbacks loaded from environment keys.

These helpers use already-configured API keys only when present.
They never log API key values and never crash on missing keys.
"""

from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

_DEFAULT_TIMEOUT = float(os.getenv("TRADINGAGENTS_VENDOR_TIMEOUT", "8"))


def _get_json(url: str, *, params: dict[str, Any], timeout: float = _DEFAULT_TIMEOUT) -> Any | None:
    try:
        import requests
    except ImportError:
        return None

    try:
        response = requests.get(url, params=params, timeout=timeout)
        if response.status_code in {401, 403, 404}:
            return None
        if response.status_code in {429, 500, 502, 503, 504}:
            return None
        response.raise_for_status()
        return response.json()
    except Exception as exc:
        logger.debug("provider_fallback_failed url=%s error=%s", url, type(exc).__name__)
        return None


def get_finnhub_quote(ticker: str) -> dict[str, Any] | None:
    api_key = os.getenv("FINNHUB_API_KEY")
    if not api_key:
        return None
    data = _get_json(
        "https://finnhub.io/api/v1/quote",
        params={"symbol": ticker.upper(), "token": api_key},
    )
    if not isinstance(data, dict) or not data.get("c"):
        return None
    price = data.get("c")
    previous = data.get("pc")
    change = data.get("d")
    change_pct = data.get("dp")
    return {
        "ticker": ticker.upper(),
        "price": price,
        "previous_close": previous,
        "change": change,
        "change_pct": change_pct,
        "day_high": data.get("h"),
        "day_low": data.get("l"),
        "source": "finnhub",
    }


def get_alpha_vantage_quote(ticker: str) -> dict[str, Any] | None:
    api_key = os.getenv("ALPHA_VANTAGE_API_KEY")
    if not api_key:
        return None
    data = _get_json(
        "https://www.alphavantage.co/query",
        params={
            "function": "GLOBAL_QUOTE",
            "symbol": ticker.upper(),
            "apikey": api_key,
        },
    )
    quote = data.get("Global Quote") if isinstance(data, dict) else None
    if not quote:
        return None

    def _num(key: str) -> float | None:
        try:
            raw = str(quote.get(key, "")).replace("%", "")
            return float(raw) if raw else None
        except Exception:
            return None

    return {
        "ticker": ticker.upper(),
        "price": _num("05. price"),
        "previous_close": _num("08. previous close"),
        "change": _num("09. change"),
        "change_pct": _num("10. change percent"),
        "day_high": _num("03. high"),
        "day_low": _num("04. low"),
        "volume": _num("06. volume"),
        "source": "alpha_vantage",
    }


def get_provider_quote_fallback(ticker: str) -> dict[str, Any] | None:
    return get_finnhub_quote(ticker) or get_alpha_vantage_quote(ticker)
