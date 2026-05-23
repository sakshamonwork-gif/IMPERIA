"""Financial Modeling Prep (FMP) provider adapter.

Provides:
- get_fmp_quote()
- get_fmp_profile()
- get_fmp_fundamentals()
- get_fmp_news()
- get_fmp_income_statement()
- get_fmp_balance_sheet()
- get_fmp_cash_flow()
- get_fmp_ratios()
- get_fmp_key_metrics()
- get_fmp_financial_growth()
- get_fmp_enterprise_values()

FMP REST API docs: https://financialmodelingprep.com/developer/docs
Free tier supports 250 calls/day. Graceful degradation on missing key.
"""

from __future__ import annotations

import logging
from typing import Any

from tradingagents.infra.config import get_fmp_api_key
from tradingagents.infra.http import safe_get_json
from tradingagents.providers.demo.provider import is_demo_mode

logger = logging.getLogger(__name__)

_FMP_BASE = "https://financialmodelingprep.com/api/v3"


def _key() -> str | None:
    return get_fmp_api_key()


def get_fmp_quote(ticker: str) -> dict[str, Any] | None:
    """Return live quote dict from FMP or None on failure/unconfigured."""
    if is_demo_mode():
        from tradingagents.providers.demo.provider import get_demo_quote
        return get_demo_quote(ticker)

    api_key = _key()
    if not api_key:
        return None

    symbol = ticker.upper().strip()
    data = safe_get_json(
        f"{_FMP_BASE}/quote/{symbol}",
        params={"apikey": api_key},
        source="fmp_quote",
        attempts=2,
    )
    if not data or not isinstance(data, list) or not data[0]:
        return None

    item = data[0]
    try:
        price = float(item.get("price") or 0) or None
        change = float(item.get("change") or 0) or None
        prev = float(item.get("previousClose") or 0) or None
        change_pct = (change / prev * 100) if change and prev else item.get("changesPercentage")
        return {
            "ticker": symbol,
            "price": price,
            "change": change,
            "change_pct": float(change_pct) if change_pct is not None else None,
            "volume": item.get("volume"),
            "market_cap": item.get("marketCap"),
            "day_high": item.get("dayHigh"),
            "day_low": item.get("dayLow"),
            "fifty_two_week_high": item.get("yearHigh"),
            "fifty_two_week_low": item.get("yearLow"),
            "name": item.get("name"),
            "exchange": item.get("exchange"),
            "source": "fmp",
            "warnings": [],
        }
    except Exception as exc:
        logger.debug("fmp_quote parse failed ticker=%s error=%s", symbol, exc)
        return None


def get_fmp_profile(ticker: str) -> dict[str, Any] | None:
    """Return company profile from FMP or None on failure/unconfigured."""
    if is_demo_mode():
        from tradingagents.providers.demo.provider import get_demo_profile
        return get_demo_profile(ticker)

    api_key = _key()
    if not api_key:
        return None

    symbol = ticker.upper().strip()
    data = safe_get_json(
        f"{_FMP_BASE}/profile/{symbol}",
        params={"apikey": api_key},
        source="fmp_profile",
        attempts=2,
    )
    if not data or not isinstance(data, list) or not data[0]:
        return None

    item = data[0]
    try:
        return {
            "ticker": symbol,
            "name": item.get("companyName"),
            "exchange": item.get("exchangeShortName"),
            "sector": item.get("sector"),
            "industry": item.get("industry"),
            "country": item.get("country"),
            "description": item.get("description"),
            "website": item.get("website"),
            "employees": item.get("fullTimeEmployees"),
            "ceo": item.get("ceo"),
            "image": item.get("image"),
            "source": "fmp",
            "warnings": [],
        }
    except Exception as exc:
        logger.debug("fmp_profile parse failed ticker=%s error=%s", symbol, exc)
        return None


def get_fmp_fundamentals(ticker: str) -> dict[str, Any] | None:
    """Return key fundamentals from FMP or None on failure/unconfigured."""
    if is_demo_mode():
        from tradingagents.providers.demo.provider import get_demo_fundamentals
        return get_demo_fundamentals(ticker)

    api_key = _key()
    if not api_key:
        return None

    symbol = ticker.upper().strip()
    data = safe_get_json(
        f"{_FMP_BASE}/key-metrics-ttm/{symbol}",
        params={"apikey": api_key},
        source="fmp_fundamentals",
        attempts=2,
    )
    if not data or not isinstance(data, list) or not data[0]:
        return None

    item = data[0]
    try:
        return {
            "ticker": symbol,
            "pe_ratio": item.get("peRatioTTM"),
            "pb_ratio": item.get("pbRatioTTM"),
            "ps_ratio": item.get("priceToSalesRatioTTM"),
            "ev_ebitda": item.get("enterpriseValueOverEBITDATTM"),
            "peg_ratio": item.get("pegRatioTTM"),
            "revenue_per_share": item.get("revenuePerShareTTM"),
            "roe": item.get("roeTTM"),
            "roa": item.get("roaTTM"),
            "debt_to_equity": item.get("debtToEquityTTM"),
            "current_ratio": item.get("currentRatioTTM"),
            "gross_margin": item.get("grossProfitMarginTTM"),
            "operating_margin": item.get("operatingProfitMarginTTM"),
            "profit_margin": item.get("netProfitMarginTTM"),
            "dividend_yield": item.get("dividendYieldTTM"),
            "source": "fmp",
            "warnings": [],
        }
    except Exception as exc:
        logger.debug("fmp_fundamentals parse failed ticker=%s error=%s", symbol, exc)
        return None


