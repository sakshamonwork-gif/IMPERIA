"""Watchlist routes -- ticker-only, no portfolio features.

GET    /api/watchlist
POST   /api/watchlist
DELETE /api/watchlist/{ticker}

Watchlist stores ticker symbols only.
No holdings, cost basis, allocation, or portfolio advice.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from tradingagents.api.models import WatchlistAddRequest
from tradingagents.infra.watchlist import add_ticker, get_watchlist, remove_ticker

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


@router.get("")
async def list_watchlist():
    """Return all tickers in the watchlist."""
    return {
        "watchlist": get_watchlist(),
        "count": len(get_watchlist()),
        "note": "Watchlist is ticker-only. No portfolio, holdings, or allocation data.",
    }


@router.post("")
async def add_to_watchlist(request: WatchlistAddRequest):
    """Add a ticker to the watchlist."""
    try:
        entry = add_ticker(request.ticker)
        return {"added": entry, "message": f"{entry['ticker']} added to watchlist."}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/{ticker}")
async def remove_from_watchlist(ticker: str):
    """Remove a ticker from the watchlist."""
    removed = remove_ticker(ticker)
    if not removed:
        raise HTTPException(
            status_code=404,
            detail=f"{ticker.upper()} is not in the watchlist.",
        )
    return {"removed": ticker.upper(), "message": f"{ticker.upper()} removed from watchlist."}
