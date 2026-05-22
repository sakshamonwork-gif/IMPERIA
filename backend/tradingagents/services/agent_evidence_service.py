"""Agent-scoped evidence selection for Deep Search LLM packets."""

from __future__ import annotations

from typing import Any

from tradingagents.schemas.research import EvidenceBundle, EvidenceItem
from tradingagents.utils.relevance import rank_relevant_news


class AgentEvidenceService:
    """Build narrowed, agent-specific evidence views from the authoritative bundle."""

    def build_for_agent(
        self,
        agent_id: str,
        question: str,
        ticker: str,
        company_name: str,
        intent: str,
        base_bundle: EvidenceBundle,
    ) -> dict[str, Any]:
        by_type = _items_by_type(base_bundle)

        if agent_id == "price_action":
            return _payload(agent_id, "quote and price-action context", by_type, ("market",))
        if agent_id == "news_event":
            news = [_item_to_news(item) for item in by_type.get("news", [])]
            ranked = rank_relevant_news(news, ticker, company_name, question, limit=10)
            return {
                "agent_id": agent_id,
                "focus": "ticker-specific recent news and catalysts",
                "intent": intent,
                "news": ranked,
                "evidence_items": [_item_payload(item) for item in by_type.get("news", []) if item.citation_id in _news_citation_ids(ranked)],
                "citation_ids": _news_citation_ids(ranked),
            }
        if agent_id == "market_context":
            return _payload(agent_id, "macro, index proxy, and sector context", by_type, ("macro", "market"))
        if agent_id == "sentiment":
            return _payload(agent_id, "sentiment and relevant headline tone", by_type, ("sentiment", "news"))
        if agent_id == "fundamentals":
            return _payload(agent_id, "profile, ratios, and fundamental metrics", by_type, ("profile", "fundamentals"))
        if agent_id == "earnings":
            return _payload(agent_id, "earnings dates, history, estimates, and related headlines", by_type, ("earnings", "news", "fundamentals"))
        if agent_id == "sec_filings":
            return _payload(agent_id, "recent SEC filings and disclosure metadata", by_type, ("sec_filing",))
        if agent_id == "valuation":
            return _payload(agent_id, "valuation multiples and market context", by_type, ("fundamentals", "market", "profile"))
        if agent_id == "insider_institutional":
            return _payload(agent_id, "insider and institutional activity", by_type, ("insider", "sec_filing"))
        if agent_id == "risk":
            return _payload(agent_id, "cross-source risk evidence", by_type, ("sec_filing", "news", "fundamentals", "macro", "earnings", "market"))
        if agent_id in {"balanced_thesis", "research_synthesizer", "evidence_auditor"}:
            return {
                "agent_id": agent_id,
                "focus": "validated upstream agent outputs and citation registry",
                "citation_ids": [citation.id for citation in base_bundle.citations],
            }
        return {}


def _payload(
    agent_id: str,
    focus: str,
    by_type: dict[str, list[EvidenceItem]],
    source_types: tuple[str, ...],
) -> dict[str, Any]:
    items = [item for source_type in source_types for item in by_type.get(source_type, [])]
    return {
        "agent_id": agent_id,
        "focus": focus,
        "evidence_items": [_item_payload(item) for item in items],
        "citation_ids": [item.citation_id for item in items if item.citation_id],
    }


def _items_by_type(bundle: EvidenceBundle) -> dict[str, list[EvidenceItem]]:
    result: dict[str, list[EvidenceItem]] = {}
    for item in bundle.evidence:
        result.setdefault(item.source_type, []).append(item)
    return result


def _item_payload(item: EvidenceItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "source_type": item.source_type,
        "provider": item.provider,
        "title": item.title,
        "summary": item.summary,
        "url": item.url,
        "published_at": item.published_at.isoformat() if item.published_at else None,
        "citation_id": item.citation_id,
        "data": item.data,
        "warnings": item.warnings,
    }


def _item_to_news(item: EvidenceItem) -> dict[str, Any]:
    return {
        "title": item.title,
        "summary": item.summary,
        "url": item.url,
        "source": item.provider,
        "published_at": item.published_at,
        "citation_id": item.citation_id,
        **item.data,
    }


def _news_citation_ids(items: list[dict[str, Any]]) -> list[str]:
    result: list[str] = []
    for item in items:
        citation_id = item.get("citation_id")
        if isinstance(citation_id, str) and citation_id not in result:
            result.append(citation_id)
    return result
