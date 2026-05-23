"""Tests for news provider priority fallbacks, early stopping, and Tavily classification."""

from __future__ import annotations

from unittest.mock import MagicMock, patch
import pytest

from tradingagents.providers.router import ProviderRouter
from tradingagents.services.stock_service import StockService
from tradingagents.utils.relevance import classify_source_item


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")


class TestNewsPriority:
    def test_all_unconfigured_fallback_to_yfinance_and_tavily(self, monkeypatch):
        # 1. All provider keys unconfigured except Tavily: chain falls back to yfinance (free).
        # yfinance returns 3 items -> Tavily called for remaining enrichment (limit=10).
        monkeypatch.delenv("MARKETAUX_API_KEY", raising=False)
        monkeypatch.delenv("FINANCIAL_MODELING_PREP_API_KEY", raising=False)
        monkeypatch.delenv("FMP_API_KEY", raising=False)
        monkeypatch.delenv("NEWS_API_KEY", raising=False)
        monkeypatch.delenv("NEWSAPI_API_KEY", raising=False)
        monkeypatch.delenv("NEWSDATA_API_KEY", raising=False)
        monkeypatch.delenv("THENEWSAPI_API_TOKEN", raising=False)
        monkeypatch.delenv("THENEWSAPI_API_KEY", raising=False)
        monkeypatch.setenv("TAVILY_API_KEY", "tavily_key")

        yf_news = [
            {"title": "AAPL Article 1", "url": "http://yf1.com", "source": "yfinance", "published_at": "2026-05-22T12:00:00Z"},
            {"title": "AAPL Article 2", "url": "http://yf2.com", "source": "yfinance", "published_at": "2026-05-22T12:00:00Z"},
            {"title": "AAPL Article 3", "url": "http://yf3.com", "source": "yfinance", "published_at": "2026-05-22T12:00:00Z"},
        ]
        tavily_news = [
            {"title": "AAPL Tavily Enrichment", "url": "http://tav1.com", "source": "tavily", "published_at": "2026-05-22T12:00:00Z"}
        ]

        with (
            patch("tradingagents.providers.news.get_news", return_value=yf_news) as mock_yf,
            patch("tradingagents.providers.tavily.get_tavily_news", return_value=tavily_news) as mock_tavily,
        ):
            router = ProviderRouter()
            result = router.get_news("AAPL", limit=10)

        mock_yf.assert_called_once()
        mock_tavily.assert_called_once()
        assert len(result) == 4
        assert any(a["title"] == "AAPL Tavily Enrichment" for a in result)

        # Check diagnostics
        diags = getattr(result, "diagnostics", [])
        assert any(d["provider"] == "yfinance" and d["provider_attempted"] for d in diags)
        assert any(d["provider"] == "tavily" and d["provider_attempted"] for d in diags)

    def test_yfinance_meets_limit_stops_early(self, monkeypatch):
        # 2. yfinance returns target limit of 10: chain stops early. Tavily is NOT called because limit met.
        monkeypatch.delenv("MARKETAUX_API_KEY", raising=False)
        monkeypatch.delenv("FINANCIAL_MODELING_PREP_API_KEY", raising=False)
        monkeypatch.delenv("FMP_API_KEY", raising=False)
        monkeypatch.delenv("NEWS_API_KEY", raising=False)
        monkeypatch.delenv("NEWSAPI_API_KEY", raising=False)
        monkeypatch.delenv("NEWSDATA_API_KEY", raising=False)
        monkeypatch.delenv("THENEWSAPI_API_TOKEN", raising=False)
        monkeypatch.delenv("THENEWSAPI_API_KEY", raising=False)
        monkeypatch.setenv("TAVILY_API_KEY", "tavily_key")

        yf_news = [
            {"title": f"AAPL Article {i}", "url": f"http://yf{i}.com", "source": "yfinance", "published_at": "2026-05-22T12:00:00Z"}
            for i in range(10)
        ]

        with (
            patch("tradingagents.providers.news.get_news", return_value=yf_news) as mock_yf,
            patch("tradingagents.providers.tavily.get_tavily_news") as mock_tavily,
        ):
            router = ProviderRouter()
            result = router.get_news("AAPL", limit=10)

        mock_yf.assert_called_once()
        mock_tavily.assert_not_called()
        assert len(result) == 10

    def test_marketaux_meets_limit_early_termination(self, monkeypatch):
        # 3. Marketaux configured and returns limit of 10: chain stops immediately (early termination), no other provider invoked.
        monkeypatch.setenv("MARKETAUX_API_KEY", "marketaux_key")
        monkeypatch.setenv("FINANCIAL_MODELING_PREP_API_KEY", "fmp_key")
        monkeypatch.setenv("NEWS_API_KEY", "newsapi_key")
        monkeypatch.setenv("NEWSDATA_API_KEY", "newsdata_key")
        monkeypatch.setenv("THENEWSAPI_API_TOKEN", "thenewsapi_key")
        monkeypatch.setenv("TAVILY_API_KEY", "tavily_key")

        marketaux_news = [
            {"title": f"AAPL Marketaux {i}", "url": f"http://ma{i}.com", "source": "marketaux", "published_at": "2026-05-22T12:00:00Z"}
            for i in range(10)
        ]

        with (
            patch("tradingagents.providers.marketaux.get_marketaux_news", return_value=marketaux_news) as mock_ma,
            patch("tradingagents.providers.fmp.get_fmp_news") as mock_fmp,
            patch("tradingagents.providers.newsapi.get_newsapi_articles") as mock_newsapi,
            patch("tradingagents.providers.newsdata.get_newsdata_articles") as mock_newsdata,
            patch("tradingagents.providers.thenewsapi.get_thenewsapi_articles") as mock_thenewsapi,
            patch("tradingagents.providers.news.get_news") as mock_yf,
            patch("tradingagents.providers.tavily.get_tavily_news") as mock_tavily,
        ):
            router = ProviderRouter()
            result = router.get_news("AAPL", limit=10)

        mock_ma.assert_called_once()
        mock_fmp.assert_not_called()
        mock_newsapi.assert_not_called()
        mock_newsdata.assert_not_called()
        mock_thenewsapi.assert_not_called()
        mock_yf.assert_not_called()
        mock_tavily.assert_not_called()
        assert len(result) == 10

    def test_fmp_meets_limit_early_termination(self, monkeypatch):
        # 4. FMP configured and returns limit of 10: chain stops immediately, no yfinance or Tavily called.
        monkeypatch.delenv("MARKETAUX_API_KEY", raising=False)
        monkeypatch.setenv("FINANCIAL_MODELING_PREP_API_KEY", "fmp_key")
        monkeypatch.setenv("NEWS_API_KEY", "newsapi_key")
        monkeypatch.setenv("NEWSDATA_API_KEY", "newsdata_key")
        monkeypatch.setenv("THENEWSAPI_API_TOKEN", "thenewsapi_key")
        monkeypatch.setenv("TAVILY_API_KEY", "tavily_key")

        fmp_news = [
            {"title": f"AAPL FMP {i}", "url": f"http://fmp{i}.com", "source": "fmp", "published_at": "2026-05-22T12:00:00Z"}
            for i in range(10)
        ]

        with (
            patch("tradingagents.providers.fmp.get_fmp_news", return_value=fmp_news) as mock_fmp,
            patch("tradingagents.providers.newsapi.get_newsapi_articles") as mock_newsapi,
            patch("tradingagents.providers.newsdata.get_newsdata_articles") as mock_newsdata,
            patch("tradingagents.providers.thenewsapi.get_thenewsapi_articles") as mock_thenewsapi,
            patch("tradingagents.providers.news.get_news") as mock_yf,
            patch("tradingagents.providers.tavily.get_tavily_news") as mock_tavily,
        ):
            router = ProviderRouter()
            result = router.get_news("AAPL", limit=10)

        mock_fmp.assert_called_once()
        mock_newsapi.assert_not_called()
        mock_newsdata.assert_not_called()
        mock_thenewsapi.assert_not_called()
        mock_yf.assert_not_called()
        mock_tavily.assert_not_called()
        assert len(result) == 10

    def test_newsapi_newsdata_fail_fallback_to_yfinance(self, monkeypatch):
        # 5. NewsAPI and NewsData configured but fail (raise exceptions): yfinance news is tried and succeeds, diagnostics list the failures of NewsAPI/NewsData.
        monkeypatch.delenv("MARKETAUX_API_KEY", raising=False)
        monkeypatch.delenv("FINANCIAL_MODELING_PREP_API_KEY", raising=False)
        monkeypatch.delenv("FMP_API_KEY", raising=False)
        monkeypatch.setenv("NEWS_API_KEY", "newsapi_key")
        monkeypatch.setenv("NEWSDATA_API_KEY", "newsdata_key")
        monkeypatch.delenv("THENEWSAPI_API_TOKEN", raising=False)
        monkeypatch.delenv("TAVILY_API_KEY", raising=False)

        yf_news = [
            {"title": "AAPL YFinance Successful", "url": "http://yf_success.com", "source": "yfinance", "published_at": "2026-05-22T12:00:00Z"}
        ]

        with (
            patch("tradingagents.providers.newsapi.get_newsapi_articles", side_effect=ValueError("NewsAPI down")) as mock_newsapi,
            patch("tradingagents.providers.newsdata.get_newsdata_articles", side_effect=RuntimeError("NewsData error")) as mock_newsdata,
            patch("tradingagents.providers.news.get_news", return_value=yf_news) as mock_yf,
        ):
            router = ProviderRouter()
            result = router.get_news("AAPL", limit=10)

        mock_newsapi.assert_called_once()
        mock_newsdata.assert_called_once()
        mock_yf.assert_called_once()
        assert len(result) == 1
        assert result[0]["title"] == "AAPL YFinance Successful"

        # Check diagnostics list the failures
        diags = getattr(result, "diagnostics", [])
        newsapi_diag = next(d for d in diags if d["provider"] == "newsapi")
        newsdata_diag = next(d for d in diags if d["provider"] == "newsdata")
        assert newsapi_diag["provider_attempted"] is True
        assert "ValueError: NewsAPI down" in newsapi_diag["failure_reason"]
        assert newsdata_diag["provider_attempted"] is True
        assert "RuntimeError: NewsData error" in newsdata_diag["failure_reason"]

    def test_tavily_quote_page_classification_reference_only(self):
        # 6. Tavily query results containing quote pages are classified as "reference", get is_news_catalyst=False, relevance_score=0 (due to quote page penalties).
        # 8. Verify that Tavily quote pages have source_category="reference", is_reference_only=True, and is_news_catalyst=False.
        quote_item = {
            "title": "Apple Inc. (AAPL) Stock Price, Quote & News - Google Finance",
            "url": "https://finance.yahoo.com/quote/AAPL",
            "source": "tavily",
            "provider": "tavily",
            "snippet": "Get the latest Apple Inc. (AAPL) real-time quote, stock price, news and other financial information.",
            "published_at": "2026-05-22T12:00:00Z"
        }

        classification = classify_source_item(quote_item, ticker="AAPL", company_name="Apple Inc.")
        assert classification["source_category"] == "reference"
        assert classification["is_news_catalyst"] is False
        assert classification["is_reference_only"] is True
        assert classification["relevance_score"] == 0

    def test_stock_service_returns_diagnostics(self, monkeypatch):
        # 7. StockService.get_news returns the "diagnostics" list in its response dictionary.
        monkeypatch.delenv("MARKETAUX_API_KEY", raising=False)
        monkeypatch.delenv("FINANCIAL_MODELING_PREP_API_KEY", raising=False)
        monkeypatch.delenv("NEWS_API_KEY", raising=False)
        monkeypatch.delenv("NEWSDATA_API_KEY", raising=False)
        monkeypatch.delenv("THENEWSAPI_API_TOKEN", raising=False)
        monkeypatch.delenv("TAVILY_API_KEY", raising=False)

        yf_news = [
            {"title": "AAPL Article", "url": "http://example.com/aapl", "source": "yfinance", "published_at": "2026-05-22T12:00:00Z"}
        ]

        with patch("tradingagents.providers.news.get_news", return_value=yf_news):
            response = StockService().get_news("AAPL", limit=5)

        assert "diagnostics" in response
        assert isinstance(response["diagnostics"], list)
        assert len(response["diagnostics"]) > 0
        assert any(d["provider"] == "yfinance" for d in response["diagnostics"])
