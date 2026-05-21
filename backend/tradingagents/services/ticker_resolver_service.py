"""Ticker/company-name resolver for US equities and major ETFs.

Resolves free-text queries like "Apple", "Apple inc.", "AAPL stock"
to canonical ticker symbols with confidence scores.
"""

from __future__ import annotations

import re
import string
from dataclasses import dataclass, field
from typing import Any

TICKER_REGISTRY: dict[str, dict[str, str]] = {
    "AAPL": {"name": "Apple Inc.", "sector": "Technology"},
    "MSFT": {"name": "Microsoft Corporation", "sector": "Technology"},
    "NVDA": {"name": "NVIDIA Corporation", "sector": "Technology"},
    "AMD": {"name": "Advanced Micro Devices Inc.", "sector": "Technology"},
    "INTC": {"name": "Intel Corporation", "sector": "Technology"},
    "META": {"name": "Meta Platforms Inc.", "sector": "Communication Services"},
    "AMZN": {"name": "Amazon.com Inc.", "sector": "Consumer Discretionary"},
    "GOOGL": {"name": "Alphabet Inc.", "sector": "Communication Services"},
    "GOOG": {"name": "Alphabet Inc.", "sector": "Communication Services"},
    "TSLA": {"name": "Tesla Inc.", "sector": "Consumer Discretionary"},
    "NFLX": {"name": "Netflix Inc.", "sector": "Communication Services"},
    "AVGO": {"name": "Broadcom Inc.", "sector": "Technology"},
    "ORCL": {"name": "Oracle Corporation", "sector": "Technology"},
    "CRM": {"name": "Salesforce Inc.", "sector": "Technology"},
    "CSCO": {"name": "Cisco Systems Inc.", "sector": "Technology"},
    "IBM": {"name": "International Business Machines Corporation", "sector": "Technology"},
    "ADBE": {"name": "Adobe Inc.", "sector": "Technology"},
    "QCOM": {"name": "QUALCOMM Incorporated", "sector": "Technology"},
    "TXN": {"name": "Texas Instruments Incorporated", "sector": "Technology"},
    "JPM": {"name": "JPMorgan Chase & Co.", "sector": "Financials"},
    "BAC": {"name": "Bank of America Corp.", "sector": "Financials"},
    "WFC": {"name": "Wells Fargo & Company", "sector": "Financials"},
    "GS": {"name": "The Goldman Sachs Group Inc.", "sector": "Financials"},
    "MS": {"name": "Morgan Stanley", "sector": "Financials"},
    "V": {"name": "Visa Inc.", "sector": "Financials"},
    "MA": {"name": "Mastercard Inc.", "sector": "Financials"},
    "XOM": {"name": "Exxon Mobil Corp.", "sector": "Energy"},
    "CVX": {"name": "Chevron Corp.", "sector": "Energy"},
    "UNH": {"name": "UnitedHealth Group Inc.", "sector": "Healthcare"},
    "LLY": {"name": "Eli Lilly and Co.", "sector": "Healthcare"},
    "JNJ": {"name": "Johnson & Johnson", "sector": "Healthcare"},
    "PFE": {"name": "Pfizer Inc.", "sector": "Healthcare"},
    "AMGN": {"name": "Amgen Inc.", "sector": "Healthcare"},
    "WMT": {"name": "Walmart Inc.", "sector": "Consumer Staples"},
    "COST": {"name": "Costco Wholesale Corp.", "sector": "Consumer Staples"},
    "PG": {"name": "Procter & Gamble Co.", "sector": "Consumer Staples"},
    "KO": {"name": "The Coca-Cola Company", "sector": "Consumer Staples"},
    "PEP": {"name": "PepsiCo Inc.", "sector": "Consumer Staples"},
    "MCD": {"name": "McDonald's Corporation", "sector": "Consumer Discretionary"},
    "SBUX": {"name": "Starbucks Corporation", "sector": "Consumer Discretionary"},
    "NKE": {"name": "NIKE Inc.", "sector": "Consumer Discretionary"},
    "DIS": {"name": "The Walt Disney Company", "sector": "Communication Services"},
    "CMCSA": {"name": "Comcast Corporation", "sector": "Communication Services"},
    "CAT": {"name": "Caterpillar Inc.", "sector": "Industrials"},
    "GE": {"name": "GE Aerospace", "sector": "Industrials"},
    "HON": {"name": "Honeywell International Inc.", "sector": "Industrials"},
    "LMT": {"name": "Lockheed Martin Corporation", "sector": "Industrials"},
    "HD": {"name": "The Home Depot Inc.", "sector": "Consumer Discretionary"},
    "BKNG": {"name": "Booking Holdings Inc.", "sector": "Consumer Discretionary"},
    "ISRG": {"name": "Intuitive Surgical Inc.", "sector": "Healthcare"},
    "TMO": {"name": "Thermo Fisher Scientific Inc.", "sector": "Healthcare"},
    "MRK": {"name": "Merck & Co. Inc.", "sector": "Healthcare"},
    "ABT": {"name": "Abbott Laboratories", "sector": "Healthcare"},
    "SPY": {"name": "SPDR S&P 500 ETF Trust", "sector": "ETF"},
    "QQQ": {"name": "Invesco QQQ Trust", "sector": "ETF"},
    "IWM": {"name": "iShares Russell 2000 ETF", "sector": "ETF"},
    "IVV": {"name": "iShares Core S&P 500 ETF", "sector": "ETF"},
    "VOO": {"name": "Vanguard S&P 500 ETF", "sector": "ETF"},
    "VTI": {"name": "Vanguard Total Stock Market ETF", "sector": "ETF"},
    "AGG": {"name": "iShares Core U.S. Aggregate Bond ETF", "sector": "ETF"},
    "BND": {"name": "Vanguard Total Bond Market ETF", "sector": "ETF"},
    "VXUS": {"name": "Vanguard Total International Stock ETF", "sector": "ETF"},
}

