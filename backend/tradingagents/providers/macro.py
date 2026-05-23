"""FRED macro indicator provider with graceful degradation.

Returns structured partial results with warnings when FRED is unconfigured
so research can continue using ETF/index proxies.
"""

from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

_FRED_BASE = "https://api.stlouisfed.org/fred"
_FRED_SERIES = {
    "fed_funds_rate": "FEDFUNDS",
    "cpi_yoy": "CPIAUCSL",
    "unemployment": "UNRATE",
    "ten_year_yield": "DGS10",
    "two_year_yield": "DGS2",
    "gdp_growth": "A191RL1Q225SBEA",
    "core_pce": "PCEPILFE",
    "retail_sales_yoy": "RSAFS",
    "consumer_sentiment": "UMCSENT",
}


_SECTOR_ETF = {
    "technology": "XLK",
    "communication services": "XLC",
    "consumer staples": "XLP",
    "consumer defensive": "XLP",
    "consumer discretionary": "XLY",
    "financials": "XLF",
    "financial services": "XLF",
    "healthcare": "XLV",
    "health care": "XLV",
    "energy": "XLE",
    "industrials": "XLI",
    "materials": "XLB",
    "utilities": "XLU",
    "real estate": "XLRE",
}


def get_macro_context(*, sector: str | None = None) -> dict[str, Any]:
    """Return FRED macro context or market proxy context when FRED is unavailable."""
    from tradingagents.providers.demo.provider import is_demo_mode, get_demo_macro

    if is_demo_mode():
        return get_demo_macro()

    from tradingagents.infra.config import get_fred_api_key
    api_key = get_fred_api_key()
    if not api_key:
        return _market_proxy_context(
            sector=sector,
            warnings=["FRED_API_KEY not configured; using ETF/index proxies for macro context. Get a key at https://fred.stlouisfed.org/docs/api/fred/"],
        )

    indicators: dict[str, Any] = {}
    warnings: list[str] = []

    try:
        from tradingagents.infra.http import safe_get_json

        for name, series_id in _FRED_SERIES.items():
            data = safe_get_json(
                f"{_FRED_BASE}/series/observations",
                params={
                    "series_id": series_id,
                    "api_key": api_key,
                    "file_type": "json",
                    "sort_order": "desc",
                    "limit": 1,
                },
                source="fred_macro",
                attempts=2,
            )
            if isinstance(data, dict) and data.get("observations"):
                obs = data["observations"][0]
                raw_val = obs.get("value")
                try:
                    indicators[name] = float(raw_val) if raw_val not in (None, ".", "") else None
                except (TypeError, ValueError):
                    indicators[name] = None
            else:
                warnings.append(f"FRED series {series_id} unavailable")

    except Exception as exc:
        logger.warning("FRED macro fetch failed: %s", exc)
        warnings.append(f"FRED fetch failed: {type(exc).__name__}")

    return {"source": "FRED", "warnings": warnings, **indicators}


def _market_proxy_context(*, sector: str | None, warnings: list[str] | None = None) -> dict[str, Any]:
    proxies = ["SPY", "QQQ", "DIA", "IWM"]
    sector_etf = _sector_etf(sector)
    if sector_etf and sector_etf not in proxies:
        proxies.append(sector_etf)

    quote_map: dict[str, dict[str, Any]] = {}
    for symbol in proxies:
        try:
            from tradingagents.providers.market_data import get_quote
            quote = get_quote(symbol)
        except Exception as exc:
            logger.debug("macro_proxy_quote_failed symbol=%s error=%s", symbol, type(exc).__name__)
            quote = {"ticker": symbol, "price": None, "change_pct": None, "source": "unavailable"}
        quote_map[symbol] = {
            "ticker": symbol,
            "price": quote.get("price"),
            "change_pct": quote.get("change_pct"),
            "source": quote.get("source", "market_data"),
            "warnings": quote.get("warnings", []),
        }

    broad_changes = [
        value.get("change_pct")
        for key, value in quote_map.items()
        if key in {"SPY", "QQQ", "DIA", "IWM"} and isinstance(value.get("change_pct"), (int, float))
    ]
    avg_broad = sum(broad_changes) / len(broad_changes) if broad_changes else None
    sector_change = quote_map.get(sector_etf or "", {}).get("change_pct") if sector_etf else None

    return {
        "source": "market_proxy",
        "warnings": warnings or [],
        "proxies": quote_map,
        "broad_market_change_pct": avg_broad,
        "broad_market_direction": _direction(avg_broad),
        "sector": sector,
        "sector_etf": sector_etf,
        "sector_change_pct": sector_change,
        "sector_direction": _direction(sector_change if isinstance(sector_change, (int, float)) else None),
    }


def _sector_etf(sector: str | None) -> str | None:
    if not sector:
        return None
    return _SECTOR_ETF.get(sector.strip().lower())


def _direction(change_pct: float | None) -> str:
    if change_pct is None:
        return "unknown"
    if change_pct > 0.1:
        return "positive"
    if change_pct < -0.1:
        return "negative"
    return "mixed"


def get_yield_curve() -> dict[str, Any]:
    """Return 2Y and 10Y Treasury yields and spread for yield curve context."""
    from tradingagents.providers.demo.provider import is_demo_mode

    if is_demo_mode():
        return {
            "two_year": 4.85,
            "ten_year": 4.32,
            "spread": -0.53,
            "inverted": True,
            "source": "FRED_demo",
            "warnings": [],
        }

    from tradingagents.infra.config import get_fred_api_key
    api_key = get_fred_api_key()
    if not api_key:
        return {
            "source": "FRED",
            "warnings": ["FRED_API_KEY not configured; yield curve unavailable. Get a key at https://fred.stlouisfed.org/docs/api/fred/"],
        }

    from tradingagents.infra.http import safe_get_json

    results: dict[str, Any] = {"source": "FRED", "warnings": []}
    for key, series_id in [("two_year", "DGS2"), ("ten_year", "DGS10")]:
        data = safe_get_json(
            f"{_FRED_BASE}/series/observations",
            params={
                "series_id": series_id,
                "api_key": api_key,
                "file_type": "json",
                "sort_order": "desc",
                "limit": 1,
            },
            source="fred_yield_curve",
            attempts=2,
        )
        if isinstance(data, dict) and data.get("observations"):
            raw_val = data["observations"][0].get("value")
            try:
                results[key] = float(raw_val) if raw_val not in (None, ".", "") else None
            except (TypeError, ValueError):
                results[key] = None
        else:
            results["warnings"].append(f"FRED series {series_id} unavailable")

    two = results.get("two_year")
    ten = results.get("ten_year")
    if two is not None and ten is not None:
        results["spread"] = round(ten - two, 3)
        results["inverted"] = ten < two
    return results
