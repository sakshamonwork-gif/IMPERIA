"""Tests for Financial Modeling Prep (FMP) provider adapter.

All HTTP calls are mocked -- no real API calls.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "false")


class TestGetFmpQuote:
    def test_returns_none_when_key_not_configured(self, monkeypatch):
        monkeypatch.delenv("FINANCIAL_MODELING_PREP_API_KEY", raising=False)

        from tradingagents.providers.fmp import get_fmp_quote

        result = get_fmp_quote("AAPL")
        assert result is None

    def test_returns_none_when_api_returns_empty(self, monkeypatch):
        monkeypatch.setenv("FINANCIAL_MODELING_PREP_API_KEY", "fmp_test_key_12345678")

        with patch("tradingagents.providers.fmp.safe_get_json", return_value=[]):
            from tradingagents.providers.fmp import get_fmp_quote

            result = get_fmp_quote("AAPL")
        assert result is None

    def test_returns_quote_dict_on_success(self, monkeypatch):
        monkeypatch.setenv("FINANCIAL_MODELING_PREP_API_KEY", "fmp_test_key_12345678")

        mock_data = [{
            "symbol": "AAPL",
            "price": 185.5,
            "change": 2.3,
            "previousClose": 183.2,
            "changesPercentage": 1.25,
            "volume": 58000000,
            "marketCap": 2850000000000,
            "dayHigh": 186.0,
            "dayLow": 184.0,
            "yearHigh": 200.0,
            "yearLow": 155.0,
            "name": "Apple Inc.",
            "exchange": "NASDAQ",
        }]

        with patch("tradingagents.providers.fmp.safe_get_json", return_value=mock_data):
            from tradingagents.providers.fmp import get_fmp_quote

            result = get_fmp_quote("AAPL")

        assert result is not None
        assert result["ticker"] == "AAPL"
        assert result["price"] == 185.5
        assert result["source"] == "fmp"
        assert isinstance(result["warnings"], list)

    def test_api_key_not_in_returned_dict(self, monkeypatch):
        monkeypatch.setenv("FINANCIAL_MODELING_PREP_API_KEY", "fmp_secret_12345678")

        mock_data = [{"symbol": "AAPL", "price": 150.0, "change": 1.0, "previousClose": 149.0}]
        with patch("tradingagents.infra.http.safe_get_json", return_value=mock_data):
            from tradingagents.providers.fmp import get_fmp_quote

            result = get_fmp_quote("AAPL")

        result_str = str(result)
        assert "fmp_secret_12345678" not in result_str


class TestGetFmpProfile:
    def test_returns_none_when_key_not_configured(self, monkeypatch):
        monkeypatch.delenv("FINANCIAL_MODELING_PREP_API_KEY", raising=False)

        from tradingagents.providers.fmp import get_fmp_profile

        result = get_fmp_profile("AAPL")
        assert result is None

    def test_returns_profile_on_success(self, monkeypatch):
        monkeypatch.setenv("FINANCIAL_MODELING_PREP_API_KEY", "fmp_test_key_12345678")

        mock_data = [{
            "symbol": "AAPL",
            "companyName": "Apple Inc.",
            "sector": "Technology",
            "industry": "Consumer Electronics",
            "exchangeShortName": "NASDAQ",
            "description": "Apple Inc. designs and manufactures consumer electronics.",
            "website": "https://www.apple.com",
            "ceo": "Tim Cook",
        }]

        with patch("tradingagents.providers.fmp.safe_get_json", return_value=mock_data):
            from tradingagents.providers.fmp import get_fmp_profile

            result = get_fmp_profile("AAPL")

        assert result is not None
        assert result["name"] == "Apple Inc."
        assert result["sector"] == "Technology"
        assert result["source"] == "fmp"


class TestGetFmpFundamentals:
    def test_returns_none_when_key_not_configured(self, monkeypatch):
        monkeypatch.delenv("FINANCIAL_MODELING_PREP_API_KEY", raising=False)

        from tradingagents.providers.fmp import get_fmp_fundamentals

        result = get_fmp_fundamentals("AAPL")
        assert result is None

    def test_returns_fundamentals_on_success(self, monkeypatch):
        monkeypatch.setenv("FINANCIAL_MODELING_PREP_API_KEY", "fmp_test_key_12345678")

        mock_data = [{
            "peRatioTTM": 28.5,
            "pbRatioTTM": 46.2,
            "priceToSalesRatioTTM": 7.8,
            "roeTTM": 1.45,
            "debtToEquityTTM": 1.73,
            "grossProfitMarginTTM": 0.435,
            "operatingProfitMarginTTM": 0.298,
            "netProfitMarginTTM": 0.255,
        }]

        with patch("tradingagents.providers.fmp.safe_get_json", return_value=mock_data):
            from tradingagents.providers.fmp import get_fmp_fundamentals

            result = get_fmp_fundamentals("AAPL")

        assert result is not None
        assert result["pe_ratio"] == 28.5
        assert result["source"] == "fmp"
