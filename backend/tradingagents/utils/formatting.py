"""Centralized numerical formatting for consumer-facing IMPERIA outputs.

All formatting helpers live here so that every service presents consistent,
clean numbers to the frontend.  Import from ``tradingagents.utils.formatting``
instead of keeping inline helpers in individual service modules.

Examples::

    fmt_price(215.709991)      → "$215.71"
    fmt_pct(-1.731123945657316)→ "-1.73%"
    fmt_large_value(5224954068992) → "$5.22T"
    fmt_margin(0.62966)        → "63.0%"
    fmt_ratio(33.08589)        → "33.1x"
"""

from __future__ import annotations

import math
from typing import Any


# ---------------------------------------------------------------------------
# Price formatting
# ---------------------------------------------------------------------------

def fmt_price(value: float | int | None) -> str:
    """Format a price as ``$215.71``.

    Returns ``"--"`` for None/NaN.
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "--"
    return f"${value:,.2f}"


# ---------------------------------------------------------------------------
# Percentage formatting
# ---------------------------------------------------------------------------

def fmt_pct(value: float | int | None, *, signed: bool = True) -> str:
    """Format a percentage value as ``+0.52%`` or ``-0.52%``.

    Args:
        value: Raw percentage value (e.g. -1.73 means -1.73%).
        signed: If True, prefix positive values with ``+``.

    Returns ``"--"`` for None/NaN.
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "--"
    if signed:
        sign = "+" if value >= 0 else ""
        return f"{sign}{value:.2f}%"
    return f"{value:.2f}%"


# ---------------------------------------------------------------------------
# Large-value abbreviation (market cap, enterprise value, revenue)
# ---------------------------------------------------------------------------

_TIERS: list[tuple[float, str]] = [
    (1e12, "T"),
    (1e9, "B"),
    (1e6, "M"),
    (1e3, "K"),
]


def fmt_large_value(value: float | int | None) -> str:
    """Format a large monetary value with tier suffix.

    Examples::

        5224954068992 → "$5.22T"
        1_230_000_000 → "$1.23B"
        45_600_000    → "$45.60M"
        1234          → "$1.23K"
        99            → "$99.00"

    Returns ``"--"`` for None/NaN.
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "--"
    neg = value < 0
    abs_val = abs(value)
    for threshold, suffix in _TIERS:
        if abs_val >= threshold:
            display = abs_val / threshold
            formatted = f"${display:,.2f}{suffix}"
            return f"-{formatted}" if neg else formatted
    formatted = f"${abs_val:,.2f}"
    return f"-{formatted}" if neg else formatted


# ---------------------------------------------------------------------------
# Margin / ratio formatting
# ---------------------------------------------------------------------------

def fmt_margin(value: float | None) -> str:
    """Format a decimal ratio as a percentage with one decimal.

    Accepts values in 0–1 range *or* already-percentage range.

    Examples::

        0.62966 → "63.0%"   (assumes 0-1 range)
        62.966  → "63.0%"   (already percentage)
        -0.05   → "-5.0%"

    Returns ``"--"`` for None/NaN.
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "--"
    # Heuristic: if absolute value is <= 1.0, treat as 0-1 ratio
    if abs(value) <= 1.0:
        return f"{value * 100:.1f}%"
    return f"{value:.1f}%"


def fmt_ratio(value: float | None, suffix: str = "x") -> str:
    """Format a financial ratio with one decimal.

    Examples::

        33.08589 → "33.1x"
        0.5      → "0.5x"

    Returns ``"--"`` for None/NaN.
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "--"
    return f"{value:.1f}{suffix}"


# ---------------------------------------------------------------------------
# General number formatting
# ---------------------------------------------------------------------------

def fmt_number(value: float | int | None, decimals: int = 2) -> str:
    """Format a number with fixed decimal places and thousand separators.

    Returns ``"--"`` for None/NaN.
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "--"
    return f"{value:,.{decimals}f}"


# ---------------------------------------------------------------------------
# Direction / magnitude helpers (used by FastAnswerService)
# ---------------------------------------------------------------------------

def direction_word(change_pct: float | None) -> str:
    """Return 'up', 'down', or 'flat' based on change percentage."""
    if change_pct is None:
        return "flat"
    if change_pct > 0.01:
        return "up"
    if change_pct < -0.01:
        return "down"
    return "flat"


def direction_enum(change_pct: float | None) -> str:
    """Return 'bullish', 'bearish', or 'neutral' for the frontend."""
    if change_pct is None:
        return "neutral"
    if change_pct > 0.01:
        return "bullish"
    if change_pct < -0.01:
        return "bearish"
    return "neutral"


def magnitude_enum(change_pct: float | None) -> str:
    """Return 'large', 'moderate', or 'small' based on |change_pct|."""
    if change_pct is None:
        return "small"
    abs_pct = abs(change_pct)
    if abs_pct >= 3.0:
        return "large"
    if abs_pct >= 1.0:
        return "moderate"
    return "small"


def clean_summary(text: str | None, max_len: int = 150) -> str:
    """Clean and truncate a provider text snippet for display."""
    if not text:
        return ""
    cleaned = " ".join(text.split())
    if len(cleaned) > max_len:
        return cleaned[:max_len - 3].rstrip() + "..."
    return cleaned


