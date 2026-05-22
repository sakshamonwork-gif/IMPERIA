"""Tests for expanded FRED macro provider (9 series).

All HTTP calls are mocked -- no real API calls.
"""

from __future__ import annotations

from unittest.mock import call, patch

import pytest


@pytest.fixture(autouse=True)
def demo_mode_off(monkeypatch):
    """Use live-mode for these tests (mock the HTTP, not the whole provider)."""
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "false")


class TestGetMacroContextExpanded:
    EXPANDED_SERIES = [
        "fed_funds_rate",
        "cpi_yoy",
        "unemployment",
        "ten_year_yield",
        "two_year_yield",
        "gdp_growth",
        "core_pce",
        "retail_sales_yoy",
        "consumer_sentiment",
    ]

    def test_returns_warning_when_fred_key_not_configured(self, monkeypatch):
        monkeypatch.delenv("FRED_API_KEY", raising=False)

        from tradingagents.providers.macro import get_macro_context

        with patch("tradingagents.providers.market_data.get_quote", return_value={"price": 100, "change_pct": 0.5, "source": "mock"}):
            result = get_macro_context(sector="Technology")
        assert "warnings" in result
        assert any("FRED_API_KEY" in w for w in result["warnings"])
        assert result["source"] == "market_proxy"
        assert result["sector_etf"] == "XLK"
        assert "SPY" in result["proxies"]

    def test_includes_all_nine_series_keys_on_success(self, monkeypatch):
        monkeypatch.setenv("FRED_API_KEY", "fred_test_key_12345678")

        def mock_get_json(url, *, params, source, attempts=3, **kwargs):
            return {"observations": [{"value": "4.5", "date": "2025-10-01"}]}

        with patch("tradingagents.infra.http.safe_get_json", side_effect=mock_get_json):
            from tradingagents.providers.macro import get_macro_context

            result = get_macro_context()

        for key in self.EXPANDED_SERIES:
            assert key in result, f"Missing expected series key: {key}"

    def test_handles_missing_series_gracefully(self, monkeypatch):
        monkeypatch.setenv("FRED_API_KEY", "fred_test_key_12345678")

        def mock_get_json(url, *, params, source, attempts=3, **kwargs):
            series_id = params.get("series_id", "")
            # Return None for one series to test warning
            if series_id == "UMCSENT":
                return None
            return {"observations": [{"value": "4.5", "date": "2025-10-01"}]}

        with patch("tradingagents.infra.http.safe_get_json", side_effect=mock_get_json):
            from tradingagents.providers.macro import get_macro_context

            result = get_macro_context()

        assert "warnings" in result
        assert any("UMCSENT" in w for w in result["warnings"])

    def test_handles_dot_value_as_none(self, monkeypatch):
        """FRED uses '.' as a missing-value sentinel."""
        monkeypatch.setenv("FRED_API_KEY", "fred_test_key_12345678")

        call_count = [0]

        def mock_get_json(url, *, params, source, attempts=3, **kwargs):
            call_count[0] += 1
            # Return "." for consumer_sentiment series
            if params.get("series_id") == "UMCSENT":
                return {"observations": [{"value": ".", "date": "2025-10-01"}]}
            return {"observations": [{"value": "4.5", "date": "2025-10-01"}]}

        with patch("tradingagents.infra.http.safe_get_json", side_effect=mock_get_json):
            from tradingagents.providers.macro import get_macro_context

            result = get_macro_context()

        assert result.get("consumer_sentiment") is None

    def test_api_key_not_in_http_log(self, monkeypatch, caplog):
        import logging

        monkeypatch.setenv("FRED_API_KEY", "fred_super_secret_12345678")

        def mock_get_json(url, *, params, source, attempts=3, **kwargs):
            return {"observations": [{"value": "5.0", "date": "2025-10-01"}]}

        with caplog.at_level(logging.DEBUG):
            with patch("tradingagents.infra.http.safe_get_json", side_effect=mock_get_json):
                from tradingagents.providers.macro import get_macro_context

                get_macro_context()

        for record in caplog.records:
            assert "fred_super_secret_12345678" not in record.getMessage()


class TestGetYieldCurve:
    def test_returns_demo_in_demo_mode(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")

        from tradingagents.providers.macro import get_yield_curve

        result = get_yield_curve()
        assert "two_year" in result
        assert "ten_year" in result
        assert "spread" in result
        assert "inverted" in result

    def test_returns_warning_when_key_missing(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "false")
        monkeypatch.delenv("FRED_API_KEY", raising=False)

        from tradingagents.providers.macro import get_yield_curve

        result = get_yield_curve()
        assert "warnings" in result
        assert any("FRED_API_KEY" in w for w in result["warnings"])

    def test_computes_spread_and_inversion(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "false")
        monkeypatch.setenv("FRED_API_KEY", "fred_test_key_12345678")

        def mock_get_json(url, *, params, source, attempts=3, **kwargs):
            series_id = params.get("series_id")
            if series_id == "DGS2":
                return {"observations": [{"value": "4.85"}]}
            if series_id == "DGS10":
                return {"observations": [{"value": "4.32"}]}
            return None

        with patch("tradingagents.infra.http.safe_get_json", side_effect=mock_get_json):
            from tradingagents.providers.macro import get_yield_curve

            result = get_yield_curve()

        assert result["two_year"] == 4.85
        assert result["ten_year"] == 4.32
        assert result["inverted"] is True
        assert result["spread"] == pytest.approx(-0.53, abs=0.001)
