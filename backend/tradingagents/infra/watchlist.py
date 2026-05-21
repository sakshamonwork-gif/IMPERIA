"""In-memory watchlist storage.

Watchlist stores ticker symbols only.

Watchlist rules:
  - Ticker only (uppercase)
  - No holdings, no cost basis, no allocation, no portfolio advice
  - No brokerage account linking
  - No trade execution

Phase 4: in-memory (process-lifetime).
Phase 5: SQLite persistence via infra/db/watchlist.py.
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone

# Process-level watchlist store: ticker -> added_at ISO string
_WATCHLIST: dict[str, str] = {}
_LOCK = threading.Lock()


def add_ticker(ticker: str) -> dict:
    """Add a ticker to the watchlist.

    Returns the watchlist entry dict.
    """
    ticker = ticker.upper().strip()
    if not ticker or len(ticker) > 10:
        raise ValueError(f"Invalid ticker: {ticker!r}")
    added_at = datetime.now(timezone.utc).isoformat()
    with _LOCK:
        if ticker not in _WATCHLIST:
            _WATCHLIST[ticker] = added_at
    return {"ticker": ticker, "added_at": _WATCHLIST[ticker]}


def remove_ticker(ticker: str) -> bool:
    """Remove a ticker from the watchlist. Returns True if it was present."""
    ticker = ticker.upper().strip()
    with _LOCK:
        if ticker in _WATCHLIST:
            del _WATCHLIST[ticker]
            return True
        return False


def get_watchlist() -> list[dict]:
    """Return all watchlist entries as a list of dicts."""
    with _LOCK:
        return [{"ticker": t, "added_at": added_at} for t, added_at in sorted(_WATCHLIST.items())]


def clear_watchlist() -> None:
    """Remove all entries (used in tests)."""
    with _LOCK:
        _WATCHLIST.clear()