_NAME_TO_TICKER: dict[str, str] = {
    # Apple
    "apple": "AAPL",
    "apple inc": "AAPL",
    "apple inc.": "AAPL",
    "apple computer": "AAPL",
    # Microsoft
    "microsoft": "MSFT",
    "microsoft corporation": "MSFT",
    "microsoft corp": "MSFT",
    "microsoft corp.": "MSFT",
    # NVIDIA
    "nvidia": "NVDA",
    "nvidia corporation": "NVDA",
    "nvidia corp": "NVDA",
    # AMD
    "advanced micro devices": "AMD",
    "advanced micro devices inc": "AMD",
    "advanced micro devices inc.": "AMD",
    # Intel
    "intel": "INTC",
    "intel corporation": "INTC",
    "intel corp": "INTC",
    # Meta
    "meta": "META",
    "meta platforms": "META",
    "meta platforms inc": "META",
    "facebook": "META",
    # Amazon
    "amazon": "AMZN",
    "amazon.com": "AMZN",
    "amazon.com inc": "AMZN",
    "amazon.com inc.": "AMZN",
    # Alphabet / Google
    "google": "GOOGL",
    "alphabet": "GOOGL",
    "alphabet inc": "GOOGL",
    "alphabet inc.": "GOOGL",
    # Tesla
    "tesla": "TSLA",
    "tesla inc": "TSLA",
    "tesla inc.": "TSLA",
    # Netflix
    "netflix": "NFLX",
    "netflix inc": "NFLX",
    # Broadcom
    "broadcom": "AVGO",
    "broadcom inc": "AVGO",
    # Oracle
    "oracle": "ORCL",
    "oracle corporation": "ORCL",
    # Salesforce
    "salesforce": "CRM",
    "salesforce inc": "CRM",
    # Cisco
    "cisco": "CSCO",
    "cisco systems": "CSCO",
    # IBM
    "ibm": "IBM",
    "international business machines": "IBM",
    # Adobe
    "adobe": "ADBE",
    "adobe inc": "ADBE",
    # Qualcomm
    "qualcomm": "QCOM",
    # Texas Instruments
    "texas instruments": "TXN",
    # JPMorgan
    "jpmorgan": "JPM",
    "jpmorgan chase": "JPM",
    "jp morgan": "JPM",
    "jp morgan chase": "JPM",
    # Bank of America
    "bank of america": "BAC",
    "bofa": "BAC",
    # Goldman Sachs
    "goldman sachs": "GS",
    "goldman": "GS",
    # Morgan Stanley
    "morgan stanley": "MS",
    # Visa
    "visa": "V",
    "visa inc": "V",
    # Mastercard
    "mastercard": "MA",
    "mastercard inc": "MA",
    # Exxon
    "exxon": "XOM",
    "exxon mobil": "XOM",
    "exxonmobil": "XOM",
    "exxon mobil corp": "XOM",
    # Chevron
    "chevron": "CVX",
    "chevron corp": "CVX",
    "chevron corporation": "CVX",
    # UnitedHealth
    "unitedhealth": "UNH",
    "united health": "UNH",
    "unitedhealth group": "UNH",
    # Eli Lilly
    "eli lilly": "LLY",
    "lilly": "LLY",
    # Johnson & Johnson
    "johnson johnson": "JNJ",
    "johnson & johnson": "JNJ",
    "j&j": "JNJ",
    # Pfizer
    "pfizer": "PFE",
    "pfizer inc": "PFE",
    # Amgen
    "amgen": "AMGN",
    "amgen inc": "AMGN",
    # Walmart
    "walmart": "WMT",
    "wal-mart": "WMT",
    "walmart inc": "WMT",
    # Costco
    "costco": "COST",
    "costco wholesale": "COST",
    # Procter & Gamble
    "procter gamble": "PG",
    "procter & gamble": "PG",
    "p&g": "PG",
    # Coca-Cola
    "coca-cola": "KO",
    "coca cola": "KO",
    "coke": "KO",
    # PepsiCo
    "pepsico": "PEP",
    "pepsi": "PEP",
    # McDonald's
    "mcdonalds": "MCD",
    "mcdonald's": "MCD",
    # Starbucks
    "starbucks": "SBUX",
    "starbucks corporation": "SBUX",
    # Nike
    "nike": "NKE",
    "nike inc": "NKE",
    # Disney
    "disney": "DIS",
    "walt disney": "DIS",
    "the walt disney company": "DIS",
    # Comcast
    "comcast": "CMCSA",
    "comcast corporation": "CMCSA",
    # Caterpillar
    "caterpillar": "CAT",
    "caterpillar inc": "CAT",
    # Home Depot
    "home depot": "HD",
    "the home depot": "HD",
    # Booking Holdings
    "booking": "BKNG",
    "booking holdings": "BKNG",
    "booking.com": "BKNG",
    # ETFs
    "spy": "SPY",
    "s&p 500 etf": "SPY",
    "qqq": "QQQ",
    "nasdaq etf": "QQQ",
    "voo": "VOO",
    "vanguard s&p 500": "VOO",
    "vti": "VTI",
    "vanguard total market": "VTI",
    "iwm": "IWM",
    "russell 2000 etf": "IWM",
}

