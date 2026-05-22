"""SEC EDGAR filings provider.

Uses the SEC company ticker map and submissions JSON endpoints. No API key is
required, but SEC requests must include a User-Agent.
"""

from __future__ import annotations

import os
from typing import Any

_SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
_SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik}.json"
_SEC_ARCHIVES = "https://www.sec.gov/Archives/edgar/data"
_RECENT_FORMS = {"10-K", "10-Q", "8-K", "S-1", "DEF 14A"}
_TICKER_CIK_CACHE: dict[str, str] = {}
_SUBMISSIONS_CACHE: dict[str, dict[str, Any]] = {}


def get_recent_filings(ticker: str, *, limit: int = 5) -> list[dict[str, Any]]:
    """Return recent SEC filings for a ticker, or [] when unavailable."""
    from tradingagents.providers.demo.provider import is_demo_mode, DEMO_SOURCE, DEMO_WARNING

    symbol = ticker.upper().strip()

    if is_demo_mode():
        return [
            {
                "ticker": symbol,
                "form_type": "10-K",
                "filed_at": "2025-02-15",
                "accession_number": "0000000000-25-000001",
                "description": "Annual report on Form 10-K (demo fixture)",
                "filing_url": f"https://example.com/imperia-demo/filings/{symbol}/10k",
                "url": f"https://example.com/imperia-demo/filings/{symbol}/10k",
                "source": DEMO_SOURCE,
                "warnings": [DEMO_WARNING],
            },
            {
                "ticker": symbol,
                "form_type": "10-Q",
                "filed_at": "2025-05-01",
                "accession_number": "0000000000-25-000002",
                "description": "Quarterly report on Form 10-Q (demo fixture)",
                "filing_url": f"https://example.com/imperia-demo/filings/{symbol}/10q",
                "url": f"https://example.com/imperia-demo/filings/{symbol}/10q",
                "source": DEMO_SOURCE,
                "warnings": [DEMO_WARNING],
            },
        ]

    cik = resolve_cik(symbol)
    if not cik:
        return []
    submissions = _get_submissions(cik)
    if not submissions:
        return []
    return _recent_filings_from_submissions(symbol, cik, submissions, limit=limit)


def resolve_cik(ticker: str) -> str | None:
    """Resolve ticker to a zero-padded 10-digit CIK using SEC's ticker map."""
    symbol = ticker.upper().strip()
    if symbol in _TICKER_CIK_CACHE:
        return _TICKER_CIK_CACHE[symbol]

    data = _sec_get_json(_SEC_TICKERS_URL, source="sec_company_tickers")
    if not isinstance(data, dict):
        return None
    for row in data.values():
        if not isinstance(row, dict):
            continue
        if str(row.get("ticker", "")).upper() != symbol:
            continue
        cik = _normalize_cik(row.get("cik_str"))
        if cik:
            _TICKER_CIK_CACHE[symbol] = cik
            return cik
    return None


def _get_submissions(cik: str) -> dict[str, Any] | None:
    if cik in _SUBMISSIONS_CACHE:
        return _SUBMISSIONS_CACHE[cik]
    data = _sec_get_json(_SEC_SUBMISSIONS_URL.format(cik=cik), source="sec_submissions")
    if isinstance(data, dict):
        _SUBMISSIONS_CACHE[cik] = data
        return data
    return None


def _recent_filings_from_submissions(
    ticker: str,
    cik: str,
    submissions: dict[str, Any],
    *,
    limit: int,
) -> list[dict[str, Any]]:
    recent = (submissions.get("filings") or {}).get("recent") or {}
    forms = recent.get("form") if isinstance(recent, dict) else None
    accession_numbers = recent.get("accessionNumber") if isinstance(recent, dict) else None
    filed_dates = recent.get("filingDate") if isinstance(recent, dict) else None
    descriptions = recent.get("primaryDocDescription") if isinstance(recent, dict) else None
    primary_docs = recent.get("primaryDocument") if isinstance(recent, dict) else None
    if not all(isinstance(value, list) for value in (forms, accession_numbers, filed_dates)):
        return []

    filings: list[dict[str, Any]] = []
    for idx, form in enumerate(forms):
        form_type = str(form or "")
        if form_type not in _RECENT_FORMS:
            continue
        accession = _value_at(accession_numbers, idx)
        filed_at = _value_at(filed_dates, idx)
        if not accession:
            continue
        primary_doc = _value_at(primary_docs, idx) if isinstance(primary_docs, list) else ""
        description = (
            _value_at(descriptions, idx)
            if isinstance(descriptions, list)
            else ""
        ) or f"{form_type} filing"
        filing_url = _filing_url(cik, accession, primary_doc)
        filings.append(
            {
                "ticker": ticker,
                "form_type": form_type,
                "filed_at": filed_at or "",
                "accession_number": accession,
                "description": description,
                "filing_url": filing_url,
                "url": filing_url,
                "source": "SEC EDGAR",
                "warnings": [],
            }
        )
        if len(filings) >= limit:
            break
    return filings


def _filing_url(cik: str, accession: str, primary_doc: str | None = None) -> str:
    cik_int = str(int(cik))
    accession_no_dashes = accession.replace("-", "")
    if primary_doc:
        return f"{_SEC_ARCHIVES}/{cik_int}/{accession_no_dashes}/{primary_doc}"
    return f"{_SEC_ARCHIVES}/{cik_int}/{accession_no_dashes}/{accession}-index.html"


def _sec_get_json(url: str, *, source: str) -> Any | None:
    from tradingagents.infra.http import safe_get_json

    return safe_get_json(
        url,
        headers={"User-Agent": _sec_user_agent(), "Accept-Encoding": "gzip, deflate", "Host": _host_for(url)},
        source=source,
        attempts=2,
    )


def _sec_user_agent() -> str:
    return os.getenv("SEC_USER_AGENT", "IMPERIA personal research app contact@example.com")


def _host_for(url: str) -> str:
    return "data.sec.gov" if "data.sec.gov" in url else "www.sec.gov"


def _normalize_cik(value: Any) -> str | None:
    try:
        return f"{int(value):010d}"
    except (TypeError, ValueError):
        return None


def _value_at(values: list[Any], idx: int) -> str:
    if idx >= len(values):
        return ""
    value = values[idx]
    return "" if value is None else str(value)


def _clear_sec_caches_for_tests() -> None:
    _TICKER_CIK_CACHE.clear()
    _SUBMISSIONS_CACHE.clear()
