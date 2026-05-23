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
