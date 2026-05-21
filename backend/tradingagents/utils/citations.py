"""Citation creation, deduplication, and validation utilities.

Citation IDs are content-addressed (SHA-256 of source_type+provider+url+title)
so the same evidence item always gets the same citation ID across runs.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from tradingagents.schemas.research import Citation, EvidenceBundle, EvidenceItem


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _stable_id(source_type: str, provider: str, url: str | None, title: str | None) -> str:
    """Return a stable 12-char hex ID from content fields."""
    key = f"{source_type}|{provider}|{url or ''}|{title or ''}"
    return "c_" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


def make_citation(
    source_type: str,
    provider: str,
    *,
    title: str | None = None,
    url: str | None = None,
    ticker: str | None = None,
    snippet: str | None = None,
    published_at: str | None = None,
) -> Citation:
    """Create a citation with a stable, deduplicated ID."""
    return Citation(
        id=_stable_id(source_type, provider, url, title),
        source_type=source_type,
        provider=provider,
        title=title,
        url=url,
        ticker=ticker,
        snippet=snippet,
        published_at=published_at or None,
    )


def deduplicate_citations(citations: list[Citation]) -> list[Citation]:
    """Remove duplicate citations by ID, preserving order."""
    seen: set[str] = set()
    unique: list[Citation] = []
    for c in citations:
        if c.id not in seen:
            seen.add(c.id)
            unique.append(c)
    return unique


def attach_citation_to_evidence(item: EvidenceItem, citation_id: str) -> EvidenceItem:
    """Return a copy of item with the citation_id set."""
    data = item.model_dump()
    data["citation_id"] = citation_id
    return EvidenceItem.model_validate(data)


def validate_citation_ids(bundle: EvidenceBundle) -> list[str]:
    """Return problem descriptions for orphaned citation references.

    Returns an empty list when all evidence citation_id references point
    to citations in the bundle's citations list.
    """
    citation_ids = {c.id for c in bundle.citations}
    problems: list[str] = []
    for item in bundle.evidence:
        if item.citation_id and item.citation_id not in citation_ids:
            problems.append(
                f"EvidenceItem '{item.id}' references unknown citation '{item.citation_id}'"
            )
    return problems
