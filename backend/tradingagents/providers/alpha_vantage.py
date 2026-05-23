"""Alpha Vantage provider adapter.

Provides:
- get_alpha_income_statement()
- get_alpha_balance_sheet()
- get_alpha_cash_flow()
- get_alpha_overview()
- get_alpha_earnings()

Supports real API calls using config keys and deterministic demo data.
"""

from __future__ import annotations

import logging
import os
from typing import Any

from tradingagents.infra.config import get_alpha_vantage_api_key
from tradingagents.infra.http import safe_get_json
from tradingagents.providers.demo.provider import is_demo_mode

logger = logging.getLogger(__name__)

_ALPHA_VANTAGE_URL = "https://www.alphavantage.co/query"


def _key() -> str | None:
    return get_alpha_vantage_api_key()


def get_alpha_income_statement(ticker: str) -> dict[str, Any] | None:
    """Fetch income statement from Alpha Vantage."""
    symbol = ticker.upper().strip()
    if is_demo_mode():
        return _get_demo_income_statement(symbol)

    api_key = _key()
    if not api_key:
        return None

    try:
        data = safe_get_json(
            _ALPHA_VANTAGE_URL,
            params={
                "function": "INCOME_STATEMENT",
                "symbol": symbol,
                "apikey": api_key,
            },
            source="alpha_vantage_income",
            attempts=2,
        )
        if isinstance(data, dict) and "annualReports" in data:
            return data
        return None
    except Exception as exc:
        logger.warning("Alpha Vantage income statement fetch failed for %s: %s", symbol, exc)
        return None


def get_alpha_balance_sheet(ticker: str) -> dict[str, Any] | None:
    """Fetch balance sheet from Alpha Vantage."""
    symbol = ticker.upper().strip()
    if is_demo_mode():
        return _get_demo_balance_sheet(symbol)

    api_key = _key()
    if not api_key:
        return None

    try:
        data = safe_get_json(
            _ALPHA_VANTAGE_URL,
            params={
                "function": "BALANCE_SHEET",
                "symbol": symbol,
                "apikey": api_key,
            },
            source="alpha_vantage_balance",
            attempts=2,
        )
        if isinstance(data, dict) and "annualReports" in data:
            return data
        return None
    except Exception as exc:
        logger.warning("Alpha Vantage balance sheet fetch failed for %s: %s", symbol, exc)
        return None


def get_alpha_cash_flow(ticker: str) -> dict[str, Any] | None:
    """Fetch cash flow statement from Alpha Vantage."""
    symbol = ticker.upper().strip()
    if is_demo_mode():
        return _get_demo_cash_flow(symbol)

    api_key = _key()
    if not api_key:
        return None

    try:
        data = safe_get_json(
            _ALPHA_VANTAGE_URL,
            params={
                "function": "CASH_FLOW",
                "symbol": symbol,
                "apikey": api_key,
            },
            source="alpha_vantage_cashflow",
            attempts=2,
        )
        if isinstance(data, dict) and "annualReports" in data:
            return data
        return None
    except Exception as exc:
        logger.warning("Alpha Vantage cash flow fetch failed for %s: %s", symbol, exc)
        return None


def get_alpha_overview(ticker: str) -> dict[str, Any] | None:
    """Fetch company overview from Alpha Vantage."""
    symbol = ticker.upper().strip()
    if is_demo_mode():
        return _get_demo_overview(symbol)

    api_key = _key()
    if not api_key:
        return None

    try:
        data = safe_get_json(
            _ALPHA_VANTAGE_URL,
            params={
                "function": "OVERVIEW",
                "symbol": symbol,
                "apikey": api_key,
            },
            source="alpha_vantage_overview",
            attempts=2,
        )
        if isinstance(data, dict) and "Symbol" in data:
            return data
        return None
    except Exception as exc:
        logger.warning("Alpha Vantage overview fetch failed for %s: %s", symbol, exc)
        return None


