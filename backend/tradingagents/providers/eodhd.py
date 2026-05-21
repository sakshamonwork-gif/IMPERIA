"""EODHD (EOD Historical Data) provider adapter.

Provides: get_eodhd_quote(), get_eodhd_fundamentals()

EODHD REST API docs: https://eodhd.com/financial-apis/
Graceful degradation on missing key.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

_EODHD_BASE = "https://eodhd.com/api"


def _key() -> str | None:
    from tradingagents.infra.config import get_eodhd_api_key
    return get_eodhd_api_key()


def get_eodhd_quote(ticker: str) -> dict[str, Any] | None:
    """Return live quote from EODHD or None on failure/unconfigured."""
    api_key = _key()
    if not api_key:
        return None

    from tradingagents.infra.http import safe_get_json

    # EODHD uses TICKER.US format for US stocks
    symbol = ticker.upper().strip()
    symbol_exchange = f"{symbol}.US"
    data = safe_get_json(
        f"{_EODHD_BASE}/real-time/{symbol_exchange}",
        params={"api_token": api_key, "fmt": "json"},
        source="eodhd_quote",
        attempts=2,
    )
    if not data or not isinstance(data, dict):
        return None

    try:
        price = float(data.get("close") or data.get("previousClose") or 0) or None
        prev = float(data.get("previousClose") or 0) or None
        change = float(data.get("change") or 0) or None
        change_pct = float(data.get("change_p") or 0) or None
        return {
            "ticker": symbol,
            "price": price,
            "change": change,
            "change_pct": change_pct,
            "volume": data.get("volume"),
            "day_high": data.get("high"),
            "day_low": data.get("low"),
            "previous_close": prev,
            "source": "eodhd",
            "warnings": [],
        }
    except Exception as exc:
        logger.debug("eodhd_quote parse failed ticker=%s error=%s", symbol, exc)
        return None


def get_eodhd_fundamentals(ticker: str) -> dict[str, Any] | None:
    """Return fundamentals from EODHD or None on failure/unconfigured."""
    api_key = _key()
    if not api_key:
        return None

    from tradingagents.infra.http import safe_get_json

    symbol = ticker.upper().strip()
    symbol_exchange = f"{symbol}.US"
    data = safe_get_json(
        f"{_EODHD_BASE}/fundamentals/{symbol_exchange}",
        params={"api_token": api_key},
        source="eodhd_fundamentals",
        attempts=2,
    )
    if not data or not isinstance(data, dict):
        return None

    try:
        highlights = data.get("Highlights", {}) or {}
        valuation = data.get("Valuation", {}) or {}
        technicals = data.get("Technicals", {}) or {}

        return {
            "ticker": symbol,
            "market_cap": highlights.get("MarketCapitalization"),
            "pe_ratio": highlights.get("PERatio"),
            "eps": highlights.get("EarningsShare"),
            "revenue_ttm": highlights.get("RevenueTTM"),
            "profit_margin": highlights.get("ProfitMargin"),
            "operating_margin": highlights.get("OperatingMarginTTM"),
            "roe": highlights.get("ReturnOnEquityTTM"),
            "roa": highlights.get("ReturnOnAssetsTTM"),
            "revenue_growth": highlights.get("QuarterlyRevenueGrowthYOY"),
            "ev_ebitda": valuation.get("EnterpriseValueEbitda"),
            "pb_ratio": valuation.get("PriceBookMRQ"),
            "ps_ratio": valuation.get("PriceSalesTTM"),
            "beta": technicals.get("Beta"),
            "fifty_two_week_high": technicals.get("52WeekHigh"),
            "fifty_two_week_low": technicals.get("52WeekLow"),
            "source": "eodhd",
            "warnings": [],
        }
    except Exception as exc:
        logger.debug("eodhd_fundamentals parse failed ticker=%s error=%s", symbol, exc)
        return None
