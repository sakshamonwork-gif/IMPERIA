"""Insider and institutional holdings provider stub (Phase 2 scaffold).

Full Form 4 and 13-F implementation deferred to Phase 3.
"""

from __future__ import annotations

from typing import Any


def get_insider_activity(ticker: str) -> dict[str, Any]:
    """Return recent insider transactions. Returns demo stubs in demo mode."""
    from tradingagents.providers.demo.provider import (
        is_demo_mode,
        DEMO_SOURCE,
        DEMO_WARNING,
    )

    symbol = ticker.upper().strip()

    if is_demo_mode():
        return {
            "ticker": symbol,
            "transactions": [
                {
                    "insider": "Demo Executive",
                    "role": "CEO",
                    "transaction_type": "Buy",
                    "shares": 10_000,
                    "price": 200.00,
                    "date": "2025-04-15",
                    "source": DEMO_SOURCE,
                }
            ],
            "source": DEMO_SOURCE,
            "warnings": [DEMO_WARNING],
        }

    return {
        "ticker": symbol,
        "transactions": [],
        "source": "unavailable",
        "warnings": ["Insider activity data unavailable."],
    }


def get_institutional_holders(ticker: str) -> dict[str, Any]:
    """Return top institutional holders. Returns demo stubs in demo mode."""
    from tradingagents.providers.demo.provider import (
        is_demo_mode,
        DEMO_SOURCE,
        DEMO_WARNING,
    )

    symbol = ticker.upper().strip()

    if is_demo_mode():
        return {
            "ticker": symbol,
            "holders": [
                {"name": "Vanguard Group", "shares_pct": 8.1},
                {"name": "BlackRock Inc.", "shares_pct": 7.3},
                {"name": "State Street Corp", "shares_pct": 4.2},
            ],
            "source": DEMO_SOURCE,
            "warnings": [DEMO_WARNING],
        }

    return {
        "ticker": symbol,
        "holders": [],
        "source": "unavailable",
        "warnings": ["Institutional holder data unavailable."],
    }
