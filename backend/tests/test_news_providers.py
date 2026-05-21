"""Tests for news provider adapters: NewsAPI, NewsData, TheNewsAPI, Tavily.

All HTTP calls are mocked -- no real API calls.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")


class TestNewsApiProvider:
    def test_returns_empty_when_key_not_configured(self, monkeypatch):
        monkeypatch.delenv("NEWS_API_KEY", raising=False)
        monkeypatch.delenv("NEWSAPI_API_KEY", raising=False)

        from tradingagents.providers.newsapi import get_newsapi_articles

        result = get_newsapi_articles("AAPL")
        assert result == []

    def test_returns_empty_on_non_ok_status(self, monkeypatch):
        monkeypatch.setenv("NEWS_API_KEY", "newsapi_test_12345678")

        with patch("tradingagents.infra.http.safe_get_json", return_value={"status": "error", "message": "API key invalid"}):
            from tradingagents.providers.newsapi import get_newsapi_articles

            result = get_newsapi_articles("AAPL")
        assert result == []

    def test_returns_articles_on_success(self, monkeypatch):
        monkeypatch.setenv("NEWS_API_KEY", "newsapi_test_12345678")

        mock_data = {
            "status": "ok",
            "totalResults": 2,
            "articles": [
                {
                    "title": "Apple Reports Strong Q4",
                    "description": "Apple Inc. beat estimates...",
                    "url": "https://example.com/apple-q4",
                    "publishedAt": "2025-11-01T14:00:00Z",
                    "source": {"id": "reuters", "name": "Reuters"},
                },
                {
                    "title": "Apple Launches New Product",
                    "description": "The latest iPhone...",
                    "url": "https://example.com/apple-iphone",
                    "publishedAt": "2025-10-31T10:00:00Z",
                    "source": {"id": "bloomberg", "name": "Bloomberg"},
                },
            ],
        }

        with patch("tradingagents.infra.http.safe_get_json", return_value=mock_data):
            from tradingagents.providers.newsapi import get_newsapi_articles

            result = get_newsapi_articles("AAPL", limit=5)

        assert len(result) == 2
        assert result[0]["title"] == "Apple Reports Strong Q4"
        assert result[0]["source"] == "Reuters"
        assert result[0]["provider"] == "newsapi"

    def test_respects_limit(self, monkeypatch):
        monkeypatch.setenv("NEWS_API_KEY", "newsapi_test_12345678")

        mock_data = {
            "status": "ok",
            "articles": [{"title": f"Article {i}", "url": f"http://example.com/{i}", "source": {"name": "test"}} for i in range(20)],
        }
        with patch("tradingagents.infra.http.safe_get_json", return_value=mock_data):
            from tradingagents.providers.newsapi import get_newsapi_articles

            result = get_newsapi_articles("TSLA", limit=3)
        assert len(result) <= 3


class TestNewsDataProvider:
    def test_returns_empty_when_key_not_configured(self, monkeypatch):
        monkeypatch.delenv("NEWSDATA_API_KEY", raising=False)

        from tradingagents.providers.newsdata import get_newsdata_articles

        result = get_newsdata_articles("AAPL")
        assert result == []

    def test_returns_articles_on_success(self, monkeypatch):
        monkeypatch.setenv("NEWSDATA_API_KEY", "newsdata_test_12345678")

        mock_data = {
            "status": "success",
            "totalResults": 1,
            "results": [{
                "title": "NVIDIA AI Chips in Demand",
                "description": "NVIDIA sees strong demand...",
                "link": "https://example.com/nvda-chips",
                "pubDate": "2025-11-01 12:00:00",
                "source_id": "techcrunch",
            }],
        }

        with patch("tradingagents.infra.http.safe_get_json", return_value=mock_data):
            from tradingagents.providers.newsdata import get_newsdata_articles

            result = get_newsdata_articles("NVDA")

        assert len(result) == 1
        assert result[0]["provider"] == "newsdata"
        assert result[0]["url"] == "https://example.com/nvda-chips"


class TestTheNewsApiProvider:
    def test_returns_empty_when_token_not_configured(self, monkeypatch):
        monkeypatch.delenv("THENEWSAPI_API_TOKEN", raising=False)

        from tradingagents.providers.thenewsapi import get_thenewsapi_articles

        result = get_thenewsapi_articles("AAPL")
        assert result == []

    def test_returns_articles_on_success(self, monkeypatch):
        monkeypatch.setenv("THENEWSAPI_API_TOKEN", "tna_test_token_12345678")

        mock_data = {
            "data": [{
                "title": "Tesla Sales Beat Estimates",
                "description": "Tesla reported...",
                "url": "https://example.com/tesla",
                "published_at": "2025-11-01T09:00:00Z",
                "source": "cnbc",
            }],
        }

        with patch("tradingagents.infra.http.safe_get_json", return_value=mock_data):
            from tradingagents.providers.thenewsapi import get_thenewsapi_articles

            result = get_thenewsapi_articles("TSLA")

        assert len(result) == 1
        assert result[0]["provider"] == "thenewsapi"


class TestTavilyProvider:
    def test_search_returns_empty_when_key_not_configured(self, monkeypatch):
        monkeypatch.delenv("TAVILY_API_KEY", raising=False)

        from tradingagents.providers.tavily import search_tavily

        result = search_tavily("NVDA stock news")
        assert result == []

    def test_search_returns_results_on_success(self, monkeypatch):
        monkeypatch.setenv("TAVILY_API_KEY", "tvly_test_key_12345678")

        mock_response_data = {
            "results": [
                {
                    "title": "NVIDIA Q3 Earnings Beat",
                    "content": "NVIDIA reported strong Q3 results...",
                    "url": "https://example.com/nvda-earnings",
                    "score": 0.95,
                },
            ],
        }

        # Tavily uses POST -- mock requests.post
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = mock_response_data
        mock_resp.raise_for_status.return_value = None

        with patch("requests.post", return_value=mock_resp):
            from tradingagents.providers.tavily import search_tavily

            result = search_tavily("NVDA stock news", max_results=5)

        assert len(result) == 1
        assert result[0]["provider"] == "tavily"
        assert result[0]["score"] == 0.95

    def test_get_tavily_news_constructs_query(self, monkeypatch):
        monkeypatch.setenv("TAVILY_API_KEY", "tvly_test_key_12345678")

        with patch("tradingagents.providers.tavily.search_tavily", return_value=[]) as mock_search:
            from tradingagents.providers.tavily import get_tavily_news

            get_tavily_news("AAPL", limit=3)

        # Verify query contains the ticker
        call_args = mock_search.call_args
        assert "AAPL" in call_args[0][0]
