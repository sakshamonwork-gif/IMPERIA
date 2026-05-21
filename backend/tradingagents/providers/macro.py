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


def get_macro_context() -> dict[str, Any]:
    """Return FRED macro context. Returns empty indicators if key is not set."""
    from tradingagents.providers.demo.provider import is_demo_mode, get_demo_macro

    if is_demo_mode():
        return get_demo_macro()

    api_key = os.getenv("FRED_API_KEY")
    if not api_key:
        return {
            "source": "FRED",
            "warnings": [
                "FRED_API_KEY not configured; macro context unavailable. "
                "Agents should use ETF/index proxies for macro context."
            ],
        }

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

    api_key = os.getenv("FRED_API_KEY")
    if not api_key:
        return {
            "source": "FRED",
            "warnings": ["FRED_API_KEY not configured; yield curve unavailable."],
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
