"""Base types and protocol for IMPERIA data providers.

All providers must:
- Never raise on missing API keys (return warnings instead)
- Return dicts with a "source" key identifying the data origin
- Include a "warnings" list for any degradation signals
"""

from __future__ import annotations

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class DataProvider(Protocol):
    """Minimal protocol all IMPERIA data providers must satisfy."""

    def fetch(self, ticker: str, **kwargs: Any) -> dict[str, Any]:
        """Fetch data for ticker. Must not raise on missing API keys."""
        ...


def provider_unavailable(ticker: str, reason: str) -> dict[str, Any]:
    """Canonical empty result when a provider cannot return data."""
    return {
        "ticker": ticker.upper(),
        "source": "unavailable",
        "warnings": [reason],
    }
