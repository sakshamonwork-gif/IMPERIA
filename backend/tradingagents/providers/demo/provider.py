"""Deterministic demo data for IMPERIA offline/test mode.

Demo mode provides stable, educational sample data so research can proceed
without live API keys. Activated by IMPERIA_DEMO_MODE=true.
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from typing import Any

DEMO_SOURCE = "IMPERIA demo"
DEMO_WARNING = "Demo mode: sample educational data, not live market data."

DEMO_UNIVERSE: list[str] = [
    "AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "TSLA", "NFLX",
    "AMD", "AVGO", "JPM", "BAC", "V", "MA", "XOM", "CVX", "UNH", "LLY",
    "WMT", "COST", "SPY", "QQQ", "VOO", "VTI", "IWM",
]

_DEMO_QUOTES: dict[str, dict[str, Any]] = {
    "AAPL":  {"price": 211.50, "change_pct":  1.23, "volume":  58_000_000, "market_cap": 3_200_000_000_000},
    "MSFT":  {"price": 445.20, "change_pct":  0.87, "volume":  22_000_000, "market_cap": 3_300_000_000_000},
    "NVDA":  {"price": 138.50, "change_pct":  3.41, "volume": 290_000_000, "market_cap": 3_400_000_000_000},
    "GOOGL": {"price": 180.40, "change_pct":  0.55, "volume":  24_000_000, "market_cap": 2_200_000_000_000},
    "AMZN":  {"price": 225.30, "change_pct":  1.10, "volume":  40_000_000, "market_cap": 2_400_000_000_000},
    "META":  {"price": 604.20, "change_pct":  2.15, "volume":  15_000_000, "market_cap": 1_500_000_000_000},
    "TSLA":  {"price": 178.50, "change_pct": -1.20, "volume":  80_000_000, "market_cap":   570_000_000_000},
    "AMD":   {"price":  178.30, "change_pct":  2.40, "volume":  55_000_000, "market_cap":   290_000_000_000},
    "AVGO":  {"price": 1750.00, "change_pct": 0.65, "volume":   4_200_000, "market_cap":   820_000_000_000},
    "JPM":   {"price":  245.80, "change_pct": 0.30, "volume":   8_000_000, "market_cap":   710_000_000_000},
    "SPY":   {"price":  590.20, "change_pct": 0.42, "volume":  72_000_000, "market_cap":             None},
    "QQQ":   {"price":  510.40, "change_pct": 0.88, "volume":  40_000_000, "market_cap":             None},
}

_DEMO_PROFILES: dict[str, dict[str, Any]] = {
    "AAPL":  {"name": "Apple Inc.",            "sector": "Technology",              "industry": "Consumer Electronics"},
    "MSFT":  {"name": "Microsoft Corporation", "sector": "Technology",              "industry": "Software"},
    "NVDA":  {"name": "NVIDIA Corporation",    "sector": "Technology",              "industry": "Semiconductors"},
    "GOOGL": {"name": "Alphabet Inc.",         "sector": "Communication Services",  "industry": "Internet"},
    "AMZN":  {"name": "Amazon.com Inc.",       "sector": "Consumer Discretionary",  "industry": "E-Commerce"},
    "META":  {"name": "Meta Platforms Inc.",   "sector": "Communication Services",  "industry": "Social Media"},
    "TSLA":  {"name": "Tesla Inc.",            "sector": "Consumer Discretionary",  "industry": "Electric Vehicles"},
    "AMD":   {"name": "Advanced Micro Devices, Inc.", "sector": "Technology",       "industry": "Semiconductors"},
    "AVGO":  {"name": "Broadcom Inc.",         "sector": "Technology",              "industry": "Semiconductors"},
    "JPM":   {"name": "JPMorgan Chase & Co.",  "sector": "Financial Services",      "industry": "Banking"},
    "SPY":   {"name": "SPDR S&P 500 ETF",      "sector": "ETF",                     "industry": "Large Blend"},
    "QQQ":   {"name": "Invesco QQQ Trust",     "sector": "ETF",                     "industry": "Technology"},
}

_DEMO_NEWS: list[dict[str, Any]] = [
    {
        "title": "Demo: AI infrastructure spending continues to drive semiconductor demand",
        "source": DEMO_SOURCE,
        "provider": DEMO_SOURCE,
        "published_at": datetime.now(timezone.utc).isoformat(),
        "summary": "Sample news: hyperscaler capex remains elevated as AI workloads expand.",
        "url": "https://example.com/imperia-demo/news/1",
    },
    {
        "title": "Demo: Federal Reserve holds rates steady amid mixed economic signals",
        "source": DEMO_SOURCE,
        "provider": DEMO_SOURCE,
        "published_at": datetime.now(timezone.utc).isoformat(),
        "summary": "Sample news: FOMC vote unanimous; next meeting in six weeks.",
        "url": "https://example.com/imperia-demo/news/2",
    },
    {
        "title": "Demo: Sector rotation into defensives as volatility index ticks higher",
        "source": DEMO_SOURCE,
        "provider": DEMO_SOURCE,
        "published_at": datetime.now(timezone.utc).isoformat(),
        "summary": "Sample news: VIX rose 8% week-over-week; utilities and staples outperforming.",
        "url": "https://example.com/imperia-demo/news/3",
    },
]


def is_demo_mode() -> bool:
    return os.getenv("IMPERIA_DEMO_MODE", "false").lower() in {"1", "true", "yes", "on"}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _idx(symbol: str) -> int:
    return abs(sum(ord(c) for c in symbol.upper())) % 100


def get_demo_quote(ticker: str) -> dict[str, Any] | None:
    symbol = ticker.upper()
    if symbol not in DEMO_UNIVERSE:
        return None
    fixture = _DEMO_QUOTES.get(symbol, {})
    idx = _idx(symbol)
    price = float(fixture.get("price") or (38 + idx * 4.75))
    change_pct_val = fixture.get("change_pct")
    change_pct = float(change_pct_val if change_pct_val is not None else ((idx % 9) - 4) * 0.42)
    previous_close = price / (1 + change_pct / 100) if change_pct != -100 else price
    return {
        "ticker": symbol,
        "price": round(price, 2),
        "change": round(price - previous_close, 2),
        "change_pct": round(change_pct, 2),
        "volume": fixture.get("volume") or int(5_000_000 + idx * 350_000),
        "market_cap": fixture.get("market_cap"),
        "day_high": round(price * 1.018, 2),
        "day_low": round(price * 0.982, 2),
        "fifty_two_week_high": round(price * 1.24, 2),
        "fifty_two_week_low": round(price * 0.72, 2),
        "source": DEMO_SOURCE,
        "warnings": [DEMO_WARNING],
    }


def get_demo_profile(ticker: str) -> dict[str, Any] | None:
    symbol = ticker.upper()
    if symbol not in DEMO_UNIVERSE:
        return None
    fixture = _DEMO_PROFILES.get(symbol, {})
    idx = _idx(symbol)
    sectors = ["Technology", "Financial Services", "Healthcare", "Consumer Cyclical", "Industrials"]
    return {
        "ticker": symbol,
        "name": fixture.get("name") or f"{symbol} Demo Corp",
        "sector": fixture.get("sector") or sectors[idx % len(sectors)],
        "industry": fixture.get("industry") or "Demo Industry",
        "exchange": "NASDAQ" if idx % 2 else "NYSE",
        "summary": f"Sample IMPERIA demo profile for {symbol}. Educational data only.",
        "source": DEMO_SOURCE,
        "warnings": [DEMO_WARNING],
    }


def get_demo_news(ticker: str, *, limit: int = 5) -> list[dict[str, Any]]:
    symbol = ticker.upper()
    return [
        {**item, "tickers_mentioned": [symbol]}
        for item in _DEMO_NEWS[:limit]
    ]


def get_demo_macro() -> dict[str, Any]:
    return {
        "fed_funds_rate": 4.5,
        "cpi_yoy": 3.1,
        "unemployment": 4.0,
        "ten_year_yield": 4.35,
        "source": DEMO_SOURCE,
        "warnings": [DEMO_WARNING],
    }


def get_demo_fundamentals(ticker: str) -> dict[str, Any] | None:
    symbol = ticker.upper()
    if symbol not in DEMO_UNIVERSE:
        return None
    idx = _idx(symbol)
    quote = _DEMO_QUOTES.get(symbol, {})
    price = float(quote.get("price") or (38 + idx * 4.75))
    market_cap = float(quote.get("market_cap") or (25_000_000_000 + idx * 7_500_000_000))
    eps = round(price / (15 + idx % 10), 2)
    return {
        "ticker": symbol,
        "market_cap": market_cap,
        "pe_ratio": round(price / eps, 2) if eps else None,
        "forward_pe": round(price / (eps * 1.12), 2) if eps else None,
        "peg_ratio": round(1.5 + idx * 0.02, 2),
        "eps": eps,
        "revenue": round(market_cap * 0.12, 0),
        "profit_margin": round(0.18 + (idx % 15) * 0.008, 3),
        "source": DEMO_SOURCE,
        "warnings": [DEMO_WARNING],
    }


def get_demo_price_history(ticker: str, *, days: int = 30) -> list[dict[str, Any]]:
    symbol = ticker.upper()
    idx = _idx(symbol)
    base_price = float(_DEMO_QUOTES.get(symbol, {}).get("price") or (38 + idx * 4.75))
    today = date.today()
    price = base_price * 0.85
    rows: list[dict[str, Any]] = []
    for i in range(days):
        d = today - timedelta(days=days - i)
        price = price * (1 + ((i + idx) % 7 - 3) * 0.003)
        rows.append({
            "date": d.isoformat(),
            "open": round(price * 0.998, 2),
            "high": round(price * 1.012, 2),
            "low": round(price * 0.988, 2),
            "close": round(price, 2),
            "volume": int(5_000_000 + idx * 200_000),
        })
    return rows
