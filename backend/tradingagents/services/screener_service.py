"""ScreenerService -- natural language stock screener (stub).

POST /api/screener/nl

Phase 4: Returns a stub result with metadata.
Phase 5: Will implement full NL -> filter -> ranked list pipeline.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# Stub results for well-known screener queries
_STUB_SCREENER_RESPONSES: dict[str, list[dict[str, Any]]] = {
    "high growth tech": [
        {"ticker": "NVDA", "name": "NVIDIA Corporation", "reason": "Strong GPU/AI revenue growth"},
        {"ticker": "MSFT", "name": "Microsoft Corporation", "reason": "Cloud and AI segment growth"},
    ],
    "dividend": [
        {"ticker": "JNJ", "name": "Johnson & Johnson", "reason": "Consistent dividend history"},
        {"ticker": "KO", "name": "Coca-Cola Company", "reason": "Dividend aristocrat"},
    ],
}


class ScreenerService:
    """Natural language stock screener -- stub in Phase 4."""

    def screen(self, query: str, max_results: int = 10) -> dict[str, Any]:
        """Run a natural language screener query.

        Args:
            query: Natural language screener query (e.g. "high growth tech stocks with low debt").
            max_results: Maximum number of results to return.

        Returns:
            Dict with results list, metadata, and not_investment_advice=True.
        """
        query_lower = query.lower()

        # Check stub responses
        results: list[dict[str, Any]] = []
        for key, stub_results in _STUB_SCREENER_RESPONSES.items():
            if key in query_lower:
                results = stub_results[:max_results]
                break

        return {
            "query": query,
            "results": results,
            "count": len(results),
            "max_results": max_results,
            "not_investment_advice": True,
            "phase_note": (
                "Natural language screening is a Phase 5 feature. "
                "Current results are illustrative stubs only."
            ),
            "warnings": ["screener_stub: Results are not based on live screening logic."],
        }
