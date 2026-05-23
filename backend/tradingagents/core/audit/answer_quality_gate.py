"""Deterministic answer quality gate for final research prose.

The gate is intentionally model-free. It checks the public answer draft for
the safety and evidence properties that must hold before release or optional
LLM regeneration.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from tradingagents.core.agents.validation import validate_no_investment_advice

_CIT_RE = re.compile(r"\[cit:([^\]]+)\]")


@dataclass(frozen=True)
class AnswerQualityGateResult:
    passed: bool
    violations: list[str] = field(default_factory=list)
    missing_data: list[str] = field(default_factory=list)
    fabricated_citation_ids: list[str] = field(default_factory=list)
    citation_coverage: float = 0.0

    def warning_codes(self) -> list[str]:
        warnings = [f"quality_gate:{violation}" for violation in self.violations]
        warnings.extend(f"missing_data:{item}" for item in self.missing_data)
        return warnings

    def model_dump(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "violations": list(self.violations),
            "missing_data": list(self.missing_data),
            "fabricated_citation_ids": list(self.fabricated_citation_ids),
            "citation_coverage": self.citation_coverage,
        }


def evaluate_answer_quality(
    *,
    final_answer: dict[str, Any],
    allowed_citation_ids: set[str],
    evidence_source_types: set[str],
    required_source_types: set[str] | None = None,
) -> AnswerQualityGateResult:
    """Evaluate a final answer using deterministic evidence and safety checks."""
    violations: list[str] = []
    required_source_types = required_source_types or set()

    if final_answer.get("not_investment_advice") is not True:
        violations.append("not_investment_advice_missing")

    advice_violations = validate_no_investment_advice(final_answer)
    if advice_violations:
        violations.append("investment_advice_language")

    cited = set(_collect_citation_ids(final_answer))
    fabricated = sorted(cid for cid in cited if cid not in allowed_citation_ids)
    if fabricated:
        violations.append("fabricated_citations")

    valid_cited = cited - set(fabricated)
    coverage = 1.0 if not cited else len(valid_cited) / len(cited)

    missing_data = sorted(required_source_types - evidence_source_types)
    if missing_data and not _mentions_missing_data(final_answer, missing_data):
        violations.append("missing_data_not_disclosed")

    if not allowed_citation_ids:
        violations.append("no_citation_registry")

    if _has_exposed_diagnostics(final_answer):
        violations.append("internal_diagnostics_exposed")

    return AnswerQualityGateResult(
        passed=not violations,
        violations=list(dict.fromkeys(violations)),
        missing_data=missing_data,
        fabricated_citation_ids=fabricated,
        citation_coverage=round(coverage, 3),
    )


def _has_exposed_diagnostics(final_answer: dict[str, Any]) -> bool:
    user_facing_keys = {"answer", "key_takeaways", "risks", "what_to_watch_next", "what_to_verify"}
    diagnostic_patterns = [
        re.compile(r"fast_selected_agents"),
        re.compile(r"fast_agent_failed"),
        re.compile(r"quality_gate:"),
        re.compile(r"missing_data:"),
    ]
    for k in user_facing_keys:
        val = final_answer.get(k)
        if not val:
            continue
        val_str = str(val)
        for pat in diagnostic_patterns:
            if pat.search(val_str):
                return True
    return False


def _collect_citation_ids(value: Any) -> list[str]:
    ids: list[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            if key in {"citation_ids", "citations", "citations_used"}:
                ids.extend(_ids_from_citation_field(child))
            else:
                ids.extend(_collect_citation_ids(child))
    elif isinstance(value, list):
        for child in value:
            ids.extend(_collect_citation_ids(child))
    elif isinstance(value, str):
        ids.extend(_CIT_RE.findall(value))
    return [cid for cid in ids if cid]


def _ids_from_citation_field(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if not isinstance(value, list):
        return []
    ids: list[str] = []
    for item in value:
        if isinstance(item, str):
            ids.append(item)
        elif isinstance(item, dict):
            citation_id = item.get("id") or item.get("citation_id")
            if citation_id:
                ids.append(str(citation_id))
    return ids


def _mentions_missing_data(final_answer: dict[str, Any], missing_data: list[str]) -> bool:
    text = json.dumps(final_answer, default=str).lower()
    if any(phrase in text for phrase in ("missing", "unavailable", "not available", "data gap", "limited data")):
        return True
    return any(source.replace("_", " ") in text and "missing" in text for source in missing_data)


__all__ = ["AnswerQualityGateResult", "evaluate_answer_quality"]
