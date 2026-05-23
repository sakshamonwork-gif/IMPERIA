"""Relevance scoring helpers for ticker-specific research evidence."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any

_TRUSTED_SOURCES = {
    "reuters",
    "bloomberg",
    "cnbc",
    "marketwatch",
    "wsj",
    "wall street journal",
    "the wall street journal",
    "associated press",
    "ap news",
    "yahoo finance",
    "financial modeling prep",
    "fmp",
    "marketaux",
    "sec edgar",
}

_COMPANY_SUFFIXES = {
    "inc",
    "incorporated",
    "corp",
    "corporation",
    "co",
    "company",
    "plc",
    "ltd",
    "limited",
    "class",
    "the",
}

_QUESTION_STOPWORDS = {
    "what",
    "why",
    "when",
    "where",
    "which",
    "will",
    "would",
    "could",
    "should",
    "stock",
    "share",
    "shares",
    "today",
    "moving",
    "impact",
    "company",
}

_SYMBOL_SKIP = {
    "AI",
    "CEO",
    "CFO",
    "COO",
    "IPO",
    "ETF",
    "EPS",
    "GDP",
    "CPI",
    "SEC",
    "USA",
    "US",
}

# ---------------------------------------------------------------------------
# Source classification constants (Task 3)
# ---------------------------------------------------------------------------

# URL patterns that NEVER qualify as news catalysts
_BANNED_URL_PATTERNS = [
    re.compile(r"finance\.yahoo\.com/quote/", re.IGNORECASE),
    re.compile(r"robinhood\.com", re.IGNORECASE),
    re.compile(r"cnbc\.com/quotes/", re.IGNORECASE),
    re.compile(r"nasdaq\.com/market-activity/", re.IGNORECASE),
    re.compile(r"stocktwits\.com", re.IGNORECASE),
    re.compile(r"youtube\.com", re.IGNORECASE),
    re.compile(r"perplexity\.ai/finance", re.IGNORECASE),
    re.compile(r"/(?:quotes?|symbol|ticker|equities)\b", re.IGNORECASE),
    re.compile(r"/investing/stock/", re.IGNORECASE),
]

# Title patterns for generic reference material (not news catalysts)
_GENERIC_TITLE_PATTERNS = [
    re.compile(r"Stock Price,?\s*Quote,?\s*(?:and\s+)?News", re.IGNORECASE),
    re.compile(r"Latest Stock News\s+(?:&|and)\s+Headlines", re.IGNORECASE),
    re.compile(r"Class\s+[A-C]\s+Common Stock", re.IGNORECASE),
    re.compile(r"Should You Buy", re.IGNORECASE),
    re.compile(r"^[A-Z]{1,5}\s*[-–]\s*Stock Price", re.IGNORECASE),
]

# Domain-to-category mapping for source classification
_SOURCE_CATEGORY_MAP: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"sec\.gov", re.IGNORECASE), "filing"),
    (re.compile(r"edgar", re.IGNORECASE), "filing"),
    (re.compile(r"youtube\.com", re.IGNORECASE), "video"),
    (re.compile(r"stocktwits\.com", re.IGNORECASE), "social"),
    (re.compile(r"reddit\.com", re.IGNORECASE), "social"),
    (re.compile(r"twitter\.com", re.IGNORECASE), "social"),
    (re.compile(r"x\.com/", re.IGNORECASE), "social"),
    (re.compile(r"finance\.yahoo\.com/quote/", re.IGNORECASE), "quote_page"),
    (re.compile(r"cnbc\.com/quotes/", re.IGNORECASE), "quote_page"),
    (re.compile(r"nasdaq\.com/market-activity/", re.IGNORECASE), "market_data"),
    (re.compile(r"robinhood\.com", re.IGNORECASE), "market_data"),
]


def is_relevant_news(item: dict[str, Any], ticker: str, company_name: str = "", question: str = "") -> bool:
    """Return True when a news item has a strong ticker/company relevance signal."""
    score, _reasons = score_news_relevance(item, ticker, company_name, question)
    return score >= 2


def score_news_relevance(
    item: dict[str, Any],
    ticker: str,
    company_name: str = "",
    question: str = "",
) -> tuple[int, list[str]]:
    """Score a provider news item and return (score, reasons).

    A non-zero positive score requires at least one strong ticker/company/entity
    match. Broad market, ETF, or unrelated-symbol articles are downranked.
    """
    symbol = ticker.upper().strip()
    title = _text(item.get("title") or item.get("headline"))
    summary = _text(item.get("summary") or item.get("snippet") or item.get("description") or item.get("content"))
    url = _text(item.get("url"))
    source = _text(item.get("source") or item.get("provider") or item.get("publisher"))
    hay_title = title.lower()
    hay_summary = summary.lower()
    hay_url = url.lower()
    company_tokens = _company_tokens(company_name)
    ticker_re = re.compile(rf"(?<![A-Za-z0-9]){re.escape(symbol)}(?![A-Za-z0-9])", re.IGNORECASE)

    score = 0
    reasons: list[str] = []
    strong = False

    if ticker_re.search(title):
        score += 5
        strong = True
        reasons.append("ticker_in_title")
    if any(_token_in_text(token, hay_title) for token in company_tokens):
        score += 5
        strong = True
        reasons.append("company_in_title")
    if ticker_re.search(summary):
        score += 3
        strong = True
        reasons.append("ticker_in_summary")
    if any(_token_in_text(token, hay_summary) for token in company_tokens):
        score += 2
        strong = True
        reasons.append("company_in_summary")
    if symbol.lower() in hay_url:
        score += 2
        strong = True
        reasons.append("ticker_in_url")

    metadata_match = _metadata_mentions(item, symbol, company_tokens)
    if metadata_match:
        score += 3
        strong = True
        reasons.append(metadata_match)

    if _question_overlap(question, title, summary):
        score += 2
        reasons.append("question_keyword_overlap")
    if _published_within(item, days=7):
        score += 2
        reasons.append("recent")
    if any(src in source.lower() for src in _TRUSTED_SOURCES):
        score += 1
        reasons.append("trusted_source")

    # --- Task 3: Penalize non-catalyst sources ---
    if _is_banned_url(url):
        score -= 25
        reasons.append("banned_url_pattern")
    if _is_generic_title(title):
        score -= 25
        reasons.append("generic_reference_title")
    if _is_social_feed(url):
        score -= 8
        reasons.append("social_feed")

    if _is_etf_or_fund_article(title, summary) and not _question_allows_etf(question):
        score -= 8
        reasons.append("etf_or_fund_article")

    unrelated = _unrelated_symbols(title, summary, symbol)
    if unrelated:
        score -= min(6, len(unrelated) * 2)
        reasons.append(f"unrelated_symbols:{','.join(unrelated[:3])}")

    if not strong:
        return 0, ["no_strong_ticker_or_company_signal"]
    return max(0, score), reasons


def classify_source_item(
    item: dict[str, Any],
    ticker: str,
    company_name: str = "",
    question: str = "",
) -> dict[str, Any]:
    """Classify a source item with category, catalyst status, and relevance score.

    Returns a dict with:
        source_category: str  -- article, quote_page, company_page, social, video,
                                 generic_search_result, filing, market_data, reference
        is_news_catalyst: bool -- True only for genuine editorial articles
        relevance_score: int
        relevance_reasons: list[str]
        is_reference_only: bool
    """
    url = _text(item.get("url"))
    title = _text(item.get("title") or item.get("headline"))

    # Determine source category from URL
    source_category = "article"  # default
    for pattern, category in _SOURCE_CATEGORY_MAP:
        if pattern.search(url):
            source_category = category
            break

    # Special rule for Tavily quote pages: classify as reference instead of quote_page
    if source_category == "quote_page" and (item.get("provider") == "tavily" or item.get("source") == "tavily"):
        source_category = "reference"

    # Check for generic title → reference
    is_generic = _is_generic_title(title)
    if is_generic and source_category == "article":
        source_category = "reference"

    # Determine catalyst status
    is_news_catalyst = source_category == "article" and not is_generic
    if _is_banned_url(url):
        is_news_catalyst = False

    # Compute relevance score using the weighted matrix
    score, reasons = _score_with_weights(item, ticker, company_name, question)

    # Determine if it is a quote page URL (even if mapped to reference)
    is_quote_page = source_category == "quote_page" or any(
        pattern.search(url) for pattern, category in _SOURCE_CATEGORY_MAP if category == "quote_page"
    )

    # Apply category-based penalties
    if is_quote_page:
        score -= 25
        reasons.append("quote_page_penalty")
    elif source_category in {"social"}:
        score -= 8
        reasons.append("social_feed_penalty")
    elif source_category == "filing":
        score += 3
        reasons.append("sec_ir_portal_bonus")

    return {
        "source_category": source_category,
        "is_news_catalyst": is_news_catalyst,
        "relevance_score": max(0, score),
        "relevance_reasons": reasons,
        "is_reference_only": source_category in {"reference", "quote_page", "market_data", "video"},
    }


def _score_with_weights(
    item: dict[str, Any],
    ticker: str,
    company_name: str = "",
    question: str = "",
) -> tuple[int, list[str]]:
    """Score using the Task 3 weight matrix."""
    symbol = ticker.upper().strip()
    title = _text(item.get("title") or item.get("headline"))
    summary = _text(item.get("summary") or item.get("snippet") or item.get("description") or item.get("content"))
    url = _text(item.get("url"))
    source = _text(item.get("source") or item.get("provider") or item.get("publisher"))
    hay_title = title.lower()
    hay_summary = summary.lower()
    company_tokens = _company_tokens(company_name)
    ticker_re = re.compile(rf"(?<![A-Za-z0-9]){re.escape(symbol)}(?![A-Za-z0-9])", re.IGNORECASE)

    score = 0
    reasons: list[str] = []

    # Positive signals
    if ticker_re.search(title):
        score += 5
        reasons.append("ticker_in_title")
    if any(_token_in_text(token, hay_title) for token in company_tokens):
        score += 5
        reasons.append("company_in_title")
    if ticker_re.search(summary) or any(_token_in_text(token, hay_summary) for token in company_tokens):
        score += 3
        reasons.append("ticker_company_in_snippet")
    if _question_overlap(question, title, summary):
        score += 2
        reasons.append("question_overlap")
    if _published_within(item, days=7):
        score += 2
        reasons.append("fresh_under_7d")
    if any(src in source.lower() for src in _TRUSTED_SOURCES):
        score += 2
        reasons.append("trusted_domain")

    return score, reasons


def rank_relevant_news(
    items: list[dict[str, Any]],
    ticker: str,
    company_name: str = "",
    question: str = "",
    *,
    limit: int,
) -> list[dict[str, Any]]:
    """Filter, annotate, sort, and trim news items by relevance."""
    scored: list[tuple[int, dict[str, Any]]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        score, reasons = score_news_relevance(item, ticker, company_name, question)
        if score <= 0:
            continue
        enriched = dict(item)
        enriched["relevance_score"] = score
        enriched["relevance_reason"] = reasons
        scored.append((score, enriched))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _score, item in scored[:limit]]


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _company_tokens(company_name: str) -> list[str]:
    tokens = re.findall(r"[A-Za-z0-9]+", company_name.lower())
    return [token for token in tokens if len(token) > 2 and token not in _COMPANY_SUFFIXES]


def _metadata_mentions(item: dict[str, Any], ticker: str, company_tokens: list[str]) -> str:
    for key in ("tickers_mentioned", "symbols", "entities", "entities_mentioned"):
        value = item.get(key)
        values = value if isinstance(value, list) else [value] if value else []
        for raw in values:
            if isinstance(raw, dict):
                fields = [raw.get("symbol"), raw.get("ticker"), raw.get("name"), raw.get("entity")]
            else:
                fields = [raw]
            text = " ".join(str(field or "") for field in fields).lower()
            if ticker.lower() == text.upper().lower() or f" {ticker.lower()} " in f" {text} ":
                return f"{key}_ticker"
            if any(_token_in_text(token, text) for token in company_tokens):
                return f"{key}_company"
    return ""


def _question_overlap(question: str, title: str, summary: str) -> bool:
    terms = {
        token
        for token in re.findall(r"[A-Za-z0-9]+", question.lower())
        if len(token) > 3 and token not in _QUESTION_STOPWORDS
    }
    if not terms:
        return False
    hay = f"{title} {summary}".lower()
    return any(_token_in_text(term, hay) for term in terms)


def _published_within(item: dict[str, Any], *, days: int) -> bool:
    raw = item.get("published_at") or item.get("publishedAt") or item.get("date")
    if raw is None:
        return False
    dt: datetime | None = None
    if isinstance(raw, datetime):
        dt = raw
    else:
        text = str(raw)
        if text.isdigit():
            try:
                dt = datetime.fromtimestamp(int(text), tz=timezone.utc)
            except (OverflowError, ValueError):
                dt = None
        if dt is None:
            try:
                dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
            except ValueError:
                try:
                    dt = parsedate_to_datetime(text)
                except (TypeError, ValueError):
                    dt = None
    if dt is None:
        return False
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt >= datetime.now(timezone.utc) - timedelta(days=days)


def _is_etf_or_fund_article(title: str, summary: str) -> bool:
    text = f"{title} {summary}".lower()
    return any(term in text for term in (" etf", "etf ", "fund flow", "index fund", "mutual fund", "sector fund"))


def _question_allows_etf(question: str) -> bool:
    lower = question.lower()
    return any(term in lower for term in ("etf", "fund", "sector", "peer", "industry"))


def _unrelated_symbols(title: str, summary: str, ticker: str) -> list[str]:
    text = f"{title} {summary}"
    symbols = {
        match
        for match in re.findall(r"\b[A-Z]{2,5}\b", text)
        if match != ticker and match not in _SYMBOL_SKIP
    }
    return sorted(symbols)


def _is_banned_url(url: str) -> bool:
    """Return True if the URL matches any banned pattern."""
    return any(p.search(url) for p in _BANNED_URL_PATTERNS)


def _is_generic_title(title: str) -> bool:
    """Return True if the title matches a generic reference pattern."""
    return any(p.search(title) for p in _GENERIC_TITLE_PATTERNS)


def _is_social_feed(url: str) -> bool:
    """Return True if the URL is a social media feed."""
    lower = url.lower()
    return any(domain in lower for domain in ("stocktwits.com", "reddit.com", "twitter.com", "x.com/"))


def _token_in_text(token: str, text: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(token)}(?![A-Za-z0-9])", text, re.IGNORECASE) is not None


def _text(value: Any) -> str:
    return value if isinstance(value, str) else "" if value is None else str(value)
