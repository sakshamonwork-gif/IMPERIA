"""Risk Agent.

Reads all upstream agent outputs and the evidence bundle to identify
and rank the top material research risks. Always deterministic.
"""

from __future__ import annotations

from typing import Any

from ..shared import citation_ids, output


def run(bundle: dict[str, Any], upstream: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    upstream = upstream or {}
    all_cit_ids = citation_ids(bundle)
    risks: list[dict[str, Any]] = []
    warnings_seen: set[str] = set()
    # Aggregate negative signals from all upstream agents into risk candidates
    for agent_id, result in upstream.items():
        for neg in result.get("negative_signals", []):
            if neg and neg not in warnings_seen:
                warnings_seen.add(neg)
                risks.append({"source_agent": result.get("agent_name", agent_id), "description": neg, "severity": "medium"})
    # Add data quality risks
    bundle_warnings = bundle.get("warnings", [])
    for w in bundle_warnings[:3]:
        if w not in warnings_seen:
            warnings_seen.add(w)
            risks.append({"source_agent": "evidence_layer", "description": f"Data gap: {w}", "severity": "low"})
    # Macro risk from market_context upstream
    macro_result = upstream.get("market_context", {})
    macro_negatives = macro_result.get("negative_signals", [])
    for neg in macro_negatives[:2]:
        if neg not in warnings_seen:
            warnings_seen.add(neg)
            risks.append({"source_agent": "market_context", "description": neg, "severity": "high"})
    # Promote to high severity if valuation or earnings warnings present
    for r in risks:
        if "P/E" in r["description"] or "earnings" in r["description"].lower():
            r["severity"] = "high"
    # Sort: high > medium > low
    severity_order = {"high": 0, "medium": 1, "low": 2}
    risks_sorted = sorted(risks, key=lambda r: severity_order.get(r.get("severity", "low"), 2))
    top_3 = risks_sorted[:3]
    if not top_3:
        top_3 = [
            {"source_agent": "default", "description": "Insufficient evidence to enumerate specific risks.", "severity": "low"},
        ]
    findings = [f"[{r['severity'].upper()}] {r['description']}" for r in top_3]
    negatives = [r["description"] for r in top_3]
    summary = f"Top {len(top_3)} risk factor(s) identified from evidence. Highest: {top_3[0]['description'][:80]}."
    return output(
        agent_name="Risk Analyst",
        bundle=bundle,
        task="risk_analysis",
        summary=summary,
        key_findings=findings,
        positive=[],
        negative=negatives,
        uncertainties=["Risk rankings are based on available evidence only; undisclosed risks may exist."],
        citations=all_cit_ids[:3],
        warnings=[],
        confidence=60 if risks else 20,
        top_3_risks=top_3,
        total_risks_identified=len(risks),
    )
