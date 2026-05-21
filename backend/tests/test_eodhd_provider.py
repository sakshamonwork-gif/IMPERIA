"""Tests for EODHD provider adapter.

All HTTP calls are mocked -- no real API calls.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")


class TestGetEohdQuote:
    def test_returns_none_when_key_not_configured(self, monkeypatch):
        monkeypatch.delenv("EODHD_API_KEY", raising=False)

        from tradingagents.providers.eodhd import get_eodhd_quote

        result = get_eodhd_quote("AAPL")
        assert result is None

    def test_returns_none_when_api_returns_none(self, monkeypatch):
        monkeypatch.setenv("EODHD_API_KEY", "eodhd_test_12345678")

        with patch("tradingagents.infra.http.safe_get_json", return_value=None):
            from tradingagents.providers.eodhd import get_eodhd_quote

            result = get_eodhd_quote("AAPL")
        assert result is None

    def test_returns_quote_dict_on_success(self, monkeypatch):
        monkeypatch.setenv("EODHD_API_KEY", "eodhd_test_12345678")

        mock_data = {
            "code": "AAPL.US",
            "close": 185.5,
            "previousClose": 183.0,
            "change": 2.5,
            "change_p": 1.37,
            "volume": 62000000,
            "high": 186.0,
            "low": 184.5,
        }

        with patch("tradingagents.infra.http.safe_get_json", return_value=mock_data):
            from tradingagents.providers.eodhd import get_eodhd_quote

            result = get_eodhd_quote("AAPL")

        assert result is not None
        assert result["ticker"] == "AAPL"
        assert result["source"] == "eodhd"
        assert isinstance(result["warnings"], list)

    def test_api_key_not_in_returned_dict(self, monkeypatch):
        monkeypatch.setenv("EODHD_API_KEY", "eodhd_secret_key_12345678")

        mock_data = {"code": "AAPL.US", "close": 185.5, "previousClose": 183.0, "change": 2.5, "change_p": 1.4}
        with patch("tradingagents.infra.http.safe_get_json", return_value=mock_data):
            from tradingagents.providers.eodhd import get_eodhd_quote

            result = get_eodhd_quote("AAPL")

        result_str = str(result)
        assert "eodhd_secret_key_12345678" not in result_str


class TestGetEohdFundamentals:
    def test_returns_none_when_key_not_configured(self, monkeypatch):
        monkeypatch.delenv("EODHD_API_KEY", raising=False)

        from tradingagents.providers.eodhd import get_eodhd_fundamentals

        result = get_eodhd_fundamentals("AAPL")
        assert result is None

    def test_returns_fundamentals_on_success(self, monkeypatch):
        monkeypatch.setenv("EODHD_API_KEY", "eodhd_test_12345678")

        mock_data = {
            "Highlights": {
                "MarketCapitalization": 2900000000000,
                "PERatio": 28.5,
                "EarningsShare": 6.13,
                "ProfitMargin": 0.255,
                "OperatingMarginTTM": 0.298,
                "ReturnOnEquityTTM": 1.45,
                "ReturnOnAssetsTTM": 0.22,
                "QuarterlyRevenueGrowthYOY": 0.08,
            },
            "Valuation": {
                "EnterpriseValueEbitda": 22.5,
                "PriceBookMRQ": 46.2,
                "PriceSalesTTM": 7.8,
            },
            "Technicals": {
                "Beta": 1.21,
                "52WeekHigh": 200.0,
                "52WeekLow": 155.0,
            },
        }

        with patch("tradingagents.infra.http.safe_get_json", return_value=mock_data):
            from tradingagents.providers.eodhd import get_eodhd_fundamentals

            result = get_eodhd_fundamentals("AAPL")

        assert result is not None
        assert result["pe_ratio"] == 28.5
        assert result["market_cap"] == 2900000000000
        assert result["beta"] == 1.21
        assert result["source"] == "eodhd"
