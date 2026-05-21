"""Price Action Analyst Agent.

Reads the quote from the evidence bundle and reports on price movement,
volume context, and 52-week range. Always deterministic.
"""

from __future__ import annotations

from typing import Any

from ..shared import citation_ids, output


def run(bundle: dict[str, Any], upstream: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    quote = bundle.get("quote") or {}
    change = quote.get("change_pct")
    volume = quote.get("volume")
    avg_volume = quote.get("avg_volume")
    rel_volume = (volume / avg_volume) if volume and avg_volume else None
    unusual = bool(
        (change is not None and abs(change) >= 5)
        or (rel_volume is not None and rel_volume >= 3)
    )
    direction = "up" if (change or 0) > 0 else "down" if (change or 0) < 0 else "flat/unclear"
    ticker = bundle.get("ticker", "")
    summary = f"{ticker} price action is {direction}; latest change_pct={change}."
    market_cit_ids = citation_ids(bundle, "market_data")
    positive: list[str] = []
    negative: list[str] = []
    if change is not None and change > 0 and market_cit_ids:
        positive.append(f"Positive price move of {change}% [cit:{market_cit_ids[0]}]")
    if change is not None and change < 0 and market_cit_ids:
        negative.append(f"Negative price move of {change}% [cit:{market_cit_ids[0]}]")
    if rel_volume is not None and rel_volume >= 3:
        positive_note = f"Elevated relative volume {rel_volume:.2f}x average -- heightened activity."
        if change and change > 0:
            positive.append(positive_note)
        else:
            negative.append(positive_note)
    low = quote.get("fifty_two_week_low") or quote.get("52w_low")
    high = quote.get("fifty_two_week_high") or quote.get("52w_high")
    return output(
        agent_name="Price Action Analyst",
        bundle=bundle,
        task="price_action_analysis",
        summary=summary,
        key_findings=[
            summary,
            f"Relative volume: {f'{rel_volume:.2f}x average' if rel_volume is not None else 'unavailable'}",
        ],
        positive=positive,
        negative=negative,
        uncertainties=[] if change is not None else ["Live price move unavailable."],
        citations=market_cit_ids,
        warnings=quote.get("warnings", []),
        confidence=72 if change is not None else 20,
        price_movement_summary=summary,
        volume_context=(
            f"Relative volume is {rel_volume:.2f}x average." if rel_volume else "Volume comparison unavailable."
        ),
        key_level_context=f"52-week range: {low} to {high}.",
        unusual_movement_flag=unusual,
        unusual_movement_reason="Large percentage move or elevated relative volume." if unusual else None,
    )
