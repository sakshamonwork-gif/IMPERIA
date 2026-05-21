"""Natural language screener route.

POST /api/screener/nl
"""

from __future__ import annotations

from fastapi import APIRouter

from tradingagents.api.models import ScreenerRequest
from tradingagents.services.screener_service import ScreenerService

router = APIRouter(prefix="/api/screener", tags=["screener"])
_SCREENER_SVC = ScreenerService()


@router.post("/nl")
async def screener_nl(request: ScreenerRequest):
    return _SCREENER_SVC.screen(query=request.query, max_results=request.max_results)
