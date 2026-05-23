"""StockService -- per-ticker data endpoints.

Returns structured data for individual stock routes:
  GET /api/stock/{ticker}/summary
  GET /api/stock/{ticker}/chart
  GET /api/stock/{ticker}/news
  GET /api/stock/{ticker}/fundamentals
  GET /api/stock/{ticker}/sentiment
  GET /api/stock/{ticker}/earnings
  GET /api/stock/{ticker}/filings
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


class StockService:
    """Fetches per-ticker structured data using the provider layer."""

    def get_summary(self, ticker: str) -> dict[str, Any]:
        """Quote + profile + basic fundamentals snapshot."""
        ticker = ticker.upper()
        result: dict[str, Any] = {"ticker": ticker, "not_investment_advice": True}
        try:
            from tradingagents.providers.market_data import get_quote, get_profile
            quote = get_quote(ticker)
            profile = get_profile(ticker)
            result["quote"] = {k: v for k, v in quote.items() if k != "warnings"}
            result["profile"] = {k: v for k, v in profile.items() if k != "warnings"}
            result["warnings"] = quote.get("warnings", []) + profile.get("warnings", [])
        except Exception as exc:
            logger.debug("stock_summary_failed ticker=%s error=%s", ticker, exc)
            result["warnings"] = [f"summary_unavailable: {type(exc).__name__}"]
        return result

    # Window string to approximate trading-day count
    _WINDOW_TO_DAYS: dict[str, int] = {
        "1d": 1, "5d": 5, "1w": 7, "1mo": 30, "3m": 90, "3mo": 90,
        "6m": 180, "1y": 365, "2y": 730, "5y": 1825,
    }

    def get_chart(self, ticker: str, window: str = "1mo") -> dict[str, Any]:
        """Price history chart payload."""
        ticker = ticker.upper()
        try:
            from tradingagents.providers.market_data import get_price_history
            from tradingagents.services.chart_payloads import price_history_to_chart_payload, empty_chart_payload
            days = self._WINDOW_TO_DAYS.get(window, 30)
            history = get_price_history(ticker, days=days)
            if history:
                payload = price_history_to_chart_payload(ticker, history, window=window)
            else:
                payload = empty_chart_payload(ticker, window)
            chart = payload.model_dump()
            return {
                "ticker": ticker,
                "window": window,
                "points": _chart_points(chart.get("data", {}).get("rows", [])),
                "chart": chart,
                "warnings": [],
                "not_investment_advice": True,
            }
        except Exception as exc:
            from tradingagents.services.chart_payloads import empty_chart_payload
            logger.debug("stock_chart_failed ticker=%s error=%s", ticker, exc)
            chart = empty_chart_payload(ticker, window).model_dump()
            return {
                "ticker": ticker,
                "window": window,
                "points": [],
                "chart": chart,
                "warnings": [f"chart_unavailable: {type(exc).__name__}"],
                "not_investment_advice": True,
            }

    def get_news(self, ticker: str, limit: int = 10) -> dict[str, Any]:
        """Recent news items."""
        ticker = ticker.upper()
        try:
            from tradingagents.providers.router import get_router
            items = get_router().get_news(ticker, limit=limit)
            return {
                "ticker": ticker,
                "news": list(items),
                "count": len(items),
                "diagnostics": getattr(items, "diagnostics", []),
                "not_investment_advice": True,
            }
        except Exception as exc:
            logger.debug("stock_news_failed ticker=%s error=%s", ticker, exc)
            return {
                "ticker": ticker,
                "news": [],
                "count": 0,
                "diagnostics": [],
                "warnings": [f"news_unavailable: {type(exc).__name__}"],
                "not_investment_advice": True,
            }

    def get_fundamentals(self, ticker: str) -> dict[str, Any]:
        """Full financial metrics."""
        ticker = ticker.upper()
        try:
            from tradingagents.providers.fundamentals import get_fundamentals
            fund = get_fundamentals(ticker)
            return {
                "ticker": ticker,
                "fundamentals": {k: v for k, v in fund.items() if k != "warnings"},
                "warnings": fund.get("warnings", []),
                "not_investment_advice": True,
            }
        except Exception as exc:
            logger.debug("stock_fundamentals_failed ticker=%s error=%s", ticker, exc)
            return {
                "ticker": ticker,
                "fundamentals": {},
                "warnings": [f"fundamentals_unavailable: {type(exc).__name__}"],
                "not_investment_advice": True,
            }

    def get_sentiment(self, ticker: str) -> dict[str, Any]:
        """Sentiment signals."""
        ticker = ticker.upper()
        try:
            from tradingagents.providers.sentiment import get_sentiment
            sent = get_sentiment(ticker)
            return {
                "ticker": ticker,
                "sentiment": {k: v for k, v in sent.items() if k != "warnings"},
                "warnings": sent.get("warnings", []),
                "not_investment_advice": True,
            }
        except Exception as exc:
            logger.debug("stock_sentiment_failed ticker=%s error=%s", ticker, exc)
            return {
                "ticker": ticker,
                "sentiment": {},
                "warnings": [f"sentiment_unavailable: {type(exc).__name__}"],
                "not_investment_advice": True,
            }

    def get_earnings(self, ticker: str) -> dict[str, Any]:
        """Earnings history and next earnings date."""
        ticker = ticker.upper()
        try:
            from tradingagents.providers.earnings import get_earnings_history
            earnings = get_earnings_history(ticker)
            return {
                "ticker": ticker,
                "earnings": {k: v for k, v in earnings.items() if k != "warnings"},
                "warnings": earnings.get("warnings", []),
                "not_investment_advice": True,
            }
        except Exception as exc:
            logger.debug("stock_earnings_failed ticker=%s error=%s", ticker, exc)
            return {
                "ticker": ticker,
                "earnings": {},
                "warnings": [f"earnings_unavailable: {type(exc).__name__}"],
                "not_investment_advice": True,
            }

    def get_filings(self, ticker: str, limit: int = 5) -> dict[str, Any]:
        """Recent SEC filings."""
        ticker = ticker.upper()
        try:
            from tradingagents.providers.filings import get_recent_filings
            filings = get_recent_filings(ticker, limit=limit)
            return {
                "ticker": ticker,
                "filings": filings,
                "count": len(filings),
                "not_investment_advice": True,
            }
        except Exception as exc:
            logger.debug("stock_filings_failed ticker=%s error=%s", ticker, exc)
            return {
                "ticker": ticker,
                "filings": [],
                "count": 0,
                "warnings": [f"filings_unavailable: {type(exc).__name__}"],
                "not_investment_advice": True,
            }


def _chart_points(rows: Any) -> list[dict[str, Any]]:
    """Map provider/chart rows to the frontend's top-level point contract."""
    if not isinstance(rows, list):
        return []
    points: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        date = row.get("date") or row.get("Date") or row.get("timestamp") or row.get("time")
        close = row.get("close") if row.get("close") is not None else row.get("Close")
        volume = row.get("volume") if row.get("volume") is not None else row.get("Volume")
        if date is None or close is None:
            continue
        point: dict[str, Any] = {"date": str(date), "close": close}
        if volume is not None:
            point["volume"] = volume
        points.append(point)
    return points