def sanitize_response_output(res: Any) -> Any:
    """Sanitize and format all user-facing text fields in research responses.

    1. Strip raw citation IDs like [c_xxxx] or c_xxxxxxxxxxxx.
    2. Format raw floats (e.g. -2.1761738218234052 -> -2.18).
    3. Clean and filter diagnostics/raw codes from warnings.
    4. Limit takeaways to 3-5 non-repetitive items.
    """
    import re
    if res is None:
        return res

    # Helper to clean individual text strings
    def clean_text(text: str | None) -> str:
        if not text:
            return ""
        # 1. Strip bracketed citation markers e.g. [c_05a1dc0f1c71]
        cleaned = re.sub(r"\[c_[^\]]+\]", "", text)
        # 2. Strip raw citation IDs e.g. c_05a1dc0f1c71
        cleaned = re.sub(r"\bc_[0-9a-fA-F]{4,}\b", "", cleaned)
        # 3. Format raw floats (4+ decimal digits) to 2 decimals
        def float_repl(match):
            return f"{float(match.group(0)):.2f}"
        cleaned = re.sub(r"-?\d+\.\d{4,}", float_repl, cleaned)
        # Clean up any spacing artifacts
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        cleaned = re.sub(r"\s+([.,;:?!])", r"\1", cleaned)
        return cleaned

    # 1. Clean answer / direct_answer / executive_summary / contexts
    for attr in [
        "answer", "direct_answer", "executive_summary", "what_happened",
        "price_action", "fundamentals_context", "macro_context",
        "earnings_context", "filings_context", "what_to_watch_next"
    ]:
        if hasattr(res, attr):
            val = getattr(res, attr)
            if isinstance(val, str):
                setattr(res, attr, clean_text(val))
            elif isinstance(val, list):
                setattr(res, attr, [clean_text(item) if isinstance(item, str) else item for item in val])

    # 2. Clean key_takeaways (deduplicate and limit to 3-5 items)
    if hasattr(res, "key_takeaways") and isinstance(res.key_takeaways, list):
        cleaned_takeaways = []
        seen = set()
        for t in res.key_takeaways:
            if not isinstance(t, str):
                continue
            cleaned_t = clean_text(t)
            if not cleaned_t:
                continue
            norm_t = cleaned_t.lower().replace(" ", "")
            if norm_t in seen:
                continue
            seen.add(norm_t)
            cleaned_takeaways.append(cleaned_t)
        res.key_takeaways = cleaned_takeaways[:5]

    # 3. Clean movement_drivers
    if hasattr(res, "movement_drivers") and isinstance(res.movement_drivers, list):
        for driver in res.movement_drivers:
            if hasattr(driver, "driver") and isinstance(driver.driver, str):
                driver.driver = clean_text(driver.driver)
            if hasattr(driver, "summary") and isinstance(driver.summary, str):
                driver.summary = clean_text(driver.summary)
            if hasattr(driver, "evidence") and isinstance(driver.evidence, list):
                driver.evidence = [clean_text(ev) for ev in driver.evidence if isinstance(ev, str)]

    if hasattr(res, "key_drivers") and isinstance(res.key_drivers, list):
        for driver in res.key_drivers:
            if hasattr(driver, "driver") and isinstance(driver.driver, str):
                driver.driver = clean_text(driver.driver)
            if hasattr(driver, "summary") and isinstance(driver.summary, str):
                driver.summary = clean_text(driver.summary)
            if hasattr(driver, "evidence") and isinstance(driver.evidence, list):
                driver.evidence = [clean_text(ev) for ev in driver.evidence if isinstance(ev, str)]

    # 4. Clean risks
    if hasattr(res, "risks") and isinstance(res.risks, list):
        res.risks = [clean_text(r) for r in res.risks if isinstance(r, str)]

    # 5. Clean scenarios
    if hasattr(res, "scenarios") and isinstance(res.scenarios, list):
        for sc in res.scenarios:
            if hasattr(sc, "summary") and isinstance(sc.summary, str):
                sc.summary = clean_text(sc.summary)
            if hasattr(sc, "thesis") and isinstance(sc.thesis, str):
                sc.thesis = clean_text(sc.thesis)
            if hasattr(sc, "key_factors") and isinstance(sc.key_factors, list):
                sc.key_factors = [clean_text(f) for f in sc.key_factors if isinstance(f, str)]
            if hasattr(sc, "drivers") and isinstance(sc.drivers, list):
                sc.drivers = [clean_text(d) for d in sc.drivers if isinstance(d, str)]

    # 6. Clean warnings and diagnostics
    def clean_warnings_list(warns: list[str]) -> list[str]:
        cleaned_warns = []
        for w in warns:
            if not isinstance(w, str):
                continue
            if any(term in w for term in ("fast_selected_agents", "fast_agent_failed", "quality_gate:", "missing_data:")):
                continue
            cleaned_w = clean_text(w)
            if cleaned_w:
                cleaned_warns.append(cleaned_w)
        if len(warns) > 0 and len(cleaned_warns) == 0:
            cleaned_warns.append("Some provider data was unavailable or insufficient. Verify all facts independently.")
        return cleaned_warns

    if hasattr(res, "warnings") and isinstance(res.warnings, list):
        res.warnings = clean_warnings_list(res.warnings)

    if hasattr(res, "data_quality") and res.data_quality:
        dq = res.data_quality
        if hasattr(dq, "warnings") and isinstance(dq.warnings, list):
            dq.warnings = clean_warnings_list(dq.warnings)
        if hasattr(dq, "provider_warnings") and isinstance(dq.provider_warnings, list):
            dq.provider_warnings = clean_warnings_list(dq.provider_warnings)

    return res
