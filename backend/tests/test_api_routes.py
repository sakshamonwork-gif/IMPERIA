"""Tests for FastAPI routes -- valid JSON, status codes, and response shapes."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "none")


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "none")
    import api
    return TestClient(api.app)


class TestHealth:
    def test_health_returns_200(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200

    def test_health_returns_ok(self, client):
        data = resp = client.get("/health").json()
        assert data["status"] == "ok"

    def test_health_research_only(self, client):
        data = client.get("/health").json()
        assert data["research_only"] is True

    def test_health_not_investment_advice(self, client):
        data = client.get("/health").json()
        assert data["not_investment_advice"] is True


class TestChatFastRoute:
    def test_chat_fast_returns_200(self, client):
        resp = client.post("/api/chat", json={
            "question": "What is AAPL price?",
            "ticker": "AAPL",
            "mode": "fast",
        })
        assert resp.status_code == 200

    def test_chat_fast_returns_valid_json(self, client):
        resp = client.post("/api/chat", json={
            "question": "NVDA news",
            "ticker": "NVDA",
            "mode": "fast",
        })
        data = resp.json()
        assert isinstance(data, dict)

    def test_chat_fast_has_not_investment_advice(self, client):
        resp = client.post("/api/chat", json={
            "question": "What is AAPL doing?",
            "ticker": "AAPL",
            "mode": "fast",
        })
        data = resp.json()
        assert data.get("not_investment_advice") is True

    def test_chat_fast_mode_field(self, client):
        resp = client.post("/api/chat", json={
            "question": "AAPL price",
            "ticker": "AAPL",
            "mode": "fast",
        })
        data = resp.json()
        assert data.get("mode") == "fast"

    def test_chat_missing_question_returns_422(self, client):
        resp = client.post("/api/chat", json={"ticker": "AAPL"})
        assert resp.status_code == 422


class TestChatDeepRoute:
    def test_chat_deep_returns_200(self, client):
        resp = client.post("/api/chat", json={
            "question": "Deep research on AAPL",
            "ticker": "AAPL",
            "mode": "deep",
        })
        assert resp.status_code == 200

    def test_chat_deep_has_agent_outputs(self, client):
        resp = client.post("/api/chat", json={
            "question": "Deep research on NVDA",
            "ticker": "NVDA",
            "mode": "deep",
        })
        data = resp.json()
        assert "agent_outputs" in data
        assert isinstance(data["agent_outputs"], dict)

    def test_chat_deep_has_not_investment_advice(self, client):
        resp = client.post("/api/chat", json={
            "question": "Deep research on MSFT",
            "ticker": "MSFT",
            "mode": "deep",
        })
        data = resp.json()
        assert data.get("not_investment_advice") is True

    def test_chat_deep_mode_field(self, client):
        resp = client.post("/api/chat", json={
            "question": "Full report on AAPL",
            "ticker": "AAPL",
            "mode": "deep",
        })
        data = resp.json()
        assert data.get("mode") == "deep"


class TestResearchRoutes:
    def test_create_research_returns_200(self, client):
        resp = client.post("/api/research", json={
            "ticker": "AAPL",
            "question": "Deep research on AAPL",
        })
        assert resp.status_code == 200

    def test_create_research_has_job_id(self, client):
        resp = client.post("/api/research", json={"ticker": "NVDA"})
        data = resp.json()
        assert "job_id" in data

    def test_create_research_has_status(self, client):
        resp = client.post("/api/research", json={"ticker": "AAPL"})
        data = resp.json()
        assert data.get("status") in {"pending", "running", "completed", "failed"}

    def test_get_research_by_id(self, client):
        create_resp = client.post("/api/research", json={"ticker": "AAPL"})
        job_id = create_resp.json()["job_id"]
        get_resp = client.get(f"/api/research/{job_id}")
        assert get_resp.status_code == 200

    def test_get_research_404_for_unknown(self, client):
        resp = client.get("/api/research/nonexistent-id-xyz")
        assert resp.status_code == 404

    def test_get_research_stream_returns_events(self, client):
        create_resp = client.post("/api/research", json={"ticker": "AAPL"})
        job_id = create_resp.json()["job_id"]
        stream_resp = client.get(f"/api/research/{job_id}/stream")
        assert stream_resp.status_code == 200
        data = stream_resp.json()
        assert "events" in data
        assert isinstance(data["events"], list)


class TestStockRoutes:
    def test_stock_summary_returns_200(self, client):
        resp = client.get("/api/stock/AAPL/summary")
        assert resp.status_code == 200

    def test_stock_summary_has_ticker(self, client):
        resp = client.get("/api/stock/NVDA/summary")
        data = resp.json()
        assert data.get("ticker") == "NVDA"

    def test_stock_summary_not_investment_advice(self, client):
        resp = client.get("/api/stock/AAPL/summary")
        data = resp.json()
        assert data.get("not_investment_advice") is True

    def test_stock_chart_returns_200(self, client):
        resp = client.get("/api/stock/AAPL/chart")
        assert resp.status_code == 200

    def test_stock_news_returns_200(self, client):
        resp = client.get("/api/stock/AAPL/news")
        assert resp.status_code == 200

    def test_stock_fundamentals_returns_200(self, client):
        resp = client.get("/api/stock/AAPL/fundamentals")
        assert resp.status_code == 200

    def test_stock_sentiment_returns_200(self, client):
        resp = client.get("/api/stock/AAPL/sentiment")
        assert resp.status_code == 200

    def test_stock_earnings_returns_200(self, client):
        resp = client.get("/api/stock/AAPL/earnings")
        assert resp.status_code == 200

    def test_stock_filings_returns_200(self, client):
        resp = client.get("/api/stock/AAPL/filings")
        assert resp.status_code == 200


class TestMarketRoute:
    def test_market_summary_returns_200(self, client):
        resp = client.get("/api/market/summary")
        assert resp.status_code == 200

    def test_market_summary_not_investment_advice(self, client):
        data = client.get("/api/market/summary").json()
        assert data.get("not_investment_advice") is True


class TestCompareRoute:
    def test_compare_returns_200(self, client):
        resp = client.post("/api/compare", json={"tickers": ["AAPL", "NVDA"]})
        assert resp.status_code == 200

    def test_compare_has_not_investment_advice(self, client):
        resp = client.post("/api/compare", json={"tickers": ["AAPL", "MSFT"]})
        data = resp.json()
        assert data.get("not_investment_advice") is True

    def test_compare_needs_at_least_2_tickers(self, client):
        resp = client.post("/api/compare", json={"tickers": ["AAPL"]})
        assert resp.status_code == 422


class TestScreenerRoute:
    def test_screener_returns_200(self, client):
        resp = client.post("/api/screener/nl", json={"query": "high growth tech stocks"})
        assert resp.status_code == 200

    def test_screener_has_not_investment_advice(self, client):
        resp = client.post("/api/screener/nl", json={"query": "dividend stocks"})
        data = resp.json()
        assert data.get("not_investment_advice") is True
