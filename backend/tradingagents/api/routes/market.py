"""Market-wide routes.

GET /api/market/summary
"""

from __future__ import annotations

from fastapi import APIRouter

from tradingagents.services.market_service import MarketService

router = APIRouter(prefix="/api/market", tags=["market"])
_MARKET_SVC = MarketService()


@router.get("/summary")
async def market_summary():
    return _MARKET_SVC.get_summary()
