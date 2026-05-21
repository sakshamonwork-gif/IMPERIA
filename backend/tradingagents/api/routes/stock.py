"""Per-ticker stock data routes.

GET /api/stock/{ticker}/summary
GET /api/stock/{ticker}/chart
GET /api/stock/{ticker}/news
GET /api/stock/{ticker}/fundamentals
GET /api/stock/{ticker}/sentiment
GET /api/stock/{ticker}/earnings
GET /api/stock/{ticker}/filings
"""

from __future__ import annotations

from fastapi import APIRouter, Query

from tradingagents.services.stock_service import StockService

router = APIRouter(prefix="/api/stock", tags=["stock"])
_STOCK_SVC = StockService()


@router.get("/{ticker}/summary")
async def stock_summary(ticker: str):
    return _STOCK_SVC.get_summary(ticker)


@router.get("/{ticker}/chart")
async def stock_chart(ticker: str, window: str = Query(default="1mo")):
    return _STOCK_SVC.get_chart(ticker, window=window)


@router.get("/{ticker}/news")
async def stock_news(ticker: str, limit: int = Query(default=10, ge=1, le=50)):
    return _STOCK_SVC.get_news(ticker, limit=limit)


@router.get("/{ticker}/fundamentals")
async def stock_fundamentals(ticker: str):
    return _STOCK_SVC.get_fundamentals(ticker)


@router.get("/{ticker}/sentiment")
async def stock_sentiment(ticker: str):
    return _STOCK_SVC.get_sentiment(ticker)


@router.get("/{ticker}/earnings")
async def stock_earnings(ticker: str):
    return _STOCK_SVC.get_earnings(ticker)


@router.get("/{ticker}/filings")
async def stock_filings(ticker: str, limit: int = Query(default=5, ge=1, le=20)):
    return _STOCK_SVC.get_filings(ticker, limit=limit)
