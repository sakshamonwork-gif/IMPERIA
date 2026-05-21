"""Tests that providers handle missing API keys and bad state gracefully.

All tests must pass without any live API keys configured.
Providers must return structured results with warnings rather than raising.
"""

from __future__ import annotations

import os

import pytest


class TestDemoProvider:
    def test_is_demo_mode_default_false(self, monkeypatch):
        monkeypatch.delenv("IMPERIA_DEMO_MODE", raising=False)
        from importlib import reload
        import tradingagents.providers.demo.provider as dm
        assert dm.is_demo_mode() is False

    def test_is_demo_mode_true_when_set(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
        from tradingagents.providers.demo.provider import is_demo_mode
        assert is_demo_mode() is True

    def test_is_demo_mode_accepts_1(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "1")
        from tradingagents.providers.demo.provider import is_demo_mode
        assert is_demo_mode() is True

    def test_get_demo_quote_known_ticker(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
        from tradingagents.providers.demo.provider import get_demo_quote
        result = get_demo_quote("AAPL")
        assert result is not None
        assert result["ticker"] == "AAPL"
        assert isinstance(result["price"], float)

    def test_get_demo_quote_unknown_ticker_returns_none(self):
        from tradingagents.providers.demo.provider import get_demo_quote
        result = get_demo_quote("TOTALLY_UNKNOWN_XYZ")
        assert result is None

    def test_get_demo_quote_has_warnings(self):
        from tradingagents.providers.demo.provider import get_demo_quote
        result = get_demo_quote("NVDA")
        assert isinstance(result["warnings"], list)
        assert len(result["warnings"]) > 0

    def test_get_demo_profile_known_ticker(self):
        from tradingagents.providers.demo.provider import get_demo_profile
        result = get_demo_profile("MSFT")
        assert result is not None
        assert result["ticker"] == "MSFT"
        assert result["name"] == "Microsoft Corporation"

    def test_get_demo_news_returns_list(self):
        from tradingagents.providers.demo.provider import get_demo_news
        result = get_demo_news("NVDA", limit=3)
        assert isinstance(result, list)
        assert len(result) <= 3

    def test_get_demo_macro_returns_dict(self):
        from tradingagents.providers.demo.provider import get_demo_macro
        result = get_demo_macro()
        assert isinstance(result, dict)
        assert "fed_funds_rate" in result
        assert "source" in result

    def test_get_demo_price_history_returns_rows(self):
        from tradingagents.providers.demo.provider import get_demo_price_history
        rows = get_demo_price_history("AAPL", days=10)
        assert isinstance(rows, list)
        assert len(rows) == 10
        assert "date" in rows[0]
        assert "close" in rows[0]


class TestMarketDataProvider:
    def test_get_quote_demo_mode_no_exception(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
        from tradingagents.providers.market_data import get_quote
        result = get_quote("AAPL")
        assert isinstance(result, dict)
        assert "ticker" in result
        assert "source" in result

    def test_get_quote_no_yfinance_no_keys_returns_dict(self, monkeypatch):
        monkeypatch.delenv("IMPERIA_DEMO_MODE", raising=False)
        monkeypatch.delenv("FINNHUB_API_KEY", raising=False)
        monkeypatch.delenv("ALPHA_VANTAGE_API_KEY", raising=False)
        from tradingagents.providers.market_data import get_quote
        result = get_quote("NONEXISTENT_TICKER_99")
        assert isinstance(result, dict)
        assert "warnings" in result

    def test_get_profile_demo_mode_no_exception(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
        from tradingagents.providers.market_data import get_profile
        result = get_profile("MSFT")
        assert isinstance(result, dict)
        assert "ticker" in result

    def test_get_price_history_demo_mode(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
        from tradingagents.providers.market_data import get_price_history
        rows = get_price_history("NVDA", days=5)
        assert isinstance(rows, list)
        assert len(rows) == 5


class TestNewsProvider:
    def test_get_news_demo_mode_no_exception(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
        from tradingagents.providers.news import get_news
        result = get_news("AAPL")
        assert isinstance(result, list)

    def test_get_news_returns_list_no_yfinance(self, monkeypatch):
        monkeypatch.delenv("IMPERIA_DEMO_MODE", raising=False)
        from tradingagents.providers.news import get_news
        result = get_news("AAPL_FAKE_TICKER_NO_NET")
        assert isinstance(result, list)


class TestMacroProvider:
    def test_get_macro_no_fred_key_returns_dict(self, monkeypatch):
        monkeypatch.delenv("IMPERIA_DEMO_MODE", raising=False)
        monkeypatch.delenv("FRED_API_KEY", raising=False)
        from tradingagents.providers.macro import get_macro_context
        result = get_macro_context()
        assert isinstance(result, dict)
        assert "warnings" in result
        assert any("FRED_API_KEY" in w for w in result["warnings"])

    def test_get_macro_demo_mode_returns_indicators(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
        from tradingagents.providers.macro import get_macro_context
        result = get_macro_context()
        assert isinstance(result, dict)
        assert "fed_funds_rate" in result
        assert isinstance(result["fed_funds_rate"], float)


class TestFundamentalsProvider:
    def test_get_fundamentals_demo_mode(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
        from tradingagents.providers.fundamentals import get_fundamentals
        result = get_fundamentals("AAPL")
        assert isinstance(result, dict)
        assert result["ticker"] == "AAPL"
        assert "pe_ratio" in result

    def test_get_fundamentals_no_exception_on_bad_ticker(self, monkeypatch):
        monkeypatch.delenv("IMPERIA_DEMO_MODE", raising=False)
        from tradingagents.providers.fundamentals import get_fundamentals
        result = get_fundamentals("FAKE_TICKER_XYZ_999")
        assert isinstance(result, dict)
        assert "warnings" in result


class TestFilingsProvider:
    def test_get_recent_filings_demo_mode(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
        from tradingagents.providers.filings import get_recent_filings
        result = get_recent_filings("AAPL")
        assert isinstance(result, list)
        assert len(result) > 0
        assert result[0]["form_type"] in ("10-K", "10-Q", "8-K")

    def test_get_recent_filings_no_demo_returns_list(self, monkeypatch):
        monkeypatch.delenv("IMPERIA_DEMO_MODE", raising=False)
        from tradingagents.providers.filings import get_recent_filings
        result = get_recent_filings("AAPL")
        assert isinstance(result, list)


class TestSentimentProvider:
    def test_get_sentiment_demo_mode(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
        from tradingagents.providers.sentiment import get_sentiment
        result = get_sentiment("NVDA")
        assert isinstance(result, dict)
        assert "sentiment_label" in result
        assert result["sentiment_label"] in ("bullish", "neutral", "bearish")

    def test_get_sentiment_no_demo_returns_dict(self, monkeypatch):
        monkeypatch.delenv("IMPERIA_DEMO_MODE", raising=False)
        from tradingagents.providers.sentiment import get_sentiment
        result = get_sentiment("AAPL")
        assert isinstance(result, dict)
        assert "warnings" in result


class TestInsiderProvider:
    def test_get_insider_activity_demo_mode(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
        from tradingagents.providers.insider_institutional import get_insider_activity
        result = get_insider_activity("AAPL")
        assert isinstance(result, dict)
        assert "transactions" in result

    def test_get_institutional_holders_demo_mode(self, monkeypatch):
        monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
        from tradingagents.providers.insider_institutional import get_institutional_holders
        result = get_institutional_holders("MSFT")
        assert isinstance(result, dict)
        assert "holders" in result
        assert len(result["holders"]) > 0


class TestFallbacksProvider:
    def test_finnhub_returns_none_without_key(self, monkeypatch):
        monkeypatch.delenv("FINNHUB_API_KEY", raising=False)
        from tradingagents.providers.market.fallbacks import get_finnhub_quote
        assert get_finnhub_quote("AAPL") is None

    def test_alpha_vantage_returns_none_without_key(self, monkeypatch):
        monkeypatch.delenv("ALPHA_VANTAGE_API_KEY", raising=False)
        from tradingagents.providers.market.fallbacks import get_alpha_vantage_quote
        assert get_alpha_vantage_quote("AAPL") is None

    def test_get_provider_quote_fallback_returns_none_without_keys(self, monkeypatch):
        monkeypatch.delenv("FINNHUB_API_KEY", raising=False)
        monkeypatch.delenv("ALPHA_VANTAGE_API_KEY", raising=False)
        from tradingagents.providers.market.fallbacks import get_provider_quote_fallback
        assert get_provider_quote_fallback("AAPL") is None


class TestConfigModule:
    def test_get_env_returns_default_when_unset(self, monkeypatch):
        monkeypatch.delenv("NONEXISTENT_TEST_KEY_XYZ", raising=False)
        from tradingagents.infra.config import get_env
        assert get_env("NONEXISTENT_TEST_KEY_XYZ", "default_value") == "default_value"

    def test_get_bool_env_default_false(self, monkeypatch):
        monkeypatch.delenv("NONEXISTENT_BOOL_KEY", raising=False)
        from tradingagents.infra.config import get_bool_env
        assert get_bool_env("NONEXISTENT_BOOL_KEY") is False

    def test_get_bool_env_true_variants(self, monkeypatch):
        from tradingagents.infra.config import get_bool_env
        for val in ("1", "true", "yes", "on"):
            monkeypatch.setenv("TEST_BOOL_KEY", val)
            assert get_bool_env("TEST_BOOL_KEY") is True

    def test_get_env_optional_returns_none_when_unset(self, monkeypatch):
        monkeypatch.delenv("NONEXISTENT_OPTIONAL_KEY", raising=False)
        from tradingagents.infra.config import get_env_optional
        assert get_env_optional("NONEXISTENT_OPTIONAL_KEY") is None
