"""Financial fundamentals provider with demo fallback.

Primary source: yfinance (no key required)
Demo mode: deterministic sample data
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


def get_fundamentals(ticker: str) -> dict[str, Any]:
    """Return basic fundamentals using FinancialStatementService."""
    from tradingagents.services.financial_statement_service import FinancialStatementService

    symbol = ticker.upper().strip()
    service = FinancialStatementService()
    try:
        snapshot = service.get_financial_snapshot(symbol)
        # Flatten latest_metrics for backward compatibility
        if "latest_metrics" in snapshot:
            for k, val in snapshot["latest_metrics"].items():
                if isinstance(val, dict) and "value" in val:
                    snapshot[k] = val["value"]
        snapshot["source"] = "multi-provider"
        return snapshot
    except Exception as exc:
        logger.debug("FinancialStatementService get_financial_snapshot failed for %s: %s", symbol, exc)
        return {
            "ticker": symbol,
            "company_name": f"{symbol} Corporation",
            "currency": "USD",
            "statements": {},
            "latest_metrics": {},
            "warnings": [f"snapshot_failed: {str(exc)}"],
            "data_quality": {"overall": "insufficient", "providers_used": [], "missing_fields": [], "warnings": [], "audit_notes": []},
            "not_investment_advice": True,
            "source": "failed",
        }

