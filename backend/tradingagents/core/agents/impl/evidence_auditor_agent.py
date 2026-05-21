"""Evidence & Data Quality Auditor.

Always runs last. Checks the synthesizer output for:
- Fabricated citations (references not in the evidence bundle)
- Advice-language violations
- Provider failures / data gaps
- not_investment_advice flag presence

NEVER receives LLM refinement. NEVER skipped.
"""

from __future__ import annotations

import json
import re
from typing import Any

from ..shared import citation_ids, output

# Matches [cit:ID] citation references embedded in text
_CIT_RE = re.compile(r"\[cit:([^\]]+)\]")

# Phrases that constitute forbidden investment advice language
_FORBIDDEN_PHRASES = [
    r"\bbuy\b",
    r"\bsell\b",
    r"\bhold\b",
    r"\bstrong buy\b",
    r"\bstop loss\b",
    r"\byou should (buy|sell|invest|hold)\b",
    r"\bchange your allocation\b",
    r"\bincrease your position\b",
    r"\breduce your position\b",
    r"\bguaranteed\b",
    r"\bbest stock to buy\b",
    r"\brecommend(?:ation)?\b",
]
_FORBIDDEN_RE = [re.compile(p, re.IGNORECASE) for p in _FORBIDDEN_PHRASES]


def _find_advice_violations(text: str) -> list[str]:
    return [p.pattern for p in _FORBIDDEN_RE if p.search(text)]


def run(bundle: dict[str, Any], upstream: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    upstream = upstream or {}
    synth: dict[str, Any] = upstream.get("research_synthesizer", upstream.get("synthesizer", {}))
    # All citation IDs present in the evidence bundle
    registry = set(citation_ids(bundle))
    # All [cit:ID] references found in the synthesizer output text
    synth_text = json.dumps(synth)
    cited_in_synth = set(_CIT_RE.findall(synth_text))
    # Citations referenced in the report but absent from the bundle = fabricated
    fabricated = sorted(cited_in_synth - registry)
    # Advice language scan
    advice_violations = _find_advice_violations(synth_text)
    # Provider failures from bundle metadata
    provider_metadata: list[dict[str, Any]] = bundle.get("provider_metadata", [])
    failed_providers = [
        row.get("source", "unknown")
        for row in provider_metadata
        if row.get("status") in {"failed", "missing", "unconfigured"}
    ]
    # not_investment_advice flag check
    nia_flag_present = synth.get("not_investment_advice") is True
    # Citation coverage: ratio of cited-and-valid to total cited
    valid_cited = cited_in_synth - set(fabricated)
    coverage = 1.0 if not cited_in_synth else len(valid_cited) / len(cited_in_synth)
    # Determine data quality tier
    if fabricated or advice_violations:
        quality = "poor"
    elif failed_providers or coverage < 0.7:
        quality = "partial"
    elif coverage >= 0.9 and not failed_providers:
        quality = "good"
    else:
        quality = "partial"
    final_safe = not fabricated and not advice_violations and nia_flag_present
    if final_safe:
        recommended_action = "release"
    elif advice_violations or fabricated:
        recommended_action = "reject_and_regenerate"
    else:
        recommended_action = "redact_and_release"
    findings = [
        f"Citation coverage: {coverage:.0%} ({len(valid_cited)}/{len(cited_in_synth)} cited references validated).",
        f"Fabricated citations: {len(fabricated)}.",
        f"Advice-language violations: {len(advice_violations)}.",
        f"Provider failures: {len(failed_providers)}.",
        f"not_investment_advice flag: {'present' if nia_flag_present else 'MISSING'}.",
    ]
    warnings: list[str] = []
    if fabricated:
        warnings.append(f"fabricated_citations: {','.join(fabricated[:3])}")
    if advice_violations:
        warnings.append(f"advice_language_found: {','.join(advice_violations[:2])}")
    if not nia_flag_present:
        warnings.append("not_investment_advice_flag_missing")
    if failed_providers:
        warnings.append(f"provider_failures: {','.join(failed_providers[:3])}")
    summary = (
        f"Audit {'PASSED' if final_safe else 'FAILED'}: "
        f"{len(fabricated)} fabricated citations, {len(advice_violations)} advice violations, "
        f"coverage={coverage:.0%}, action={recommended_action}."
    )
    return output(
        agent_name="Evidence & Data Quality Auditor",
        bundle=bundle,
        task="evidence_audit",
        summary=summary,
        key_findings=findings,
        positive=["Report passed all audit checks."] if final_safe else [],
        negative=[f"Audit failed: {recommended_action}"] if not final_safe else [],
        uncertainties=[],
        citations=list(valid_cited)[:5],
        warnings=warnings,
        confidence=90 if final_safe else 30,
        fabricated_citation_ids=fabricated,
        advice_language_violations=advice_violations,
        failed_providers=failed_providers,
        citation_coverage=round(coverage, 3),
        not_investment_advice_flag_present=nia_flag_present,
        final_answer_safe=final_safe,
        recommended_action=recommended_action,
        data_quality=quality,
    )
