"""Market quote and company profile providers with graceful degradation.

Primary source: yfinance (free, no key required)
Fallbacks: Finnhub, Alpha Vantage (optional keys)
Demo mode: deterministic fixture data
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def _safe_float(value: Any) -> float | None:
    try:
        if value is None:
            return None
        return float(value)
    except Exception:
        return None


def get_quote(ticker: str) -> dict[str, Any]:
    """Return a quote dict. Falls back gracefully on missing keys or errors."""
    from tradingagents.providers.demo.provider import (
        is_demo_mode,
        get_demo_quote,
        DEMO_SOURCE,
        DEMO_WARNING,
    )

    symbol = ticker.upper().strip()

    if is_demo_mode():
        demo = get_demo_quote(symbol)
        if demo:
            return demo
        return {
            "ticker": symbol,
            "price": None,
            "source": "demo_unavailable",
            "warnings": [f"{symbol} not in demo universe.", DEMO_WARNING],
        }

    try:
        import yfinance as yf

        stock = yf.Ticker(symbol)
        info: dict[str, Any] = {}
        try:
            info = stock.info or {}
        except Exception:
            pass
        fast_info = getattr(stock, "fast_info", None)

        def fast(name: str) -> Any:
            if fast_info is None:
                return None
            return getattr(fast_info, name, None)

        price = _safe_float(
            fast("last_price") or info.get("currentPrice") or info.get("regularMarketPrice")
        )
        previous = _safe_float(fast("previous_close") or info.get("previousClose"))
        change = price - previous if price is not None and previous not in (None, 0) else None
        change_pct = change / previous * 100 if change is not None and previous else None

        if price is not None:
            return {
                "ticker": symbol,
                "price": price,
                "change": change,
                "change_pct": change_pct,
                "volume": _safe_float(info.get("volume") or fast("last_volume")),
                "market_cap": _safe_float(info.get("marketCap") or fast("market_cap")),
                "day_high": _safe_float(info.get("dayHigh") or fast("day_high")),
                "day_low": _safe_float(info.get("dayLow") or fast("day_low")),
                "fifty_two_week_high": _safe_float(info.get("fiftyTwoWeekHigh") or fast("year_high")),
                "fifty_two_week_low": _safe_float(info.get("fiftyTwoWeekLow") or fast("year_low")),
                "previous_close": previous,
                "source": "yfinance",
                "warnings": [],
            }
    except ImportError:
        pass
    except Exception as exc:
        logger.debug("yfinance quote failed for %s: %s", symbol, exc)

    try:
        from tradingagents.providers.market.fallbacks import get_provider_quote_fallback

        fallback = get_provider_quote_fallback(symbol)
        if fallback:
            return {**fallback, "warnings": fallback.get("warnings", [])}
    except Exception as exc:
        logger.debug("provider fallback quote failed for %s: %s", symbol, exc)

    return {
        "ticker": symbol,
        "price": None,
        "source": "unavailable",
        "warnings": ["No quote source returned data."],
    }


def get_profile(ticker: str) -> dict[str, Any]:
    """Return company profile dict. Falls back gracefully."""
    from tradingagents.providers.demo.provider import (
        is_demo_mode,
        get_demo_profile,
        DEMO_WARNING,
    )

    symbol = ticker.upper().strip()

    if is_demo_mode():
        demo = get_demo_profile(symbol)
        if demo:
            return demo
        return {
            "ticker": symbol,
            "name": None,
            "source": "demo_unavailable",
            "warnings": [f"{symbol} not in demo universe.", DEMO_WARNING],
        }

    try:
        import yfinance as yf

        info = yf.Ticker(symbol).info or {}
        if info.get("shortName") or info.get("longName"):
            return {
                "ticker": symbol,
                "name": info.get("longName") or info.get("shortName"),
                "sector": info.get("sector"),
                "industry": info.get("industry"),
                "exchange": info.get("exchange"),
                "website": info.get("website"),
                "summary": (info.get("longBusinessSummary") or "")[:500],
                "source": "yfinance",
                "warnings": [],
            }
    except ImportError:
        pass
    except Exception as exc:
        logger.debug("yfinance profile failed for %s: %s", symbol, exc)

    return {
        "ticker": symbol,
        "name": None,
        "source": "unavailable",
        "warnings": ["No profile source returned data."],
    }


def get_price_history(ticker: str, *, days: int = 30) -> list[dict[str, Any]]:
    """Return OHLCV rows as JSON-safe dicts."""
    from tradingagents.providers.demo.provider import is_demo_mode, get_demo_price_history

    symbol = ticker.upper().strip()

    if is_demo_mode():
        return get_demo_price_history(symbol, days=days)

    try:
        import yfinance as yf
        import pandas as pd

        hist = yf.Ticker(symbol).history(period=f"{days}d")
        if hist is None or hist.empty:
            return []
        rows: list[dict[str, Any]] = []
        for idx_dt, row in hist.iterrows():
            date_str = idx_dt.date().isoformat() if hasattr(idx_dt, "date") else str(idx_dt)[:10]
            rows.append({
                "date": date_str,
                "open": round(float(row.get("Open", 0) or 0), 2),
                "high": round(float(row.get("High", 0) or 0), 2),
                "low": round(float(row.get("Low", 0) or 0), 2),
                "close": round(float(row.get("Close", 0) or 0), 2),
                "volume": int(row.get("Volume", 0) or 0),
            })
        return rows
    except ImportError:
        pass
    except Exception as exc:
        logger.debug("yfinance price history failed for %s: %s", symbol, exc)

    return []