def get_fmp_news(ticker: str, *, limit: int = 10) -> list[dict[str, Any]]:
    """Return ticker-specific stock news from FMP or [] on failure/unconfigured."""
    if is_demo_mode():
        from tradingagents.providers.demo.provider import get_demo_news
        return get_demo_news(ticker, limit=limit)

    api_key = _key()
    if not api_key:
        return []

    symbol = ticker.upper().strip()
    data = safe_get_json(
        f"{_FMP_BASE}/stock_news",
        params={"tickers": symbol, "limit": limit, "apikey": api_key},
        source="fmp_news",
        attempts=2,
    )
    if not data or not isinstance(data, list):
        return []

    items: list[dict[str, Any]] = []
    for item in data[:limit]:
        if not isinstance(item, dict):
            continue
        title = item.get("title") or ""
        items.append(
            {
                "title": title,
                "headline": title,
                "summary": item.get("text") or item.get("summary") or title,
                "url": item.get("url"),
                "source": item.get("site") or "fmp",
                "provider": "fmp",
                "published_at": item.get("publishedDate"),
                "tickers_mentioned": [symbol],
            }
        )
    return items


def get_fmp_income_statement(ticker: str, period: str = "annual") -> list[dict[str, Any]] | None:
    """Fetch income statement from FMP."""
    symbol = ticker.upper().strip()
    if is_demo_mode():
        return _get_demo_income_statement(symbol, period)

    api_key = _key()
    if not api_key:
        return None

    try:
        data = safe_get_json(
            f"{_FMP_BASE}/income-statement/{symbol}",
            params={"period": period, "apikey": api_key, "limit": 40},
            source="fmp_income_statement",
            attempts=2,
        )
        if isinstance(data, list):
            return data
        return None
    except Exception as exc:
        logger.warning("FMP income statement fetch failed for %s: %s", symbol, exc)
        return None


def get_fmp_balance_sheet(ticker: str, period: str = "annual") -> list[dict[str, Any]] | None:
    """Fetch balance sheet from FMP."""
    symbol = ticker.upper().strip()
    if is_demo_mode():
        return _get_demo_balance_sheet(symbol, period)

    api_key = _key()
    if not api_key:
        return None

    try:
        data = safe_get_json(
            f"{_FMP_BASE}/balance-sheet-statement/{symbol}",
            params={"period": period, "apikey": api_key, "limit": 40},
            source="fmp_balance_sheet",
            attempts=2,
        )
        if isinstance(data, list):
            return data
        return None
    except Exception as exc:
        logger.warning("FMP balance sheet fetch failed for %s: %s", symbol, exc)
        return None


def get_fmp_cash_flow(ticker: str, period: str = "annual") -> list[dict[str, Any]] | None:
    """Fetch cash flow from FMP."""
    symbol = ticker.upper().strip()
    if is_demo_mode():
        return _get_demo_cash_flow(symbol, period)

    api_key = _key()
    if not api_key:
        return None

    try:
        data = safe_get_json(
            f"{_FMP_BASE}/cash-flow-statement/{symbol}",
            params={"period": period, "apikey": api_key, "limit": 40},
            source="fmp_cash_flow",
            attempts=2,
        )
        if isinstance(data, list):
            return data
        return None
    except Exception as exc:
        logger.warning("FMP cash flow fetch failed for %s: %s", symbol, exc)
        return None


def get_fmp_ratios(ticker: str, period: str = "annual") -> list[dict[str, Any]] | None:
    """Fetch financial ratios from FMP."""
    symbol = ticker.upper().strip()
    if is_demo_mode():
        return _get_demo_ratios(symbol, period)

    api_key = _key()
    if not api_key:
        return None

    try:
        data = safe_get_json(
            f"{_FMP_BASE}/ratios/{symbol}",
            params={"period": period, "apikey": api_key, "limit": 40},
            source="fmp_ratios",
            attempts=2,
        )
        if isinstance(data, list):
            return data
        return None
    except Exception as exc:
        logger.warning("FMP ratios fetch failed for %s: %s", symbol, exc)
        return None


