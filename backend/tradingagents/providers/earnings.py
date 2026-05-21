"""Earnings provider stub (Phase 2 scaffold).

Full earnings history and calendar implementation deferred to Phase 3.
"""

from __future__ import annotations

from typing import Any


def get_earnings_history(ticker: str, *, quarters: int = 4) -> list[dict[str, Any]]:
    """Return recent earnings history. Returns demo stubs in demo mode."""
    from tradingagents.providers.demo.provider import (
        is_demo_mode,
        get_demo_fundamentals,
        DEMO_SOURCE,
        DEMO_WARNING,
        _idx,
    )

    symbol = ticker.upper().strip()

    if is_demo_mode():
        idx = _idx(symbol)
        demo_eps = round(2.50 + idx * 0.05, 2)
        return [
            {
                "ticker": symbol,
                "quarter": f"Q{4 - i} 2024",
                "eps_actual": round(demo_eps + i * 0.08, 2),
                "eps_estimate": round(demo_eps + i * 0.05, 2),
                "revenue_actual": round(90_000_000_000 + idx * 1_000_000_000, 0),
                "source": DEMO_SOURCE,
                "warnings": [DEMO_WARNING],
            }
            for i in range(min(quarters, 4))
        ]

    return []
