"""MarketService -- market-wide summary endpoint.

GET /api/market/summary
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


class MarketService:
    """Returns macro and market-wide summary data."""

    def get_summary(self) -> dict[str, Any]:
        """Return macro indicators and broad market context."""
        result: dict[str, Any] = {
            "not_investment_advice": True,
            "macro": {},
            "warnings": [],
        }
        try:
            from tradingagents.providers.macro import get_macro_context
            macro = get_macro_context()
            result["macro"] = {k: v for k, v in macro.items() if k not in {"warnings", "citations"}}
            result["warnings"].extend(macro.get("warnings", []))
        except Exception as exc:
            logger.debug("market_summary_macro_failed error=%s", exc)
            result["warnings"].append(f"macro_unavailable: {type(exc).__name__}")
        return result