def get_fmp_key_metrics(ticker: str, period: str = "annual") -> list[dict[str, Any]] | None:
    """Fetch key metrics from FMP."""
    symbol = ticker.upper().strip()
    if is_demo_mode():
        return _get_demo_key_metrics(symbol, period)

    api_key = _key()
    if not api_key:
        return None

    try:
        data = safe_get_json(
            f"{_FMP_BASE}/key-metrics/{symbol}",
            params={"period": period, "apikey": api_key, "limit": 40},
            source="fmp_key_metrics",
            attempts=2,
        )
        if isinstance(data, list):
            return data
        return None
    except Exception as exc:
        logger.warning("FMP key metrics fetch failed for %s: %s", symbol, exc)
        return None


def get_fmp_financial_growth(ticker: str, period: str = "annual") -> list[dict[str, Any]] | None:
    """Fetch financial growth from FMP."""
    symbol = ticker.upper().strip()
    if is_demo_mode():
        return _get_demo_financial_growth(symbol, period)

    api_key = _key()
    if not api_key:
        return None

    try:
        data = safe_get_json(
            f"{_FMP_BASE}/financial-growth/{symbol}",
            params={"period": period, "apikey": api_key, "limit": 40},
            source="fmp_financial_growth",
            attempts=2,
        )
        if isinstance(data, list):
            return data
        return None
    except Exception as exc:
        logger.warning("FMP financial growth fetch failed for %s: %s", symbol, exc)
        return None


def get_fmp_enterprise_values(ticker: str, period: str = "annual") -> list[dict[str, Any]] | None:
    """Fetch enterprise values from FMP."""
    symbol = ticker.upper().strip()
    if is_demo_mode():
        return _get_demo_enterprise_values(symbol, period)

    api_key = _key()
    if not api_key:
        return None

    try:
        data = safe_get_json(
            f"{_FMP_BASE}/enterprise-values/{symbol}",
            params={"period": period, "apikey": api_key, "limit": 40},
            source="fmp_enterprise_values",
            attempts=2,
        )
        if isinstance(data, list):
            return data
        return None
    except Exception as exc:
        logger.warning("FMP enterprise values fetch failed for %s: %s", symbol, exc)
        return None


# --- FMP Demo / Mock Data Generators ---

def _get_demo_income_statement(symbol: str, period: str) -> list[dict[str, Any]]:
    years = [2022, 2023, 2024] if period == "annual" else [2024]
    p_keys = ["FY"] if period == "annual" else ["Q1", "Q2", "Q3"]
    
    rev_base = 380_000_000_000 if symbol == "AAPL" else 100_000_000_000
    
    reports = []
    for y in years:
        for p in p_keys:
            mult = 1.0 + (y - 2022) * 0.05
            if period != "annual":
                mult *= 0.25
            reports.append({
                "date": f"{y}-09-30" if period == "annual" else f"{y}-03-31",
                "symbol": symbol,
                "reportedCurrency": "USD",
                "period": p,
                "revenue": int(rev_base * mult),
                "costOfRevenue": int(rev_base * 0.55 * mult),
                "grossProfit": int(rev_base * 0.45 * mult),
                "operatingIncome": int(rev_base * 0.30 * mult),
                "netIncome": int(rev_base * 0.25 * mult),
                "eps": 6.16 * (mult if period == "annual" else 1.0),
                "epsdiluted": 6.13 * (mult if period == "annual" else 1.0),
            })
    return reports


def _get_demo_balance_sheet(symbol: str, period: str) -> list[dict[str, Any]]:
    years = [2022, 2023, 2024] if period == "annual" else [2024]
    p_keys = ["FY"] if period == "annual" else ["Q1", "Q2", "Q3"]
    
    rev_base = 380_000_000_000 if symbol == "AAPL" else 100_000_000_000
    asset_base = rev_base * 0.90
    
    reports = []
    for y in years:
        for p in p_keys:
            mult = 1.0 + (y - 2022) * 0.05
            reports.append({
                "date": f"{y}-09-30" if period == "annual" else f"{y}-03-31",
                "symbol": symbol,
                "reportedCurrency": "USD",
                "period": p,
                "totalAssets": int(asset_base * mult),
                "totalCurrentAssets": int(asset_base * 0.40 * mult),
                "totalLiabilities": int(asset_base * 0.60 * mult),
                "totalCurrentLiabilities": int(asset_base * 0.30 * mult),
                "cashAndCashEquivalents": int(asset_base * 0.15 * mult),
                "cashAndShortTermInvestments": int(asset_base * 0.25 * mult),
                "longTermDebt": int(asset_base * 0.20 * mult),
                "shortTermDebt": int(asset_base * 0.05 * mult),
                "totalStockholdersEquity": int(asset_base * 0.30 * mult),
            })
    return reports


