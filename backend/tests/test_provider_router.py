"""Tests for ProviderRouter fallback dispatch.

All HTTP calls are mocked -- no real API calls are made.
Tests run with IMPERIA_DEMO_MODE=true.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from tradingagents.providers.router import ProviderRouter, get_router


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "false")


class TestProviderRouterQuote:
    def test_get_quote_falls_back_to_yfinance_when_twelve_data_unconfigured(self, monkeypatch):
        monkeypatch.delenv("TWELVE_DATA_API_KEY", raising=False)
        mock_quote = {"ticker": "AAPL", "price": 150.0, "source": "yfinance", "warnings": []}

        with patch("tradingagents.providers.market_data.get_quote", return_value=mock_quote):
            router = ProviderRouter()
            result = router.get_quote("AAPL")

        assert result["price"] == 150.0

    def test_get_quote_returns_warning_dict_when_all_providers_fail(self, monkeypatch):
        monkeypatch.delenv("TWELVE_DATA_API_KEY", raising=False)
        monkeypatch.delenv("FINNHUB_API_KEY", raising=False)
        monkeypatch.delenv("ALPHA_VANTAGE_API_KEY", raising=False)

        with (
            patch("tradingagents.providers.twelve_data.get_twelve_data_quote", return_value=None),
            patch("tradingagents.providers.market_data.get_quote", side_effect=Exception("yf error")),
        ):
            router = ProviderRouter()
            result = router.get_quote("FAKE")

        assert result["price"] is None
        assert "warnings" in result

    def test_get_quote_uses_twelve_data_when_key_configured(self, monkeypatch):
        monkeypatch.setenv("TWELVE_DATA_API_KEY", "test_key_12345678")
        td_quote = {"ticker": "NVDA", "price": 900.0, "source": "twelve_data", "warnings": []}

        with patch("tradingagents.providers.twelve_data.get_twelve_data_quote", return_value=td_quote):
            router = ProviderRouter()
            result = router.get_quote("NVDA")

        assert result["source"] == "twelve_data"
        assert result["price"] == 900.0

    def test_get_quote_uses_fmp_before_yfinance_when_twelve_data_unavailable(self, monkeypatch):
        monkeypatch.delenv("TWELVE_DATA_API_KEY", raising=False)
        monkeypatch.setenv("FINANCIAL_MODELING_PREP_API_KEY", "fmp_key_12345678")
        fmp_quote = {"ticker": "AAPL", "price": 200.0, "source": "fmp", "warnings": []}

        with (
            patch("tradingagents.providers.twelve_data.get_twelve_data_quote", return_value=None),
            patch("tradingagents.providers.fmp.get_fmp_quote", return_value=fmp_quote),
            patch("tradingagents.providers.market_data.get_quote") as yf_quote,
        ):
            router = ProviderRouter()
            result = router.get_quote("AAPL")

        assert result["source"] == "fmp"
        yf_quote.assert_not_called()


class TestProviderRouterProfile:
    def test_get_profile_falls_back_to_yfinance_when_fmp_unconfigured(self, monkeypatch):
        monkeypatch.delenv("FINANCIAL_MODELING_PREP_API_KEY", raising=False)
        mock_profile = {"ticker": "AAPL", "name": "Apple Inc.", "source": "yfinance", "warnings": []}

        with patch("tradingagents.providers.market_data.get_profile", return_value=mock_profile):
            router = ProviderRouter()
            result = router.get_profile("AAPL")

        assert result["name"] == "Apple Inc."

    def test_get_profile_uses_fmp_when_key_configured(self, monkeypatch):
        monkeypatch.setenv("FINANCIAL_MODELING_PREP_API_KEY", "fmp_key_12345678")
        fmp_profile = {"ticker": "MSFT", "name": "Microsoft Corporation", "source": "fmp", "warnings": []}

        with patch("tradingagents.providers.fmp.get_fmp_profile", return_value=fmp_profile):
            router = ProviderRouter()
            result = router.get_profile("MSFT")

        assert result["source"] == "fmp"


class TestProviderRouterNews:
    def test_get_news_falls_back_to_yfinance_when_news_providers_unconfigured(self, monkeypatch):
        monkeypatch.delenv("NEWS_API_KEY", raising=False)
        monkeypatch.delenv("NEWSDATA_API_KEY", raising=False)
        monkeypatch.delenv("THENEWSAPI_API_TOKEN", raising=False)
        monkeypatch.delenv("TAVILY_API_KEY", raising=False)

        mock_news = [{"title": "NVDA article", "url": "http://example.com/1", "source": "yfinance", "provider": "yfinance"}]
        yf_return = {"news": mock_news}

        with patch("tradingagents.providers.news.get_news", return_value=yf_return):
            router = ProviderRouter()
            result = router.get_news("NVDA", limit=5)

        assert len(result) > 0

    def test_get_news_deduplicates_by_url(self, monkeypatch):
        monkeypatch.setenv("NEWS_API_KEY", "newsapi_key_12345678")
        monkeypatch.setenv("NEWSDATA_API_KEY", "newsdata_key_12345678")

        duplicate_url = "http://example.com/same-article"
        newsapi_results = [
            {"title": "AAPL Article 1", "url": duplicate_url, "source": "newsapi", "provider": "newsapi"},
            {"title": "AAPL Article 2", "url": "http://example.com/article2", "source": "newsapi", "provider": "newsapi"},
        ]
        newsdata_results = [
            {"title": "AAPL Duplicate", "url": duplicate_url, "source": "newsdata", "provider": "newsdata"},
        ]

        with (
            patch("tradingagents.providers.marketaux.get_marketaux_news", return_value=[]),
            patch("tradingagents.providers.fmp.get_fmp_news", return_value=[]),
            patch("tradingagents.providers.tavily.get_tavily_news", return_value=[]),
            patch("tradingagents.providers.newsapi.get_newsapi_articles", return_value=newsapi_results),
            patch("tradingagents.providers.newsdata.get_newsdata_articles", return_value=newsdata_results),
            patch("tradingagents.providers.thenewsapi.get_thenewsapi_articles", return_value=[]),
            patch("tradingagents.providers.news.get_news", return_value=[]),
        ):
            router = ProviderRouter()
            result = router.get_news("AAPL", limit=10)

        urls = [a.get("url") for a in result]
        assert urls.count(duplicate_url) == 1

    def test_get_news_respects_limit(self, monkeypatch):
        monkeypatch.setenv("NEWS_API_KEY", "newsapi_key_12345678")

        many_articles = [
            {"title": f"TSLA Article {i}", "url": f"http://example.com/{i}", "source": "newsapi", "provider": "newsapi"}
            for i in range(20)
        ]
        with patch("tradingagents.providers.newsapi.get_newsapi_articles", return_value=many_articles):
            router = ProviderRouter()
            result = router.get_news("TSLA", limit=5)

        assert len(result) <= 5


class TestProviderRouterFundamentals:
    def test_get_fundamentals_falls_back_to_yfinance(self, monkeypatch):
        monkeypatch.delenv("FINANCIAL_MODELING_PREP_API_KEY", raising=False)
        monkeypatch.delenv("EODHD_API_KEY", raising=False)
        mock_snapshot = {
            "ticker": "AAPL",
            "latest_metrics": {
                "pe_ratio": {"value": 28.5, "provider": "YFINANCE"}
            },
            "source": "yfinance",
            "warnings": [],
        }

        with patch("tradingagents.services.financial_statement_service.FinancialStatementService.get_financial_snapshot", return_value=mock_snapshot):
            router = ProviderRouter()
            result = router.get_fundamentals("AAPL")

        assert result["pe_ratio"] == 28.5


class TestProviderRouterStatus:
    def test_provider_status_returns_list(self):
        router = ProviderRouter()
        status = router.provider_status()
        assert isinstance(status, list)
        assert len(status) >= 10

    def test_provider_status_never_returns_key_values(self):
        router = ProviderRouter()
        status = router.provider_status()
        for entry in status:
            # Only allowed keys
            assert set(entry.keys()) == {"name", "configured", "purpose"}

    def test_provider_status_configured_is_bool(self):
        router = ProviderRouter()
        status = router.provider_status()
        for entry in status:
            assert isinstance(entry["configured"], bool)

    def test_yfinance_always_configured(self):
        router = ProviderRouter()
        status = router.provider_status()
        yfinance = next(p for p in status if p["name"] == "yfinance")
        assert yfinance["configured"] is True


class TestGetRouterSingleton:
    def test_get_router_returns_provider_router(self):
        router = get_router()
        assert isinstance(router, ProviderRouter)

    def test_get_router_returns_singleton(self):
        r1 = get_router()
        r2 = get_router()
        assert r1 is r2