def get_alpha_earnings(ticker: str) -> dict[str, Any] | None:
    """Fetch earnings data from Alpha Vantage."""
    symbol = ticker.upper().strip()
    if is_demo_mode():
        return _get_demo_earnings(symbol)

    api_key = _key()
    if not api_key:
        return None

    try:
        data = safe_get_json(
            _ALPHA_VANTAGE_URL,
            params={
                "function": "EARNINGS",
                "symbol": symbol,
                "apikey": api_key,
            },
            source="alpha_vantage_earnings",
            attempts=2,
        )
        if isinstance(data, dict) and "annualEarnings" in data:
            return data
        return None
    except Exception as exc:
        logger.warning("Alpha Vantage earnings fetch failed for %s: %s", symbol, exc)
        return None


# --- Demo / Mock Data Generators ---

def _get_demo_income_statement(symbol: str) -> dict[str, Any]:
    years = [2022, 2023, 2024]
    quarters = [("2024-09-30", "Q3"), ("2024-06-30", "Q2"), ("2024-03-31", "Q1")]
    
    rev_base = 380_000_000_000 if symbol == "AAPL" else 100_000_000_000
    
    annual_reports = []
    for y in years:
        mult = 1.0 + (y - 2022) * 0.05
        annual_reports.append({
            "fiscalDateEnding": f"{y}-09-30",
            "reportedCurrency": "USD",
            "totalRevenue": str(int(rev_base * mult)),
            "grossProfit": str(int(rev_base * 0.45 * mult)),
            "operatingIncome": str(int(rev_base * 0.30 * mult)),
            "netIncome": str(int(rev_base * 0.25 * mult)),
            "costOfRevenue": str(int(rev_base * 0.55 * mult)),
            "operatingExpenses": str(int(rev_base * 0.15 * mult)),
            "ebit": str(int(rev_base * 0.31 * mult)),
        })
        
    quarterly_reports = []
    for date_str, fq in quarters:
        mult = 0.25
        quarterly_reports.append({
            "fiscalDateEnding": date_str,
            "reportedCurrency": "USD",
            "totalRevenue": str(int(rev_base * mult)),
            "grossProfit": str(int(rev_base * 0.45 * mult)),
            "operatingIncome": str(int(rev_base * 0.30 * mult)),
            "netIncome": str(int(rev_base * 0.25 * mult)),
            "costOfRevenue": str(int(rev_base * 0.55 * mult)),
            "operatingExpenses": str(int(rev_base * 0.15 * mult)),
            "ebit": str(int(rev_base * 0.31 * mult)),
        })
        
    return {
        "symbol": symbol,
        "annualReports": annual_reports,
        "quarterlyReports": quarterly_reports,
    }


def _get_demo_balance_sheet(symbol: str) -> dict[str, Any]:
    years = [2022, 2023, 2024]
    quarters = [("2024-09-30", "Q3"), ("2024-06-30", "Q2"), ("2024-03-31", "Q1")]
    
    rev_base = 380_000_000_000 if symbol == "AAPL" else 100_000_000_000
    asset_base = rev_base * 0.90
    
    annual_reports = []
    for y in years:
        mult = 1.0 + (y - 2022) * 0.05
        annual_reports.append({
            "fiscalDateEnding": f"{y}-09-30",
            "reportedCurrency": "USD",
            "totalAssets": str(int(asset_base * mult)),
            "totalCurrentAssets": str(int(asset_base * 0.40 * mult)),
            "totalLiabilities": str(int(asset_base * 0.60 * mult)),
            "totalCurrentLiabilities": str(int(asset_base * 0.30 * mult)),
            "cashAndCashEquivalentsAtCarryingValue": str(int(asset_base * 0.15 * mult)),
            "cashAndShortTermInvestments": str(int(asset_base * 0.25 * mult)),
            "longTermDebt": str(int(asset_base * 0.20 * mult)),
            "shortTermDebt": str(int(asset_base * 0.05 * mult)),
            "totalShareholderEquity": str(int(asset_base * 0.30 * mult)),
            "commonStockSharesOutstanding": "15000000000",
        })
        
    quarterly_reports = []
    for date_str, fq in quarters:
        mult = 1.0
        quarterly_reports.append({
            "fiscalDateEnding": date_str,
            "reportedCurrency": "USD",
            "totalAssets": str(int(asset_base * mult)),
            "totalCurrentAssets": str(int(asset_base * 0.40 * mult)),
            "totalLiabilities": str(int(asset_base * 0.60 * mult)),
            "totalCurrentLiabilities": str(int(asset_base * 0.30 * mult)),
            "cashAndCashEquivalentsAtCarryingValue": str(int(asset_base * 0.15 * mult)),
            "cashAndShortTermInvestments": str(int(asset_base * 0.25 * mult)),
            "longTermDebt": str(int(asset_base * 0.20 * mult)),
            "shortTermDebt": str(int(asset_base * 0.05 * mult)),
            "totalShareholderEquity": str(int(asset_base * 0.30 * mult)),
            "commonStockSharesOutstanding": "15000000000",
        })
        
    return {
        "symbol": symbol,
        "annualReports": annual_reports,
        "quarterlyReports": quarterly_reports,
    }


