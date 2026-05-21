"""Research Factors Agent.

Reads all upstream agent outputs and identifies which factors most need
further research or source verification. Always deterministic.
"""

from __future__ import annotations

from typing import Any

from ..shared import citation_ids, output


def run(bundle: dict[str, Any], upstream: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    upstream = upstream or {}
    all_cit_ids = citation_ids(bundle)
    # Collect which agents produced low-confidence or warned results
    low_confidence_agents: list[str] = []
    warning_agents: list[str] = []
    uncovered_areas: list[str] = []
    verify_next: list[str] = []
    for agent_id, result in upstream.items():
        agent_name = result.get("agent_name", agent_id)
        conf = result.get("confidence_score", 0)
        warns = result.get("warnings", [])
        if conf < 30:
            low_confidence_agents.append(agent_name)
        if warns:
            warning_agents.append(agent_name)
    # Identify which major evidence categories are missing
    evidence_present = {item.get("source_type", "") for item in bundle.get("evidence_items", [])}
    source_types_in_citations = {c.get("source_type", "") for c in bundle.get("citations", [])}
    all_present = evidence_present | source_types_in_citations
    if "macro" not in all_present:
        uncovered_areas.append("Macro economic context")
    if "sec_filing" not in all_present:
        uncovered_areas.append("SEC filings and regulatory disclosures")
    if "earnings" not in all_present:
        uncovered_areas.append("Earnings history and guidance")
    if "insider" not in all_present:
        uncovered_areas.append("Insider and institutional transactions")
    if "sentiment" not in all_present:
        uncovered_areas.append("Market sentiment signals")
    # Build prioritized verification checklist
    if low_confidence_agents:
        verify_next.append(f"Verify inputs for low-confidence agents: {', '.join(low_confidence_agents[:3])}.")
    if warning_agents:
        verify_next.append(f"Investigate warnings from: {', '.join(warning_agents[:3])}.")
    if uncovered_areas:
        verify_next.append(f"Obtain missing data for: {', '.join(uncovered_areas[:3])}.")
    verify_next.extend([
        "Cross-check cited sources for publication dates and reliability.",
        "Verify earnings estimates against official SEC filings.",
        "Confirm macro data currency with FRED release calendar.",
    ])
    findings = [
        f"Low-confidence results from {len(low_confidence_agents)} agent(s)." if low_confidence_agents else "All agents reported reasonable confidence.",
        f"Warnings present from {len(warning_agents)} agent(s)." if warning_agents else "No agent-level warnings.",
        f"{len(all_cit_ids)} total citations collected across all evidence.",
    ]
    summary = (
        f"{len(upstream)} agents ran; {len(low_confidence_agents)} low-confidence, "
        f"{len(warning_agents)} with warnings. {len(uncovered_areas)} evidence gaps identified."
    )
    return output(
        agent_name="Research Factors Analyst",
        bundle=bundle,
        task="research_factors_analysis",
        summary=summary,
        key_findings=findings,
        positive=[f"{len(all_cit_ids)} citations collected for source verification."] if all_cit_ids else [],
        negative=[f"Evidence gaps: {', '.join(uncovered_areas[:2])}"] if uncovered_areas else [],
        uncertainties=["Research factor analysis is only as complete as the evidence bundle."],
        citations=all_cit_ids[:5],
        warnings=[],
        confidence=60 if upstream else 20,
        low_confidence_agents=low_confidence_agents,
        warning_agents=warning_agents,
        uncovered_areas=uncovered_areas,
        what_to_verify_next=verify_next[:6],
    )
