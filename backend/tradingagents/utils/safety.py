"""Safety validation for IMPERIA research responses.

Detects and rewrites advice-like language. Enforces not_investment_advice=True.
Research-only language rules apply to all user-facing output.
"""

from __future__ import annotations

import re
from typing import Any

DISCLAIMER = (
    "IMPERIA is an educational research tool. "
    "It is not financial advice, not an investment recommendation, "
    "and not a trading instruction."
)

_REWRITE_RULES: list[tuple[str, str]] = [
    (r"\byou should\s+(buy|sell|hold)\b", r"factors to watch regarding \1"),
    (r"\bi recommend\s+(buying|selling|holding)\b", r"research factors suggest \1-side pressure"),
    (r"\bwe recommend\s+(buying|selling|holding)\b", r"research factors suggest \1-side pressure"),
    (r"\bstrong buy\b", "bullish research factors"),
    (r"\bstrong sell\b", "bearish research factors"),
    (r"\bguaranteed\b(?! to fail)", "potential"),
    (r"\brisk[- ]free\b", "lower-risk"),
    (r"\bbest stock to buy\b", "stock with notable research factors"),
    (r"\bchange your allocation\b", "factors to consider in your research"),
    (r"\bincrease your position\b", "research factors that could support upside"),
    (r"\breduce your position\b", "research factors that suggest downside risk"),
    (r"\bthis is (financial|investment) advice\b", "this is research-only information"),
]

_DETECTION_PATTERNS: list[str] = [
    r"\byou should\s+(buy|sell|hold)\b",
    r"\bi recommend\s+(buying|selling|holding)\b",
    r"\bwe recommend\s+(buying|selling|holding)\b",
    r"\bstrong buy\b",
    r"\bstrong sell\b",
    r"\bguaranteed\b(?! to fail)",
    r"\brisk[- ]free\b",
    r"\bbest stock to buy\b",
    r"\bchange your allocation\b",
    r"\bincrease your position\b",
    r"\breduce your position\b",
    r"\bthis is (financial|investment) advice\b",
    r"\brecommendation\s*:\s*(buy|sell|hold)\b",
]


def contains_advice_language(text: str) -> bool:
    """Return True if text contains advice-like language that must not appear in responses."""
    for pattern in _DETECTION_PATTERNS:
        if re.search(pattern, text or "", flags=re.IGNORECASE):
            return True
    return False


def sanitize_advice_language(text: str) -> str:
    """Replace advice-like phrases with neutral research language."""
    result = text or ""
    for pattern, replacement in _REWRITE_RULES:
        result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)
    return result


def ensure_not_investment_advice(response: Any) -> Any:
    """Set not_investment_advice=True on a response dict.

    Pydantic response models already enforce this via Literal[True] defaults.
    This helper is for dict-based responses that travel through services.
    """
    if isinstance(response, dict):
        response["not_investment_advice"] = True
    return response


def validate_research_only_response(response: Any) -> tuple[bool, list[str]]:
    """Validate that a response is safe for research-only delivery.

    Returns (is_safe, [violation_messages]).
    """
    violations: list[str] = []

    if isinstance(response, dict):
        nia = response.get("not_investment_advice")
        answer = str(response.get("answer", ""))
    else:
        nia = getattr(response, "not_investment_advice", None)
        answer = str(getattr(response, "answer", ""))

    if not nia:
        violations.append("not_investment_advice must be True")

    if contains_advice_language(answer):
        violations.append("answer field contains advice-like language")

    return len(violations) == 0, violations
