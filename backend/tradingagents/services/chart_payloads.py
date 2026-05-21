"""JSON-safe chart payload builders for IMPERIA frontend.

All builders convert pandas/numpy/datetime scalars to Python primitives
so the output can be directly serialized with json.dumps().
"""

from __future__ import annotations

from typing import Any

from tradingagents.schemas.research import ChartPayload


def _safe_value(v: Any) -> float | str | int | bool | None:
    """Convert pandas/numpy/datetime scalars to JSON-serializable Python types."""
    if v is None:
        return None
    if hasattr(v, "item"):
        return v.item()
    if hasattr(v, "isoformat"):
        return v.isoformat()
    if isinstance(v, (int, float, str, bool)):
        return v
    return str(v)


def _safe_row(row: dict[str, Any]) -> dict[str, Any]:
    return {k: _safe_value(v) for k, v in row.items()}


def price_history_to_chart_payload(
    ticker: str,
    data: list[dict[str, Any]],
    *,
    window: str = "1mo",
) -> ChartPayload:
    """Convert a list of OHLCV dicts to a JSON-safe ChartPayload."""
    safe_rows = [_safe_row(row) for row in data]
    return ChartPayload(
        type="price",
        title=f"{ticker.upper()} Price History ({window})",
        ticker=ticker.upper(),
        data={"rows": safe_rows, "window": window},
        metadata={"count": len(safe_rows), "window": window},
    )


def intraday_to_chart_payload(
    ticker: str,
    data: list[dict[str, Any]],
    *,
    interval: str = "5m",
) -> ChartPayload:
    """Convert intraday tick data to a JSON-safe ChartPayload."""
    safe_rows = [_safe_row(row) for row in data]
    return ChartPayload(
        type="intraday",
        title=f"{ticker.upper()} Intraday ({interval})",
        ticker=ticker.upper(),
        data={"rows": safe_rows, "interval": interval},
        metadata={"count": len(safe_rows), "interval": interval},
    )


def empty_chart_payload(ticker: str, title: str | None = None) -> ChartPayload:
    """Return an empty chart payload for graceful degradation."""
    return ChartPayload(
        type="price",
        title=title or f"{ticker.upper()} Price Chart",
        ticker=ticker.upper(),
        data={},
        metadata={"empty": True, "reason": "no_data"},
    )
