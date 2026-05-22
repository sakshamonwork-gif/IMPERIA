"""Tests for SEC EDGAR filings provider."""

from __future__ import annotations

from unittest.mock import patch


def test_resolve_cik_uses_sec_ticker_map(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "false")
    from tradingagents.providers import filings

    filings._clear_sec_caches_for_tests()

    def fake_get(url, *, headers=None, source="", attempts=2, **kwargs):
        assert headers["User-Agent"]
        return {"0": {"ticker": "NVDA", "cik_str": 1045810, "title": "NVIDIA CORP"}}

    with patch("tradingagents.infra.http.safe_get_json", side_effect=fake_get):
        assert filings.resolve_cik("nvda") == "0001045810"


def test_get_recent_filings_returns_recent_sec_forms(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "false")
    monkeypatch.setenv("SEC_USER_AGENT", "IMPERIA test contact@example.com")
    from tradingagents.providers import filings

    filings._clear_sec_caches_for_tests()

    ticker_map = {"0": {"ticker": "AAPL", "cik_str": 320193, "title": "Apple Inc."}}
    submissions = {
        "filings": {
            "recent": {
                "form": ["4", "10-Q", "8-K", "10-K"],
                "accessionNumber": [
                    "0000320193-26-000001",
                    "0000320193-26-000002",
                    "0000320193-26-000003",
                    "0000320193-25-000099",
                ],
                "filingDate": ["2026-01-01", "2026-02-01", "2026-03-01", "2025-11-01"],
                "primaryDocDescription": ["Ownership", "Quarterly report", "Current report", "Annual report"],
                "primaryDocument": ["xslF345X05/doc4.xml", "aapl-20260201.htm", "aapl-8k.htm", "aapl-10k.htm"],
            }
        }
    }

    def fake_get(url, *, headers=None, source="", attempts=2, **kwargs):
        assert headers["User-Agent"] == "IMPERIA test contact@example.com"
        if "company_tickers" in url:
            return ticker_map
        if "submissions" in url:
            return submissions
        return None

    with patch("tradingagents.infra.http.safe_get_json", side_effect=fake_get):
        result = filings.get_recent_filings("AAPL", limit=2)

    assert [item["form_type"] for item in result] == ["10-Q", "8-K"]
    assert result[0]["accession_number"] == "0000320193-26-000002"
    assert result[0]["filing_url"].startswith("https://www.sec.gov/Archives/edgar/data/320193/")
    assert result[0]["source"] == "SEC EDGAR"


def test_get_recent_filings_returns_empty_when_ticker_not_found(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "false")
    from tradingagents.providers import filings

    filings._clear_sec_caches_for_tests()

    with patch("tradingagents.infra.http.safe_get_json", return_value={}):
        assert filings.get_recent_filings("NOPE") == []
