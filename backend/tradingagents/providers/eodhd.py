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


def get_eodhd_financial_statements(ticker: str) -> dict[str, Any] | None:
    """Return raw Financials block from EODHD fundamentals API."""
    from tradingagents.providers.demo.provider import is_demo_mode
    if is_demo_mode():
        return _get_demo_financials(ticker)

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
    if isinstance(data, dict):
        return data.get("Financials")
    return None


def _get_demo_financials(symbol: str) -> dict[str, Any]:
    """Generate realistic EODHD financials mock data."""
    years = ["2024-09-30", "2023-09-30", "2022-09-30"]
    quarters = ["2024-09-30", "2024-06-30", "2024-03-31"]
    rev_base = 380_000_000_000 if symbol.upper() == "AAPL" else 100_000_000_000

    def make_is(date_str, mult):
        return {
            "date": date_str,
            "filing_date": date_str,
            "currency_symbol": "USD",
            "totalRevenue": str(int(rev_base * mult)),
            "costOfRevenue": str(int(rev_base * 0.55 * mult)),
            "grossProfit": str(int(rev_base * 0.45 * mult)),
            "operatingIncome": str(int(rev_base * 0.30 * mult)),
            "netIncome": str(int(rev_base * 0.25 * mult)),
        }

    def make_bs(date_str, mult):
        asset_base = rev_base * 0.90
        return {
            "date": date_str,
            "filing_date": date_str,
            "currency_symbol": "USD",
            "totalAssets": str(int(asset_base * mult)),
            "totalCurrentAssets": str(int(asset_base * 0.40 * mult)),
            "totalLiabilities": str(int(asset_base * 0.60 * mult)),
            "totalCurrentLiabilities": str(int(asset_base * 0.30 * mult)),
            "cashAndCashEquivalents": str(int(asset_base * 0.15 * mult)),
            "cashAndShortTermInvestments": str(int(asset_base * 0.25 * mult)),
            "longTermDebt": str(int(asset_base * 0.20 * mult)),
            "shortTermDebt": str(int(asset_base * 0.05 * mult)),
            "totalStockholderEquity": str(int(asset_base * 0.30 * mult)),
            "commonStockSharesOutstanding": "15000000000",
        }

    def make_cf(date_str, mult):
        return {
            "date": date_str,
            "filing_date": date_str,
            "currency_symbol": "USD",
            "totalCashFromOperatingActivities": str(int(rev_base * 0.28 * mult)),
            "capitalExpenditures": str(int(rev_base * 0.03 * mult)),
            "netIncome": str(int(rev_base * 0.25 * mult)),
        }

    income_yearly = {}
    income_quarterly = {}
    balance_yearly = {}
    balance_quarterly = {}
    cash_yearly = {}
    cash_quarterly = {}

    for idx, d in enumerate(years):
        mult = 1.0 - idx * 0.05
        income_yearly[d] = make_is(d, mult)
        balance_yearly[d] = make_bs(d, mult)
        cash_yearly[d] = make_cf(d, mult)

    for idx, d in enumerate(quarters):
        mult = 0.25
        income_quarterly[d] = make_is(d, mult)
        balance_quarterly[d] = make_bs(d, mult)
        cash_quarterly[d] = make_cf(d, mult)

    return {
        "Income_Statement": {
            "yearly": income_yearly,
            "quarterly": income_quarterly,
        },
        "Balance_Sheet": {
            "yearly": balance_yearly,
            "quarterly": balance_quarterly,
        },
        "Cash_Flow": {
            "yearly": cash_yearly,
            "quarterly": cash_quarterly,
        }
    }

