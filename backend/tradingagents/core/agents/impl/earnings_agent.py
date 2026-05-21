"""Earnings Agent.

Reads earnings history from the evidence bundle and identifies
beat/miss trends and upcoming catalysts. Always deterministic.
"""

from __future__ import annotations

from typing import Any

from ..shared import citation_ids, output


def run(bundle: dict[str, Any], upstream: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    earnings_data: dict[str, Any] = bundle.get("earnings") or {}
    earn_cit_ids = citation_ids(bundle, "earnings")
    history: list[dict[str, Any]] = earnings_data.get("history") or earnings_data.get("earnings_history") or []
    next_date = earnings_data.get("next_earnings_date") or earnings_data.get("next_report_date")
    has_data = bool(history) or next_date is not None
    findings: list[str] = []
    positives: list[str] = []
    negatives: list[str] = []
    warnings: list[str] = list(earnings_data.get("warnings", []))
    beats = 0
    misses = 0
    for record in history[:4]:
        actual = record.get("actual") or record.get("actual_eps")
        estimate = record.get("estimate") or record.get("estimated_eps")
        period = record.get("period") or record.get("quarter") or ""
        if actual is not None and estimate is not None:
            try:
                diff = float(actual) - float(estimate)
                if diff > 0:
                    beats += 1
                    findings.append(f"Beat estimate by {diff:+.2f} in {period}")
                elif diff < 0:
                    misses += 1
                    findings.append(f"Missed estimate by {diff:+.2f} in {period}")
                else:
                    findings.append(f"Met estimate exactly in {period}")
            except (TypeError, ValueError):
                pass
        elif actual is not None:
            findings.append(f"EPS {actual} reported in {period}")
    if beats > misses and beats > 0:
        positives.append(f"Beat earnings estimates in {beats} of {beats + misses} recent quarters.")
    elif misses > beats and misses > 0:
        negatives.append(f"Missed earnings estimates in {misses} of {beats + misses} recent quarters.")
    if next_date:
        findings.append(f"Next earnings date: {next_date}")
    if not has_data:
        warnings.append("earnings_data_unavailable")
    summary = (
        f"{beats} beats, {misses} misses in recent history"
        + (f"; next earnings: {next_date}" if next_date else "")
        + "."
        if has_data
        else "Earnings data was not available in the evidence bundle."
    )
    return output(
        agent_name="Earnings Analyst",
        bundle=bundle,
        task="earnings_analysis",
        summary=summary,
        key_findings=findings[:5],
        positive=positives,
        negative=negatives,
        uncertainties=["Earnings estimates vary by source; verify against official filings."] if has_data else ["No earnings data available."],
        citations=earn_cit_ids,
        warnings=warnings,
        confidence=65 if has_data else 10,
        beats=beats,
        misses=misses,
        next_earnings_date=next_date,
        earnings_history_count=len(history),
    )
