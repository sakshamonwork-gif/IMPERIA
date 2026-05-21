"""Compare route.

POST /api/compare
"""

from __future__ import annotations

from fastapi import APIRouter

from tradingagents.api.models import CompareRequest
from tradingagents.services.compare_service import CompareService

router = APIRouter(prefix="/api/compare", tags=["compare"])
_COMPARE_SVC = CompareService()


@router.post("")
async def compare_tickers(request: CompareRequest):
    return _COMPARE_SVC.compare(tickers=request.tickers, question=request.question)