_QUERY_SUFFIXES = (
    " stock",
    " ticker",
    " shares",
    " share",
    " price",
    " etf",
    " equity",
    " nasdaq",
    " nyse",
)

_CORPORATE_SUFFIX_PATTERN = re.compile(
    r"\s+(inc\.?|corp\.?|corporation|co\.?|ltd\.?|llc\.?|plc\.?|&\s*co\.?)$",
    flags=re.IGNORECASE,
)


def _normalize(text: str) -> str:
    """Lowercase, strip query suffixes and trailing punctuation."""
    normalized = text.lower().strip()
    for suffix in _QUERY_SUFFIXES:
        if normalized.endswith(suffix):
            normalized = normalized[: -len(suffix)].strip()
            break
    # Strip trailing punctuation except . (needed for "Apple inc.")
    safe_punct = string.punctuation.replace(".", "")
    normalized = normalized.rstrip(safe_punct).strip()
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized


def _strip_corp_suffix(text: str) -> str:
    return _CORPORATE_SUFFIX_PATTERN.sub("", text).strip()


@dataclass
class TickerResolution:
    query_text: str
    resolved_ticker: str | None
    company_name: str | None
    confidence: float
    method: str
    alternatives: list[dict[str, Any]] = field(default_factory=list)


def resolve_ticker(query_text: str) -> TickerResolution:
    """Resolve a free-text query to a canonical US stock ticker.

    Resolution order:
    1. Exact ticker match (e.g. "AAPL", "NVDA")
    2. Direct company name match (e.g. "Apple", "apple inc.")
    3. Corporate-suffix-stripped name match (e.g. "Apple Inc." -> "apple")
    4. Prefix / partial name match
    5. Unknown -- returns confidence 0.0
    """
    if not query_text or not query_text.strip():
        return TickerResolution(
            query_text=query_text,
            resolved_ticker=None,
            company_name=None,
            confidence=0.0,
            method="unknown",
        )

    normalized = _normalize(query_text)

    # 1. Exact ticker match
    upper = normalized.upper()
    if upper in TICKER_REGISTRY:
        info = TICKER_REGISTRY[upper]
        return TickerResolution(
            query_text=query_text,
            resolved_ticker=upper,
            company_name=info["name"],
            confidence=1.0,
            method="exact_ticker",
        )

    # 2. Direct company name lookup
    if normalized in _NAME_TO_TICKER:
        ticker = _NAME_TO_TICKER[normalized]
        info = TICKER_REGISTRY.get(ticker, {})
        return TickerResolution(
            query_text=query_text,
            resolved_ticker=ticker,
            company_name=info.get("name"),
            confidence=0.95,
            method="company_name",
        )

    # 3. Try stripping corporate suffixes (e.g. "Apple Inc." -> "apple")
    stripped = _strip_corp_suffix(normalized)
    if stripped and stripped != normalized:
        if stripped in _NAME_TO_TICKER:
            ticker = _NAME_TO_TICKER[stripped]
            info = TICKER_REGISTRY.get(ticker, {})
            return TickerResolution(
                query_text=query_text,
                resolved_ticker=ticker,
                company_name=info.get("name"),
                confidence=0.90,
                method="company_name",
            )
        # Also try stripping twice (e.g. "Apple Inc. Corp." edge case)
        stripped2 = _strip_corp_suffix(stripped)
        if stripped2 and stripped2 != stripped and stripped2 in _NAME_TO_TICKER:
            ticker = _NAME_TO_TICKER[stripped2]
            info = TICKER_REGISTRY.get(ticker, {})
            return TickerResolution(
                query_text=query_text,
                resolved_ticker=ticker,
                company_name=info.get("name"),
                confidence=0.85,
                method="company_name",
            )

    # 4. Prefix / partial match -- require at least 3 characters
    if len(normalized) >= 3:
        candidates: list[dict[str, Any]] = []
        for name, ticker in _NAME_TO_TICKER.items():
            if normalized == name[:len(normalized)] or name == normalized[:len(name)]:
                info = TICKER_REGISTRY.get(ticker, {})
                overlap = min(len(normalized), len(name))
                total = max(len(normalized), len(name))
                score = (overlap / total) * 0.8
                candidates.append({
                    "ticker": ticker,
                    "company_name": info.get("name"),
                    "match": name,
                    "confidence": score,
                })
        if candidates:
            candidates.sort(key=lambda x: -x["confidence"])
            best = candidates[0]
            return TickerResolution(
                query_text=query_text,
                resolved_ticker=best["ticker"],
                company_name=best["company_name"],
                confidence=best["confidence"],
                method="prefix",
                alternatives=candidates[1:3],
            )

    return TickerResolution(
        query_text=query_text,
        resolved_ticker=None,
        company_name=None,
        confidence=0.0,
        method="unknown",
    )
