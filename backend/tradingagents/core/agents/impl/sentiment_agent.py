"""Sentiment Agent.

Reads sentiment signals from the evidence bundle and reports overall
market/social sentiment for the ticker. Always deterministic.
"""

from __future__ import annotations

from typing import Any

from ..shared import citation_ids, output


def run(bundle: dict[str, Any], upstream: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    sentiment_data: dict[str, Any] = bundle.get("sentiment") or {}
    sent_cit_ids = citation_ids(bundle, "sentiment")
    label = sentiment_data.get("sentiment_label") or sentiment_data.get("label") or "unknown"
    score = sentiment_data.get("sentiment_score") or sentiment_data.get("score")
    signals: list[dict[str, Any]] = sentiment_data.get("signals") or []
    has_data = label != "unknown" or score is not None or bool(signals)
    positives: list[str] = []
    negatives: list[str] = []
    findings: list[str] = []
    warnings: list[str] = list(sentiment_data.get("warnings", []))
    if label and label != "unknown":
        findings.append(f"Overall sentiment: {label}")
        if label in {"bullish", "positive", "very_bullish"}:
            positives.append(f"Sentiment is {label}.")
        elif label in {"bearish", "negative", "very_bearish"}:
            negatives.append(f"Sentiment is {label}.")
    if score is not None:
        findings.append(f"Sentiment score: {score}")
    for sig in signals[:3]:
        sig_label = sig.get("label") or sig.get("name") or str(sig)
        findings.append(f"Signal: {sig_label}")
    if not has_data:
        warnings.append("sentiment_data_unavailable")
    summary = (
        f"Sentiment is {label}" + (f" (score: {score})" if score is not None else "") + "."
        if has_data
        else "No sentiment data was available in the evidence bundle."
    )
    return output(
        agent_name="Sentiment Analyst",
        bundle=bundle,
        task="sentiment_analysis",
        summary=summary,
        key_findings=findings[:4],
        positive=positives,
        negative=negatives,
        uncertainties=["Sentiment data may reflect lag; verify against recent price action."] if has_data else ["Sentiment data unavailable."],
        citations=sent_cit_ids,
        warnings=warnings,
        confidence=60 if has_data else 10,
        sentiment_label=label,
        sentiment_score=score,
        signal_count=len(signals),
    )
