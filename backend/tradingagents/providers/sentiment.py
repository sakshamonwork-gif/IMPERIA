"""Sentiment provider stub (Phase 2 scaffold).

Full Polymarket and news-sentiment implementation deferred to Phase 3.
"""

from __future__ import annotations

from typing import Any


def get_sentiment(ticker: str) -> dict[str, Any]:
    """Return sentiment signals. Returns demo stubs in demo mode."""
    from tradingagents.providers.demo.provider import (
        is_demo_mode,
        DEMO_SOURCE,
        DEMO_WARNING,
        _idx,
    )

    symbol = ticker.upper().strip()

    if is_demo_mode():
        idx = _idx(symbol)
        scores = [0.62, 0.55, 0.71, 0.48, 0.66, 0.59, 0.74]
        score = scores[idx % len(scores)]
        label = "bullish" if score >= 0.60 else ("neutral" if score >= 0.45 else "bearish")
        return {
            "ticker": symbol,
            "sentiment_score": score,
            "sentiment_label": label,
            "news_sentiment": label,
            "analyst_consensus": "Buy" if score >= 0.65 else ("Hold" if score >= 0.50 else "Neutral"),
            "source": DEMO_SOURCE,
            "warnings": [DEMO_WARNING],
        }

    return {
        "ticker": symbol,
        "source": "unavailable",
        "warnings": ["Sentiment data unavailable."],
    }
