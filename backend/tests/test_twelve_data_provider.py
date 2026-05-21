"""Tests for Twelve Data provider adapter.

All HTTP calls are mocked -- no real API calls.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")


class TestGetTwelveDataQuote:
    def test_returns_none_when_key_not_configured(self, monkeypatch):
        monkeypatch.delenv("TWELVE_DATA_API_KEY", raising=False)

        from tradingagents.providers.twelve_data import get_twelve_data_quote

        result = get_twelve_data_quote("AAPL")
        assert result is None

    def test_returns_none_on_api_error_response(self, monkeypatch):
        monkeypatch.setenv("TWELVE_DATA_API_KEY", "td_test_key_12345678")

        with patch("tradingagents.infra.http.safe_get_json", return_value={"code": 400, "message": "Invalid API key"}):
            from tradingagents.providers.twelve_data import get_twelve_data_quote

            result = get_twelve_data_quote("FAKE")
        assert result is None

    def test_returns_none_when_api_returns_none(self, monkeypatch):
        monkeypatch.setenv("TWELVE_DATA_API_KEY", "td_test_key_12345678")

        with patch("tradingagents.infra.http.safe_get_json", return_value=None):
            from tradingagents.providers.twelve_data import get_twelve_data_quote

            result = get_twelve_data_quote("AAPL")
        assert result is None

    def test_returns_quote_dict_on_success(self, monkeypatch):
        monkeypatch.setenv("TWELVE_DATA_API_KEY", "td_test_key_12345678")

        mock_data = {
            "symbol": "NVDA",
            "close": "875.40",
            "previous_close": "860.10",
            "volume": "45000000",
            "high": "880.0",
            "low": "855.0",
            "name": "NVIDIA Corp",
            "exchange": "NASDAQ",
            "currency": "USD",
            "fifty_two_week": {"high": "974.00", "low": "403.00"},
        }

        with patch("tradingagents.infra.http.safe_get_json", return_value=mock_data):
            from tradingagents.providers.twelve_data import get_twelve_data_quote

            result = get_twelve_data_quote("NVDA")

        assert result is not None
        assert result["ticker"] == "NVDA"
        assert result["price"] == 875.40
        assert result["source"] == "twelve_data"
        assert isinstance(result["warnings"], list)
        assert result["fifty_two_week_high"] == "974.00"

    def test_api_key_not_in_returned_dict(self, monkeypatch):
        monkeypatch.setenv("TWELVE_DATA_API_KEY", "td_secret_key_12345678")

        mock_data = {"symbol": "AAPL", "close": "185.0", "previous_close": "183.0"}
        with patch("tradingagents.infra.http.safe_get_json", return_value=mock_data):
            from tradingagents.providers.twelve_data import get_twelve_data_quote

            result = get_twelve_data_quote("AAPL")

        result_str = str(result)
        assert "td_secret_key_12345678" not in result_str
