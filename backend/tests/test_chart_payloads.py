"""Tests for chart payload builders."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone

import pytest

from tradingagents.schemas.research import ChartPayload
from tradingagents.services.chart_payloads import (
    empty_chart_payload,
    intraday_to_chart_payload,
    price_history_to_chart_payload,
)


class _MockNumpyScalar:
    """Simulates a numpy scalar that has an .item() method."""

    def __init__(self, value):
        self._value = value

    def item(self):
        return self._value


class TestPriceHistoryToChartPayload:
    _ROWS = [
        {"date": "2025-01-01", "open": 200.0, "high": 205.0, "low": 198.0, "close": 203.5, "volume": 50_000_000},
        {"date": "2025-01-02", "open": 203.5, "high": 208.0, "low": 202.0, "close": 207.0, "volume": 45_000_000},
    ]

    def test_returns_chart_payload(self):
        result = price_history_to_chart_payload("AAPL", self._ROWS)
        assert isinstance(result, ChartPayload)

    def test_type_is_price(self):
        result = price_history_to_chart_payload("AAPL", self._ROWS)
        assert result.type == "price"

    def test_ticker_uppercased(self):
        result = price_history_to_chart_payload("aapl", self._ROWS)
        assert result.ticker == "AAPL"

    def test_title_contains_ticker_and_window(self):
        result = price_history_to_chart_payload("NVDA", self._ROWS, window="1wk")
        assert "NVDA" in result.title
        assert "1wk" in result.title

    def test_data_contains_rows(self):
        result = price_history_to_chart_payload("AAPL", self._ROWS)
        assert "rows" in result.data
        assert len(result.data["rows"]) == 2

    def test_metadata_has_count(self):
        result = price_history_to_chart_payload("AAPL", self._ROWS)
        assert result.metadata["count"] == 2

    def test_json_serializable(self):
        result = price_history_to_chart_payload("AAPL", self._ROWS)
        dumped = json.dumps(result.model_dump())
        assert isinstance(dumped, str)

    def test_handles_empty_data(self):
        result = price_history_to_chart_payload("AAPL", [])
        assert result.data["rows"] == []
        assert result.metadata["count"] == 0

    def test_handles_numpy_scalar_values(self):
        rows = [
            {
                "date": "2025-01-01",
                "close": _MockNumpyScalar(203.50),
                "volume": _MockNumpyScalar(50_000_000),
            }
        ]
        result = price_history_to_chart_payload("AAPL", rows)
        dumped = json.dumps(result.model_dump())
        assert "203.5" in dumped or "203.50" in dumped

    def test_handles_datetime_values(self):
        rows = [
            {
                "date": date(2025, 1, 1),
                "close": 200.0,
            }
        ]
        result = price_history_to_chart_payload("AAPL", rows)
        dumped = json.dumps(result.model_dump())
        assert "2025-01-01" in dumped

    def test_handles_datetime_with_time(self):
        rows = [
            {
                "timestamp": datetime(2025, 1, 1, 10, 0, tzinfo=timezone.utc),
                "close": 200.0,
            }
        ]
        result = price_history_to_chart_payload("AAPL", rows)
        dumped = json.dumps(result.model_dump())
        assert "2025" in dumped


class TestIntradayToChartPayload:
    _ROWS = [
        {"time": "09:30", "price": 200.0, "volume": 1_000_000},
        {"time": "09:35", "price": 201.5, "volume": 850_000},
    ]

    def test_returns_chart_payload(self):
        result = intraday_to_chart_payload("MSFT", self._ROWS)
        assert isinstance(result, ChartPayload)

    def test_type_is_intraday(self):
        result = intraday_to_chart_payload("MSFT", self._ROWS)
        assert result.type == "intraday"

    def test_ticker_uppercased(self):
        result = intraday_to_chart_payload("msft", self._ROWS)
        assert result.ticker == "MSFT"

    def test_title_contains_ticker_and_interval(self):
        result = intraday_to_chart_payload("MSFT", self._ROWS, interval="15m")
        assert "MSFT" in result.title
        assert "15m" in result.title

    def test_data_contains_rows_and_interval(self):
        result = intraday_to_chart_payload("MSFT", self._ROWS, interval="5m")
        assert "rows" in result.data
        assert result.data["interval"] == "5m"

    def test_json_serializable(self):
        result = intraday_to_chart_payload("MSFT", self._ROWS)
        dumped = json.dumps(result.model_dump())
        assert isinstance(dumped, str)

    def test_metadata_has_count(self):
        result = intraday_to_chart_payload("MSFT", self._ROWS)
        assert result.metadata["count"] == 2


class TestEmptyChartPayload:
    def test_returns_chart_payload(self):
        result = empty_chart_payload("TSLA")
        assert isinstance(result, ChartPayload)

    def test_type_is_price(self):
        result = empty_chart_payload("TSLA")
        assert result.type == "price"

    def test_ticker_uppercased(self):
        result = empty_chart_payload("tsla")
        assert result.ticker == "TSLA"

    def test_data_is_empty(self):
        result = empty_chart_payload("TSLA")
        assert result.data == {}

    def test_metadata_has_empty_flag(self):
        result = empty_chart_payload("TSLA")
        assert result.metadata.get("empty") is True

    def test_custom_title(self):
        result = empty_chart_payload("TSLA", title="Tesla 5-Day Chart")
        assert result.title == "Tesla 5-Day Chart"

    def test_default_title_contains_ticker(self):
        result = empty_chart_payload("NVDA")
        assert "NVDA" in result.title

    def test_json_serializable(self):
        result = empty_chart_payload("AAPL")
        dumped = json.dumps(result.model_dump())
        assert isinstance(dumped, str)


class TestSafeValueConversion:
    """Ensure _safe_value handles all edge cases correctly."""

    def test_none_passes_through(self):
        result = price_history_to_chart_payload("X", [{"close": None}])
        assert result.data["rows"][0]["close"] is None

    def test_int_passes_through(self):
        result = price_history_to_chart_payload("X", [{"v": 42}])
        assert result.data["rows"][0]["v"] == 42

    def test_float_passes_through(self):
        result = price_history_to_chart_payload("X", [{"price": 3.14}])
        assert result.data["rows"][0]["price"] == 3.14

    def test_string_passes_through(self):
        result = price_history_to_chart_payload("X", [{"label": "foo"}])
        assert result.data["rows"][0]["label"] == "foo"

    def test_numpy_scalar_converted(self):
        rows = [{"v": _MockNumpyScalar(99)}]
        result = price_history_to_chart_payload("X", rows)
        assert result.data["rows"][0]["v"] == 99
        json.dumps(result.model_dump())  # must not raise
