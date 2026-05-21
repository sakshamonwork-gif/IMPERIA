"""SEC filings provider stub (Phase 2 scaffold).

Full EDGAR/Form4/13-F implementation is deferred to Phase 3.
Returns demo stubs or graceful empty results.
"""

from __future__ import annotations

from typing import Any


def get_recent_filings(ticker: str, *, limit: int = 5) -> list[dict[str, Any]]:
    """Return recent SEC filings. Returns demo stubs in demo mode."""
    from tradingagents.providers.demo.provider import is_demo_mode, DEMO_SOURCE, DEMO_WARNING

    symbol = ticker.upper().strip()

    if is_demo_mode():
        return [
            {
                "ticker": symbol,
                "form_type": "10-K",
                "filed_at": "2025-02-15",
                "description": "Annual report on Form 10-K (demo fixture)",
                "url": f"https://example.com/imperia-demo/filings/{symbol}/10k",
                "source": DEMO_SOURCE,
                "warnings": [DEMO_WARNING],
            },
            {
                "ticker": symbol,
                "form_type": "10-Q",
                "filed_at": "2025-05-01",
                "description": "Quarterly report on Form 10-Q (demo fixture)",
                "url": f"https://example.com/imperia-demo/filings/{symbol}/10q",
                "source": DEMO_SOURCE,
                "warnings": [DEMO_WARNING],
            },
        ]

    return []
