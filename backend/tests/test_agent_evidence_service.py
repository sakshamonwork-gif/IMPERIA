"""Tests for agent-scoped evidence selection."""

from __future__ import annotations

from tradingagents.core.query.query_plan import QueryPlan
from tradingagents.services.agent_evidence_service import AgentEvidenceService
from tradingagents.services.evidence_service import EvidenceService


def test_news_agent_evidence_keeps_only_relevant_news(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
    bundle = EvidenceService().build_deep_evidence(
        QueryPlan(
            mode="deep",
            ticker="NVDA",
            company_name="NVIDIA Corporation",
            question="Why is NVDA moving today?",
            time_window="1d",
        )
    )

    packet = AgentEvidenceService().build_for_agent(
        "news_event",
        "Why is NVDA moving today?",
        "NVDA",
        "NVIDIA Corporation",
        "price_movement",
        bundle,
    )

    assert packet["agent_id"] == "news_event"
    assert packet["focus"]
    assert packet["citation_ids"]
    assert all("relevance_score" in item for item in packet["news"])


def test_market_context_evidence_includes_macro_items(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
    bundle = EvidenceService().build_deep_evidence(
        QueryPlan(mode="deep", ticker="AAPL", company_name="Apple Inc.", question="Macro impact on AAPL")
    )

    packet = AgentEvidenceService().build_for_agent(
        "market_context",
        "Macro impact on AAPL",
        "AAPL",
        "Apple Inc.",
        "macro_impact",
        bundle,
    )

    assert packet["agent_id"] == "market_context"
    assert any(item["source_type"] == "macro" for item in packet["evidence_items"])
