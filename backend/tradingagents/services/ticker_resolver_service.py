"""Ticker/company-name resolver for US equities and major ETFs.

Resolves free-text queries like "Apple", "Apple inc.", "AAPL stock"
to canonical ticker symbols with confidence scores.

Resolution order:
  1. Exact ticker match in TICKER_REGISTRY (confidence 1.0)
  2. Alias match via COMMON_TICKER_ALIASES (confidence 0.95)
  3. Direct company name match in _NAME_TO_TICKER (confidence 0.95)
  4. Corporate-suffix-stripped name match (confidence 0.90/0.85)
  5. Uppercase token extraction from query (confidence 0.85)
  6. Prefix / partial name match (confidence ≤0.8)
  7. Provider-based fallback verification (confidence 0.75)
  8. Unknown (confidence 0.0)
"""

from __future__ import annotations

import logging
import re
import string
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)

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
    # Extended tickers for generic resolution
    "UBER": {"name": "Uber Technologies, Inc.", "sector": "Technology"},
    "DAL": {"name": "Delta Air Lines, Inc.", "sector": "Industrials"},
    "PLTR": {"name": "Palantir Technologies Inc.", "sector": "Technology"},
    "SNAP": {"name": "Snap Inc.", "sector": "Communication Services"},
    "SQ": {"name": "Block, Inc.", "sector": "Financials"},
    "PYPL": {"name": "PayPal Holdings, Inc.", "sector": "Financials"},
    "SHOP": {"name": "Shopify Inc.", "sector": "Technology"},
    "ABNB": {"name": "Airbnb, Inc.", "sector": "Consumer Discretionary"},
    "COIN": {"name": "Coinbase Global, Inc.", "sector": "Financials"},
    "RIVN": {"name": "Rivian Automotive, Inc.", "sector": "Consumer Discretionary"},
    "LCID": {"name": "Lucid Group, Inc.", "sector": "Consumer Discretionary"},
    "SOFI": {"name": "SoFi Technologies, Inc.", "sector": "Financials"},
    "DKNG": {"name": "DraftKings Inc.", "sector": "Consumer Discretionary"},
    "ZM": {"name": "Zoom Video Communications, Inc.", "sector": "Technology"},
    "ROKU": {"name": "Roku, Inc.", "sector": "Communication Services"},
    "NET": {"name": "Cloudflare, Inc.", "sector": "Technology"},
    "CRWD": {"name": "CrowdStrike Holdings, Inc.", "sector": "Technology"},
    "SNOW": {"name": "Snowflake Inc.", "sector": "Technology"},
    "PANW": {"name": "Palo Alto Networks, Inc.", "sector": "Technology"},
    "NOW": {"name": "ServiceNow, Inc.", "sector": "Technology"},
    "MRVL": {"name": "Marvell Technology, Inc.", "sector": "Technology"},
    "MU": {"name": "Micron Technology, Inc.", "sector": "Technology"},
    "AMAT": {"name": "Applied Materials, Inc.", "sector": "Technology"},
    "LRCX": {"name": "Lam Research Corporation", "sector": "Technology"},
    "KLAC": {"name": "KLA Corporation", "sector": "Technology"},
    "BA": {"name": "The Boeing Company", "sector": "Industrials"},
    "RTX": {"name": "RTX Corporation", "sector": "Industrials"},
    "DE": {"name": "Deere & Company", "sector": "Industrials"},
    "UPS": {"name": "United Parcel Service, Inc.", "sector": "Industrials"},
    "FDX": {"name": "FedEx Corporation", "sector": "Industrials"},
    "F": {"name": "Ford Motor Company", "sector": "Consumer Discretionary"},
    "GM": {"name": "General Motors Company", "sector": "Consumer Discretionary"},
    "T": {"name": "AT&T Inc.", "sector": "Communication Services"},
    "VZ": {"name": "Verizon Communications Inc.", "sector": "Communication Services"},
    "TMUS": {"name": "T-Mobile US, Inc.", "sector": "Communication Services"},
    "CL": {"name": "Colgate-Palmolive Company", "sector": "Consumer Staples"},
    "EL": {"name": "The Estée Lauder Companies Inc.", "sector": "Consumer Staples"},
    "KHC": {"name": "The Kraft Heinz Company", "sector": "Consumer Staples"},
    "MDLZ": {"name": "Mondelez International, Inc.", "sector": "Consumer Staples"},
    "PM": {"name": "Philip Morris International Inc.", "sector": "Consumer Staples"},
    "MO": {"name": "Altria Group, Inc.", "sector": "Consumer Staples"},
    "AXP": {"name": "American Express Company", "sector": "Financials"},
    "C": {"name": "Citigroup Inc.", "sector": "Financials"},
    "BLK": {"name": "BlackRock, Inc.", "sector": "Financials"},
    "SCHW": {"name": "The Charles Schwab Corporation", "sector": "Financials"},
    "BX": {"name": "Blackstone Inc.", "sector": "Financials"},
}