def _get_demo_cash_flow(symbol: str, period: str) -> list[dict[str, Any]]:
    years = [2022, 2023, 2024] if period == "annual" else [2024]
    p_keys = ["FY"] if period == "annual" else ["Q1", "Q2", "Q3"]
    
    rev_base = 380_000_000_000 if symbol == "AAPL" else 100_000_000_000
    
    reports = []
    for y in years:
        for p in p_keys:
            mult = 1.0 + (y - 2022) * 0.05
            if period != "annual":
                mult *= 0.25
            reports.append({
                "date": f"{y}-09-30" if period == "annual" else f"{y}-03-31",
                "symbol": symbol,
                "reportedCurrency": "USD",
                "period": p,
                "netCashProvidedByOperatingActivities": int(rev_base * 0.28 * mult),
                "capitalExpenditure": int(rev_base * 0.03 * mult),
                "netIncome": int(rev_base * 0.25 * mult),
                "freeCashFlow": int(rev_base * 0.25 * mult),
            })
    return reports


def _get_demo_ratios(symbol: str, period: str) -> list[dict[str, Any]]:
    years = [2022, 2023, 2024] if period == "annual" else [2024]
    p_keys = ["FY"] if period == "annual" else ["Q1", "Q2", "Q3"]
    
    reports = []
    for y in years:
        for p in p_keys:
            reports.append({
                "date": f"{y}-09-30" if period == "annual" else f"{y}-03-31",
                "symbol": symbol,
                "period": p,
                "currentRatio": 1.25,
                "quickRatio": 1.02,
                "cashRatio": 0.35,
                "grossProfitMargin": 0.45,
                "operatingProfitMargin": 0.30,
                "netProfitMargin": 0.25,
                "returnOnEquity": 1.22,
                "returnOnAssets": 0.28,
                "priceEarningsRatio": 30.5,
                "priceToBookRatio": 5.5,
                "priceToSalesRatio": 8.0,
                "priceEarningsToGrowthRatio": 1.45,
            })
    return reports


def _get_demo_key_metrics(symbol: str, period: str) -> list[dict[str, Any]]:
    years = [2022, 2023, 2024] if period == "annual" else [2024]
    p_keys = ["FY"] if period == "annual" else ["Q1", "Q2", "Q3"]
    
    reports = []
    for y in years:
        for p in p_keys:
            reports.append({
                "date": f"{y}-09-30" if period == "annual" else f"{y}-03-31",
                "symbol": symbol,
                "period": p,
                "peRatio": 30.5,
                "priceToSalesRatio": 8.0,
                "pbRatio": 5.5,
                "enterpriseValueOverEBITDA": 22.0,
                "debtToEquity": 1.5,
                "currentRatio": 1.25,
                "bookValuePerShare": 5.65,
                "revenuePerShare": 25.30,
                "netIncomePerShare": 6.16,
            })
    return reports


def _get_demo_financial_growth(symbol: str, period: str) -> list[dict[str, Any]]:
    years = [2022, 2023, 2024] if period == "annual" else [2024]
    p_keys = ["FY"] if period == "annual" else ["Q1", "Q2", "Q3"]
    
    reports = []
    for y in years:
        for p in p_keys:
            reports.append({
                "date": f"{y}-09-30" if period == "annual" else f"{y}-03-31",
                "symbol": symbol,
                "period": p,
                "revenueGrowth": 0.052,
                "grossProfitGrowth": 0.061,
                "operatingIncomeGrowth": 0.082,
                "netIncomeGrowth": 0.088,
                "epsgrowth": 0.085,
                "epsdilutedGrowth": 0.083,
            })
    return reports


def _get_demo_enterprise_values(symbol: str, period: str) -> list[dict[str, Any]]:
    years = [2022, 2023, 2024] if period == "annual" else [2024]
    p_keys = ["FY"] if period == "annual" else ["Q1", "Q2", "Q3"]
    
    rev_base = 380_000_000_000 if symbol == "AAPL" else 100_000_000_000
    
    reports = []
    for y in years:
        for p in p_keys:
            reports.append({
                "date": f"{y}-09-30" if period == "annual" else f"{y}-03-31",
                "symbol": symbol,
                "stockPrice": 211.50,
                "numberOfShares": 15000000000,
                "marketCapitalization": int(rev_base * 8),
                "minusCashAndCashEquivalents": int(rev_base * 0.15),
                "addTotalDebt": int(rev_base * 0.25),
                "enterpriseValue": int(rev_base * 8.1),
            })
    return reports
