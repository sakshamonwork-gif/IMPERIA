"""News & Event Analyst Agent.

Reads news items from the evidence bundle and identifies material events,
catalysts, and headline drivers. Always deterministic.
"""

from __future__ import annotations

from typing import Any

from ..shared import citation_ids, output

_MATERIAL_KEYWORDS = {
    "earnings", "revenue", "guidance", "merger", "acquisition", "deal",
    "fda", "approval", "lawsuit", "settlement", "dividend", "buyback",
    "ceo", "cfo", "layoff", "restructure", "investigation", "fraud",
    "upgrade", "downgrade", "analyst", "beat", "miss", "outlook",
}


def _is_material(title: str) -> bool:
    if not title:
        return False
    lower = title.lower()
    return any(kw in lower for kw in _MATERIAL_KEYWORDS)


def run(bundle: dict[str, Any], upstream: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    news: list[dict[str, Any]] = bundle.get("news", [])
    news_cit_ids = citation_ids(bundle, "news")
    if not news:
        return output(
            agent_name="News & Event Analyst",
            bundle=bundle,
            task="news_event_analysis",
            summary="No news articles were available for this ticker.",
            key_findings=["No news data was available in the evidence bundle."],
            warnings=["no_news_data"],
            confidence=0,
        )
    events: list[str] = []
    material: list[dict[str, Any]] = []
    positives: list[str] = []
    negatives: list[str] = []
    positive_kw = {"beat", "upgrade", "approval", "buyback", "dividend", "positive", "growth", "record"}
    negative_kw = {"miss", "downgrade", "lawsuit", "fraud", "layoff", "restructure", "investigation", "loss"}
    for item in news[:7]:
        title = item.get("title") or ""
        snippet = item.get("summary") or item.get("snippet") or ""
        if title:
            events.append(title)
        if _is_material(title):
            material.append({"title": title, "snippet": snippet[:120]})
        lower_title = title.lower()
        if any(kw in lower_title for kw in positive_kw):
            positives.append(title)
        elif any(kw in lower_title for kw in negative_kw):
            negatives.append(title)
    total = len(news)
    material_count = len(material)
    summary = (
        f"Found {total} news items; {material_count} appear material "
        f"({'no material headlines' if material_count == 0 else material[0].get('title', '')[:60]})."
    )
    return output(
        agent_name="News & Event Analyst",
        bundle=bundle,
        task="news_event_analysis",
        summary=summary,
        key_findings=events[:5],
        positive=positives[:3],
        negative=negatives[:3],
        uncertainties=["Sentiment classification is keyword-based and may miss nuanced context."] if news else [],
        citations=news_cit_ids[:5],
        warnings=[],
        confidence=70 if events else 10,
        material_news=material[:3],
        news_item_count=total,
    )
