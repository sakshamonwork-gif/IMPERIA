"""Shared helpers for all specialized research agents.

All agents receive a normalized bundle dict and a cumulative upstream dict.
These helpers keep agents concise and consistent.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

# Map caller-friendly group names to bundle citation source_type values.
_GROUP_TO_SOURCE_TYPE: dict[str, str] = {
    "news": "news",
    "market_data": "market",
    "market": "market",
    "profile": "profile",
    "fundamentals": "fundamentals",
    "macro": "macro",
    "sec_filing": "sec_filing",
    "filings": "sec_filing",
    "earnings": "earnings",
    "sentiment": "sentiment",
    "insider": "insider",
}


def citation_ids(bundle: dict[str, Any], *groups: str) -> list[str]:
    """Return citation ID strings from bundle, optionally filtered by source group.

    Args:
        bundle: Normalized agent bundle dict.
        *groups: Optional source group names to filter by (e.g., "news", "market_data").
                 If no groups given, returns all citation IDs.

    Returns:
        Ordered list of non-empty citation ID strings.
    """
    citations: list[dict[str, Any]] = bundle.get("citations", [])
    if not groups:
        return [
            c.get("id") or c.get("citation_id", "")
            for c in citations
            if c.get("id") or c.get("citation_id")
        ]
    target_types = {_GROUP_TO_SOURCE_TYPE.get(g, g) for g in groups}
    return [
        c.get("id") or c.get("citation_id", "")
        for c in citations
        if (c.get("id") or c.get("citation_id")) and c.get("source_type") in target_types
    ]


def output(
    *,
    agent_name: str,
    bundle: dict[str, Any],
    task: str,
    summary: str,
    key_findings: list[str] | None = None,
    positive: list[str] | None = None,
    negative: list[str] | None = None,
    uncertainties: list[str] | None = None,
    citations: list[str] | None = None,
    warnings: list[str] | None = None,
    confidence: int = 60,
    **custom: Any,
) -> dict[str, Any]:
    """Build a structured agent output dict.

    The returned dict always includes not_investment_advice=True and
    a generated_at timestamp. Custom kwargs are merged in at the top
    level so agents can add domain-specific fields.
    """
    return {
        "agent_name": agent_name,
        "ticker": bundle.get("ticker", ""),
        "company_name": bundle.get("company_name", ""),
        "task": task,
        "summary": summary,
        "key_findings": key_findings or [],
        "positive_signals": positive or [],
        "negative_signals": negative or [],
        "uncertainties": uncertainties or [],
        "citations": citations or [],
        "warnings": warnings or [],
        "confidence_score": max(0, min(100, confidence)),
        "not_investment_advice": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        **custom,
    }
