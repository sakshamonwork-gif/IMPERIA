"""Tests for StockService chart response contract."""

from __future__ import annotations


def test_get_chart_returns_top_level_points(monkeypatch):
    from tradingagents.providers import market_data
    from tradingagents.services.stock_service import StockService

    rows = [
        {"date": "2026-05-20", "close": 101.5, "volume": 1_000},
        {"Date": "2026-05-21", "Close": 103.25, "Volume": 2_000},
    ]
    monkeypatch.setattr(market_data, "get_price_history", lambda ticker, days=30: rows)

    result = StockService().get_chart("nvda", window="3mo")

    assert result["ticker"] == "NVDA"
    assert result["window"] == "3mo"
    assert result["points"] == [
        {"date": "2026-05-20", "close": 101.5, "volume": 1_000},
        {"date": "2026-05-21", "close": 103.25, "volume": 2_000},
    ]
    assert result["chart"]["data"]["rows"]
    assert result["not_investment_advice"] is True


def test_get_chart_returns_empty_points_when_history_empty(monkeypatch):
    from tradingagents.providers import market_data
    from tradingagents.services.stock_service import StockService

    monkeypatch.setattr(market_data, "get_price_history", lambda ticker, days=30: [])

    result = StockService().get_chart("aapl", window="1mo")

    assert result["points"] == []
    assert result["chart"]["metadata"]["empty"] is True
