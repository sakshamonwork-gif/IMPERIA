"""Tests for deterministic-output adapters."""

from __future__ import annotations

from tradingagents.core.agents.adapters import (
    adapt_agent_output,
    to_news_output,
    to_price_action_output,
)
from tradingagents.core.agents.registry import AGENT_FUNCTIONS
from tradingagents.core.agents.specs import AGENT_ORDER


def _bundle() -> dict:
    return {
        "ticker": "AAPL",
        "company_name": "Apple Inc.",
        "query": "Why is AAPL moving?",
        "intent": "price_movement",
        "window": "1d",
        "quote": {"price": 195.0, "change_pct": 2.5, "volume": 300.0, "avg_volume": 100.0},
        "news": [{"title": "Apple earnings beat estimates", "summary": "Revenue exceeded estimates."}],
        "metrics": {
            "fundamentals": {"pe_ratio": 28.0, "market_cap": 3_000_000_000_000},
            "profile": {"name": "Apple Inc.", "sector": "Technology"},
        },
        "filings": [{"form_type": "10-Q", "filed_at": "2026-01-01", "description": "Quarterly report"}],
        "earnings": {"history": [{"actual": 2.0, "estimate": 1.8, "period": "Q1"}]},
        "macro": {"fed_funds_rate": 5.0, "cpi_yoy": 3.0},
        "sentiment": {"sentiment_label": "positive", "sentiment_score": 0.4},
        "form4": {"transactions": [{"transaction_type": "P", "person": "Insider", "shares": 10, "date": "2026-01-02"}]},
        "citations": [
            {"id": "c_market", "source_type": "market", "provider": "demo"},
            {"id": "c_news", "source_type": "news", "provider": "demo"},
            {"id": "c_fund", "source_type": "fundamentals", "provider": "demo"},
            {"id": "c_macro", "source_type": "macro", "provider": "demo"},
            {"id": "c_sent", "source_type": "sentiment", "provider": "demo"},
            {"id": "c_filing", "source_type": "sec_filing", "provider": "demo"},
            {"id": "c_insider", "source_type": "insider", "provider": "demo"},
            {"id": "c_earnings", "source_type": "earnings", "provider": "demo"},
        ],
        "warnings": [],
        "provider_metadata": [],
    }


def test_price_action_adapter_maps_quote_fields():
    raw = AGENT_FUNCTIONS["price_action"](_bundle(), {})
    output = to_price_action_output(raw, _bundle())
    assert output.agent_id == "price_action"
    assert output.price == 195.0
    assert output.change_pct == 2.5
    assert output.relative_volume == 3.0
    assert output.reasoning_mode == "deterministic"
    assert output.llm.used is False
    assert output.not_investment_advice is True


def test_news_adapter_maps_material_events():
    raw = AGENT_FUNCTIONS["news_event"](_bundle(), {})
    output = to_news_output(raw, _bundle())
    assert output.agent_id == "news_event"
    assert output.news_item_count == 1
    assert output.material_events
    assert output.material_events[0].citation_ids == ["c_news"]


def test_all_deterministic_agents_convert_to_strict_outputs():
    bundle = _bundle()
    upstream: dict[str, dict] = {}
    for agent_id in AGENT_ORDER:
        raw = AGENT_FUNCTIONS[agent_id](bundle, upstream)
        upstream[agent_id] = raw
        output = adapt_agent_output(agent_id, raw, bundle)
        dumped = output.model_dump()
        assert dumped["agent_id"] == agent_id
        assert dumped["not_investment_advice"] is True
        assert dumped["reasoning_mode"] == "deterministic"
        assert dumped["llm"]["used"] is False
        assert "citations" not in dumped


def test_adapter_recovers_from_missing_fields_without_crashing():
    output = adapt_agent_output("price_action", {}, _bundle())
    dumped = output.model_dump()
    assert dumped["agent_id"] == "price_action"
    assert dumped["not_investment_advice"] is True
    assert isinstance(dumped["warnings"], list)