def _get_demo_cash_flow(symbol: str) -> dict[str, Any]:
    years = [2022, 2023, 2024]
    quarters = [("2024-09-30", "Q3"), ("2024-06-30", "Q2"), ("2024-03-31", "Q1")]
    
    rev_base = 380_000_000_000 if symbol == "AAPL" else 100_000_000_000
    
    annual_reports = []
    for y in years:
        mult = 1.0 + (y - 2022) * 0.05
        annual_reports.append({
            "fiscalDateEnding": f"{y}-09-30",
            "reportedCurrency": "USD",
            "operatingCashflow": str(int(rev_base * 0.28 * mult)),
            "capitalExpenditures": str(int(rev_base * 0.03 * mult)),
            "netIncome": str(int(rev_base * 0.25 * mult)),
        })
        
    quarterly_reports = []
    for date_str, fq in quarters:
        mult = 0.25
        quarterly_reports.append({
            "fiscalDateEnding": date_str,
            "reportedCurrency": "USD",
            "operatingCashflow": str(int(rev_base * 0.28 * mult)),
            "capitalExpenditures": str(int(rev_base * 0.03 * mult)),
            "netIncome": str(int(rev_base * 0.25 * mult)),
        })
        
    return {
        "symbol": symbol,
        "annualReports": annual_reports,
        "quarterlyReports": quarterly_reports,
    }


def _get_demo_overview(symbol: str) -> dict[str, Any]:
    rev_base = 380_000_000_000 if symbol == "AAPL" else 100_000_000_000
    return {
        "Symbol": symbol,
        "AssetType": "Common Stock",
        "Name": f"{symbol} Demo Corp",
        "Description": f"Educational sample company overview for {symbol}.",
        "CIK": "0000320193",
        "Exchange": "NASDAQ",
        "Currency": "USD",
        "Country": "USA",
        "Sector": "Technology",
        "Industry": "Consumer Electronics",
        "MarketCapitalization": str(rev_base * 8),
        "EBITDA": str(int(rev_base * 0.34)),
        "PERatio": "30.5",
        "PEGRatio": "1.45",
        "BookValue": "5.65",
        "SharesOutstanding": "15000000000",
        "DividendYield": "0.0052",
        "EPS": "6.16",
        "AnalystTargetPrice": "240.50",
    }


def _get_demo_earnings(symbol: str) -> dict[str, Any]:
    years = [2022, 2023, 2024]
    quarters = [("2024-09-30", "1.46", "1.39"), ("2024-06-30", "1.38", "1.34"), ("2024-03-31", "1.52", "1.50")]
    
    annual_earnings = []
    for y in years:
        annual_earnings.append({
            "fiscalDateEnding": f"{y}-09-30",
            "reportedEPS": "6.16",
        })
        
    quarterly_earnings = []
    for date_str, act, est in quarters:
        quarterly_earnings.append({
            "fiscalDateEnding": date_str,
            "reportedDate": date_str,
            "reportedEPS": act,
            "estimatedEPS": est,
            "surprise": str(round(float(act) - float(est), 2)),
            "surprisePercentage": str(round((float(act) - float(est)) / float(est) * 100, 2)),
        })
        
    return {
        "symbol": symbol,
        "annualEarnings": annual_earnings,
        "quarterlyEarnings": quarterly_earnings,
    }
