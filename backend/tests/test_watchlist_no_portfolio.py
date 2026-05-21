"""Tests for watchlist routes -- ticker-only, no portfolio features.

Watchlist invariants:
  - Stores ticker strings only
  - No holdings, cost basis, allocation, or portfolio advice
  - Adding a ticker returns ticker + added_at
  - Listing returns ticker list only
  - Deleting removes the ticker
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tradingagents.infra.watchlist import clear_watchlist


@pytest.fixture(autouse=True)
def clean_watchlist():
    """Ensure each test starts with an empty watchlist."""
    clear_watchlist()
    yield
    clear_watchlist()


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
    import api
    return TestClient(api.app)


class TestWatchlistBasicOperations:
    def test_get_empty_watchlist(self, client):
        resp = client.get("/api/watchlist")
        assert resp.status_code == 200
        data = resp.json()
        assert data["watchlist"] == []
        assert data["count"] == 0

    def test_add_ticker_returns_200(self, client):
        resp = client.post("/api/watchlist", json={"ticker": "AAPL"})
        assert resp.status_code == 200

    def test_add_ticker_response_has_ticker(self, client):
        resp = client.post("/api/watchlist", json={"ticker": "NVDA"})
        data = resp.json()
        assert data["added"]["ticker"] == "NVDA"

    def test_add_ticker_uppercases(self, client):
        resp = client.post("/api/watchlist", json={"ticker": "aapl"})
        data = resp.json()
        assert data["added"]["ticker"] == "AAPL"

    def test_list_shows_added_ticker(self, client):
        client.post("/api/watchlist", json={"ticker": "AAPL"})
        resp = client.get("/api/watchlist")
        data = resp.json()
        tickers = [e["ticker"] for e in data["watchlist"]]
        assert "AAPL" in tickers

    def test_add_multiple_tickers(self, client):
        for ticker in ["AAPL", "NVDA", "MSFT"]:
            client.post("/api/watchlist", json={"ticker": ticker})
        resp = client.get("/api/watchlist")
        data = resp.json()
        assert data["count"] == 3

    def test_delete_ticker_returns_200(self, client):
        client.post("/api/watchlist", json={"ticker": "AAPL"})
        resp = client.delete("/api/watchlist/AAPL")
        assert resp.status_code == 200

    def test_delete_nonexistent_returns_404(self, client):
        resp = client.delete("/api/watchlist/ZZZZ")
        assert resp.status_code == 404

    def test_delete_removes_ticker(self, client):
        client.post("/api/watchlist", json={"ticker": "AAPL"})
        client.delete("/api/watchlist/AAPL")
        resp = client.get("/api/watchlist")
        tickers = [e["ticker"] for e in resp.json()["watchlist"]]
        assert "AAPL" not in tickers


class TestWatchlistNoPortfolioFields:
    def test_list_response_has_no_holdings_field(self, client):
        data = client.get("/api/watchlist").json()
        assert "holdings" not in data
        assert "holding" not in data

    def test_list_response_has_no_cost_basis(self, client):
        data = client.get("/api/watchlist").json()
        assert "cost_basis" not in data
        assert "cost basis" not in str(data).lower()

    def test_list_response_has_no_allocation(self, client):
        data = client.get("/api/watchlist").json()
        assert "allocation" not in data

    def test_list_response_has_no_portfolio(self, client):
        data = client.get("/api/watchlist").json()
        assert "portfolio" not in data

    def test_add_request_rejects_portfolio_fields(self, client):
        """WatchlistAddRequest extra='forbid' must reject portfolio fields."""
        resp = client.post("/api/watchlist", json={
            "ticker": "AAPL",
            "shares": 100,
            "cost_basis": 150.0,
        })
        assert resp.status_code == 422, "Request with extra fields must be rejected"

    def test_watchlist_entry_has_only_ticker_and_added_at(self, client):
        client.post("/api/watchlist", json={"ticker": "AAPL"})
        data = client.get("/api/watchlist").json()
        entry = data["watchlist"][0]
        allowed_keys = {"ticker", "added_at"}
        extra_keys = set(entry.keys()) - allowed_keys
        assert not extra_keys, f"Watchlist entry has unexpected keys: {extra_keys}"

    def test_add_note_in_response(self, client):
        data = client.get("/api/watchlist").json()
        assert "note" in data
        assert "ticker" in data["note"].lower()


class TestWatchlistModule:
    def test_watchlist_module_has_no_portfolio_functions(self):
        import tradingagents.infra.watchlist as wl_mod
        import ast, inspect
        # Parse and check that no function/method name or parameter mentions portfolio fields
        source = open(wl_mod.__file__).read()
        tree = ast.parse(source)
        func_names = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
        arg_names = [
            arg.arg
            for n in ast.walk(tree)
            if isinstance(n, ast.FunctionDef)
            for arg in n.args.args
        ]
        forbidden = {"holdings", "cost_basis", "allocation", "portfolio"}
        for name in func_names + arg_names:
            assert name not in forbidden, f"Watchlist function/arg '{name}' must not exist"

    def test_add_ticker_returns_ticker_and_added_at_only(self):
        from tradingagents.infra.watchlist import add_ticker
        entry = add_ticker("AAPL")
        assert set(entry.keys()) == {"ticker", "added_at"}
