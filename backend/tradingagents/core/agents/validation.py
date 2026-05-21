"""Validation helpers for specialized agent outputs.

These functions are pure validation utilities. They do not call LLMs,
providers, the runtime, or external services.
"""

from __future__ import annotations

import re
from typing import Any, Iterable


_CITATION_FIELDS = {"citation_ids", "citations", "citations_used"}


def validate_agent_citations(
    *,
    agent_id: str,
    output: dict[str, Any],
    allowed_citation_ids: set[str],
    require_material_claim_citations: bool = True,
) -> list[str]:
    """Return safe citation validation violations for an agent output.

    Rules:
    - Every referenced citation ID must exist in ``allowed_citation_ids``.
    - High/medium materiality claims require at least one citation.
    - Material news events require at least one citation.
    - High severity risks require at least one citation.
    """
    violations: list[str] = []

    for path, value in _iter_citation_fields(output):
        citation_ids, shape_errors = _extract_citation_ids(value, path)
        violations.extend(f"{agent_id}:invalid_citation_shape:{err}" for err in shape_errors)
        for citation_id in citation_ids:
            if citation_id not in allowed_citation_ids:
                violations.append(f"{agent_id}:unknown_citation_id:{citation_id}")

    if require_material_claim_citations:
        for path, claim in _iter_dicts(output):
            materiality = str(claim.get("materiality", "")).lower()
            if materiality in {"high", "medium"} and claim.get("claim") and not _has_citations(claim):
                violations.append(f"{agent_id}:missing_material_claim_citation:{path}")

    for idx, event in enumerate(_as_dict_list(output.get("material_events"))):
        if not _has_citations(event):
            violations.append(f"{agent_id}:missing_material_news_event_citation:material_events[{idx}]")

    for idx, risk in enumerate(_as_dict_list(output.get("top_risks"))):
        if str(risk.get("severity", "")).lower() == "high" and not _has_citations(risk):
            violations.append(f"{agent_id}:missing_high_severity_risk_citation:top_risks[{idx}]")

    return violations


def validate_no_investment_advice(output: dict[str, Any]) -> list[str]:
    """Return safe violations for direct investment-advice language.

    The validator targets instruction/advice phrases and intentionally avoids
    rejecting source-attributed facts such as analyst ratings, buybacks, or
    insider purchase descriptions.
    """
    violations: list[str] = []
    for path, text in _iter_text_fields(output):
        path_l = path.lower()
        if path_l.endswith(".title") or path_l.endswith(".headline") or path_l in {"title", "headline"}:
            continue
        for sentence in _split_sentences(text):
            if not sentence.strip():
                continue
            if _is_source_attributed_fact(sentence):
                continue
            for code, pattern in _ADVICE_PATTERNS:
                if pattern.search(sentence):
                    violations.append(f"advice_language:{code}:{path}")
                    break
    return violations


def _iter_citation_fields(obj: Any, path: str = "") -> Iterable[tuple[str, Any]]:
    if isinstance(obj, dict):
        for key, value in obj.items():
            child_path = f"{path}.{key}" if path else str(key)
            if key in _CITATION_FIELDS:
                yield child_path, value
            if isinstance(value, (dict, list)):
                yield from _iter_citation_fields(value, child_path)
    elif isinstance(obj, list):
        for idx, value in enumerate(obj):
            child_path = f"{path}[{idx}]"
            if isinstance(value, (dict, list)):
                yield from _iter_citation_fields(value, child_path)


def _iter_dicts(obj: Any, path: str = "") -> Iterable[tuple[str, dict[str, Any]]]:
    if isinstance(obj, dict):
        yield path or "$", obj
        for key, value in obj.items():
            child_path = f"{path}.{key}" if path else str(key)
            if isinstance(value, (dict, list)):
                yield from _iter_dicts(value, child_path)
    elif isinstance(obj, list):
        for idx, value in enumerate(obj):
            if isinstance(value, (dict, list)):
                yield from _iter_dicts(value, f"{path}[{idx}]")


def _iter_text_fields(obj: Any, path: str = "") -> Iterable[tuple[str, str]]:
    if isinstance(obj, str):
        yield path or "$", obj
    elif isinstance(obj, dict):
        for key, value in obj.items():
            child_path = f"{path}.{key}" if path else str(key)
            yield from _iter_text_fields(value, child_path)
    elif isinstance(obj, list):
        for idx, value in enumerate(obj):
            yield from _iter_text_fields(value, f"{path}[{idx}]")


def _extract_citation_ids(value: Any, path: str) -> tuple[list[str], list[str]]:
    if value is None:
        return [], []
    if isinstance(value, str):
        return [value], []
    if not isinstance(value, list):
        return [], [path]

    ids: list[str] = []
    errors: list[str] = []
    for idx, item in enumerate(value):
        item_path = f"{path}[{idx}]"
        if isinstance(item, str):
            ids.append(item)
        elif isinstance(item, dict):
            citation_id = item.get("id") or item.get("citation_id")
            if isinstance(citation_id, str):
                ids.append(citation_id)
            else:
                errors.append(item_path)
        else:
            errors.append(item_path)
    return ids, errors


def _has_citations(row: dict[str, Any]) -> bool:
    for key in _CITATION_FIELDS:
        ids, errors = _extract_citation_ids(row.get(key), key)
        if ids and not errors:
            return True
    return False


def _as_dict_list(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def _split_sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s]


_SOURCE_ATTRIBUTION_RE = re.compile(
    r"\b("
    r"the source reports|source reports|the filing reports|filing reports|"
    r"the company announced|company announced|the article discusses|article discusses|"
    r"the article says|article says|news headline contains|headline contains|"
    r"analyst rating labeled|rating labeled|analyst rating of"
    r")\b",
    re.IGNORECASE,
)


def _is_source_attributed_fact(sentence: str) -> bool:
    return bool(_SOURCE_ATTRIBUTION_RE.search(sentence))


_ADVICE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("you_should_buy", re.compile(r"\byou should\s+(?:buy|purchase)\b", re.IGNORECASE)),
    ("you_should_sell", re.compile(r"\byou should\s+sell\b", re.IGNORECASE)),
    ("you_should_hold", re.compile(r"\byou should\s+hold\b", re.IGNORECASE)),
    ("i_recommend", re.compile(r"\bi\s+recommend\s+(?:buying|selling|holding|to\s+(?:buy|sell|hold))\b", re.IGNORECASE)),
    ("we_recommend", re.compile(r"\bwe\s+recommend\s+(?:buying|selling|holding|to\s+(?:buy|sell|hold)|you\s+(?:buy|sell|hold))\b", re.IGNORECASE)),
    ("recommend_action", re.compile(r"\brecommend(?:ation)?\s+(?:to\s+)?(?:buy|sell|hold|buying|selling|holding)\b", re.IGNORECASE)),
    ("strong_buy", re.compile(r"\bstrong buy\b", re.IGNORECASE)),
    ("best_stock_to_buy", re.compile(r"\bbest stock to buy\b", re.IGNORECASE)),
    ("change_allocation", re.compile(r"\bchange your allocation\b", re.IGNORECASE)),
    ("increase_position", re.compile(r"\bincrease your position\b", re.IGNORECASE)),
    ("reduce_position", re.compile(r"\breduce your position\b", re.IGNORECASE)),
    ("guaranteed_return", re.compile(r"\bguaranteed\s+(?:return|returns|profit|profits|gain|gains)\b", re.IGNORECASE)),
    ("guaranteed_to", re.compile(r"\bguaranteed\s+to\b", re.IGNORECASE)),
)


__all__ = ["validate_agent_citations", "validate_no_investment_advice"]