# ---------------------------------------------------------------------------
# Common ticker aliases -- inline fallback for frequent natural-language inputs
# ---------------------------------------------------------------------------

COMMON_TICKER_ALIASES: dict[str, tuple[str, str]] = {
    # NVIDIA
    "nvidia": ("NVDA", "NVIDIA Corporation"),
    "nvda": ("NVDA", "NVIDIA Corporation"),
    # AMD
    "amd": ("AMD", "Advanced Micro Devices, Inc."),
    "advanced micro devices": ("AMD", "Advanced Micro Devices, Inc."),
    # Apple
    "apple": ("AAPL", "Apple Inc."),
    "aapl": ("AAPL", "Apple Inc."),
    # Microsoft
    "microsoft": ("MSFT", "Microsoft Corporation"),
    "msft": ("MSFT", "Microsoft Corporation"),
    # Google / Alphabet
    "google": ("GOOGL", "Alphabet Inc."),
    "alphabet": ("GOOGL", "Alphabet Inc."),
    "googl": ("GOOGL", "Alphabet Inc."),
    "goog": ("GOOGL", "Alphabet Inc."),
    # Meta / Facebook
    "meta": ("META", "Meta Platforms, Inc."),
    "facebook": ("META", "Meta Platforms, Inc."),
    # Coca-Cola
    "coca-cola": ("KO", "The Coca-Cola Company"),
    "coca cola": ("KO", "The Coca-Cola Company"),
    "coke": ("KO", "The Coca-Cola Company"),
    "ko": ("KO", "The Coca-Cola Company"),
    # PepsiCo
    "pepsi": ("PEP", "PepsiCo, Inc."),
    "pepsico": ("PEP", "PepsiCo, Inc."),
    "pep": ("PEP", "PepsiCo, Inc."),
    # Amazon
    "amazon": ("AMZN", "Amazon.com Inc."),
    "amzn": ("AMZN", "Amazon.com Inc."),
    # Tesla
    "tesla": ("TSLA", "Tesla Inc."),
    "tsla": ("TSLA", "Tesla Inc."),
    # Uber
    "uber": ("UBER", "Uber Technologies, Inc."),
    # Delta
    "delta": ("DAL", "Delta Air Lines, Inc."),
    "delta airlines": ("DAL", "Delta Air Lines, Inc."),
    "delta air lines": ("DAL", "Delta Air Lines, Inc."),
    "dal": ("DAL", "Delta Air Lines, Inc."),
    # Netflix
    "netflix": ("NFLX", "Netflix Inc."),
    "nflx": ("NFLX", "Netflix Inc."),
    # JPMorgan
    "jpmorgan": ("JPM", "JPMorgan Chase & Co."),
    "jp morgan": ("JPM", "JPMorgan Chase & Co."),
    "jpmorgan chase": ("JPM", "JPMorgan Chase & Co."),
    "jpm": ("JPM", "JPMorgan Chase & Co."),
    # Costco
    "costco": ("COST", "Costco Wholesale Corp."),
    "cost": ("COST", "Costco Wholesale Corp."),
    # Salesforce
    "salesforce": ("CRM", "Salesforce Inc."),
    "crm": ("CRM", "Salesforce Inc."),
    # Oracle
    "oracle": ("ORCL", "Oracle Corporation"),
    "orcl": ("ORCL", "Oracle Corporation"),
    # Boeing
    "boeing": ("BA", "The Boeing Company"),
    "ba": ("BA", "The Boeing Company"),
    # Palantir
    "palantir": ("PLTR", "Palantir Technologies Inc."),
    "pltr": ("PLTR", "Palantir Technologies Inc."),
    # PayPal
    "paypal": ("PYPL", "PayPal Holdings, Inc."),
    "pypl": ("PYPL", "PayPal Holdings, Inc."),
    # Disney
    "disney": ("DIS", "The Walt Disney Company"),
    "dis": ("DIS", "The Walt Disney Company"),
    # Goldman Sachs
    "goldman sachs": ("GS", "The Goldman Sachs Group Inc."),
    "goldman": ("GS", "The Goldman Sachs Group Inc."),
    "gs": ("GS", "The Goldman Sachs Group Inc."),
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
    # Extended names
    "uber": "UBER",
    "uber technologies": "UBER",
    "delta": "DAL",
    "delta airlines": "DAL",
    "delta air lines": "DAL",
    "palantir": "PLTR",
    "palantir technologies": "PLTR",
    "paypal": "PYPL",
    "shopify": "SHOP",
    "airbnb": "ABNB",
    "coinbase": "COIN",
    "rivian": "RIVN",
    "snowflake": "SNOW",
    "crowdstrike": "CRWD",
    "palo alto": "PANW",
    "palo alto networks": "PANW",
    "servicenow": "NOW",
    "boeing": "BA",
    "ford": "F",
    "ford motor": "F",
    "general motors": "GM",
    "micron": "MU",
    "micron technology": "MU",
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

# English stopwords -- these common short words must NOT be treated as tickers.
# CRITICAL: "META" is explicitly excluded from this list.
_ENGLISH_STOPWORDS = frozenset({
    "A", "I", "AM", "AN", "ARE", "AS", "AT", "BE", "BY", "DO", "GO",
    "HE", "IF", "IN", "IS", "IT", "ME", "MY", "NO", "OF", "ON", "OR",
    "SO", "TO", "UP", "US", "WE", "THE", "AND", "FOR", "NOT", "BUT",
    "ALL", "CAN", "HAS", "HER", "WAS", "ONE", "OUR", "OUT", "DAY",
    "HOW", "ITS", "MAY", "NEW", "NOW", "OLD", "SEE", "WAY", "WHO",
    "DID", "GET", "HIM", "HIS", "MAN", "SAY", "SHE", "TWO", "ANY",
    "FEW", "GOT", "LET", "PUT", "RUN", "SET", "TRY", "USE", "YET",
    "WHY", "WHAT", "WHEN", "SOME", "THAN", "THAT", "THEM", "THEN",
    "THEY", "THIS", "BEEN", "EACH", "FROM", "HAVE", "INTO", "JUST",
    "LIKE", "MAKE", "MANY", "MUCH", "MUST", "ONLY", "OVER", "SUCH",
    "TAKE", "TELL", "VERY", "WELL", "ALSO", "BACK", "EVEN", "GIVE",
    "GOOD", "MOST", "NEED", "SEEM", "WILL", "WITH", "WORK", "YEAR",
    "YOUR", "DOES", "BEEN", "BOTH", "DOWN", "FIND", "HERE", "KNOW",
    "LAST", "LONG", "LOOK", "MOVE", "NEXT", "PART", "SAME", "SHOW",
    "SIDE", "STILL", "THINK", "ABOUT", "AFTER", "AGAIN", "BEING",
    "COULD", "EVERY", "FIRST", "GOING", "GREAT", "MIGHT", "OTHER",
    "POINT", "RIGHT", "SHALL", "SINCE", "THEIR", "THERE", "THESE",
    "THING", "THREE", "UNDER", "WANT", "WHERE", "WHICH", "WHILE",
    "WORLD", "WOULD", "NEVER", "STILL", "SHOULD", "BEFORE",
    "WAR", "OIL", "SEC", "GDP", "CPI", "AI", "FED", "ETF", "IPO",
})

_TICKER_EXTRACT_RE = re.compile(r"\b([A-Z]{1,5})\b")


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


def _try_ticker_extract(raw_query: str) -> list[str]:
    """Extract 1-5 letter uppercase tokens from raw query, filtering stopwords.

    Returns candidate ticker strings that are not in _ENGLISH_STOPWORDS.
    """
    matches = _TICKER_EXTRACT_RE.findall(raw_query)
    return [m for m in matches if m not in _ENGLISH_STOPWORDS]


def _provider_verify(candidate: str) -> "TickerResolution | None":
    """Best-effort provider-based ticker verification.

    Tries to fetch a quote for the candidate ticker. If the provider
    returns valid data (with a price), returns a TickerResolution.
    Returns None on any failure.
    """
    try:
        from tradingagents.providers.router import get_router
        router = get_router()
        quote = router.get_quote(candidate)
        if quote and isinstance(quote, dict) and quote.get("price") is not None:
            name = quote.get("name") or quote.get("company_name") or ""
            return TickerResolution(
                query_text=candidate,
                resolved_ticker=candidate,
                company_name=name if name else None,
                confidence=0.75,
                method="provider_verified",
            )
    except Exception:
        logger.debug("provider_verify_failed candidate=%s", candidate)
    return None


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
    2. Alias match via COMMON_TICKER_ALIASES
    3. Direct company name match (e.g. "Apple", "apple inc.")
    4. Corporate-suffix-stripped name match (e.g. "Apple Inc." -> "apple")
    5. Uppercase token extraction from query (e.g. "Why is COST up?" -> COST)
    6. Prefix / partial name match
    7. Provider-based fallback verification
    8. Unknown -- returns confidence 0.0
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

    # 2. Alias match via COMMON_TICKER_ALIASES
    if normalized in COMMON_TICKER_ALIASES:
        ticker, name = COMMON_TICKER_ALIASES[normalized]
        return TickerResolution(
            query_text=query_text,
            resolved_ticker=ticker,
            company_name=name,
            confidence=0.95,
            method="alias",
        )

    # 3. Direct company name lookup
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

    # 4. Try stripping corporate suffixes (e.g. "Apple Inc." -> "apple")
    stripped = _strip_corp_suffix(normalized)
    if stripped and stripped != normalized:
        # Check alias first
        if stripped in COMMON_TICKER_ALIASES:
            ticker, name = COMMON_TICKER_ALIASES[stripped]
            return TickerResolution(
                query_text=query_text,
                resolved_ticker=ticker,
                company_name=name,
                confidence=0.90,
                method="alias",
            )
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

    # 5. Uppercase token extraction from the raw query
    #    Handles queries like "Why is COST up today?" or "JPM earnings"
    extracted = _try_ticker_extract(query_text)
    for candidate in extracted:
        if candidate in TICKER_REGISTRY:
            info = TICKER_REGISTRY[candidate]
            return TickerResolution(
                query_text=query_text,
                resolved_ticker=candidate,
                company_name=info["name"],
                confidence=0.85,
                method="token_extract",
            )

    # 6. Prefix / partial match -- require at least 3 characters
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

    # 7. Provider-based fallback verification for extracted candidates
    for candidate in extracted:
        result = _provider_verify(candidate)
        if result:
            result.query_text = query_text
            return result

    return TickerResolution(
        query_text=query_text,
        resolved_ticker=None,
        company_name=None,
        confidence=0.0,
        method="unknown",
    )
