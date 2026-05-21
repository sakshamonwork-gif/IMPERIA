"""Tests for IMPERIA research schemas."""

from __future__ import annotations

import pytest

from tradingagents.schemas.research import (
    AgentOutput,
    AgentTraceEvent,
    ChartPayload,
    Citation,
    DataQuality,
    DeepResearchResponse,
    EvidenceBundle,
    EvidenceItem,
    FastAnswerResponse,
    MovementDriver,
    Scenario,
)


class TestCitation:
    def test_required_fields(self):
        c = Citation(id="c_001", source_type="news", provider="yfinance")
        assert c.id == "c_001"
        assert c.source_type == "news"
        assert c.provider == "yfinance"

    def test_optional_fields_are_none(self):
        c = Citation(id="c_001", source_type="news", provider="yfinance")
        assert c.title is None
        assert c.url is None
        assert c.ticker is None
        assert c.snippet is None
        assert c.published_at is None

    def test_full_citation_serializes(self):
        c = Citation(
            id="c_001",
            source_type="news",
            provider="yfinance",
            ticker="AAPL",
            title="Apple Reports Strong Quarter",
            url="https://example.com/news",
            snippet="Apple beat estimates.",
        )
        data = c.model_dump()
        assert isinstance(data, dict)
        assert data["id"] == "c_001"
        assert data["ticker"] == "AAPL"
        assert data["title"] == "Apple Reports Strong Quarter"

    def test_accessed_at_has_default(self):
        c = Citation(id="c_001", source_type="news", provider="yfinance")
        assert c.accessed_at is not None


class TestChartPayload:
    def test_required_fields(self):
        chart = ChartPayload(type="price", title="NVDA 5-Day")
        assert chart.type == "price"
        assert chart.title == "NVDA 5-Day"

    def test_data_defaults_to_empty_dict(self):
        chart = ChartPayload(type="price", title="Test")
        assert chart.data == {}

    def test_full_chart_serializes_safely(self):
        chart = ChartPayload(
            type="price",
            title="NVDA 5-Day Price",
            ticker="NVDA",
            data={"prices": [100, 102, 105], "dates": ["2025-01-01"]},
            metadata={"interval": "5m"},
        )
        data = chart.model_dump()
        assert isinstance(data, dict)
        assert data["type"] == "price"
        assert data["data"]["prices"] == [100, 102, 105]
        assert data["metadata"]["interval"] == "5m"


class TestDataQuality:
    def test_default_is_partial(self):
        dq = DataQuality()
        assert dq.overall == "partial"

    def test_can_set_excellent(self):
        dq = DataQuality(overall="excellent")
        assert dq.overall == "excellent"

    def test_can_set_poor(self):
        dq = DataQuality(overall="poor")
        assert dq.overall == "poor"

    def test_lists_default_empty(self):
        dq = DataQuality()
        assert dq.missing_sources == []
        assert dq.stale_sources == []
        assert dq.provider_warnings == []
        assert dq.auditor_notes == []

    def test_invalid_overall_raises(self):
        with pytest.raises(Exception):
            DataQuality(overall="amazing")


class TestScenario:
    def test_basic_scenario(self):
        s = Scenario(label="Bull Case", summary="AI tailwinds support upside.")
        assert s.label == "Bull Case"
        assert s.summary == "AI tailwinds support upside."
        assert s.drivers == []
        assert s.citations == []


class TestMovementDriver:
    def test_basic_driver(self):
        d = MovementDriver(label="Earnings Beat", summary="Exceeded EPS estimates by 15%.")
        assert d.label == "Earnings Beat"
        assert d.evidence == []
        assert d.citations == []


class TestFastAnswerResponse:
    def test_not_investment_advice_defaults_to_true(self):
        resp = FastAnswerResponse()
        assert resp.not_investment_advice is True

    def test_cannot_set_nia_to_false(self):
        with pytest.raises(Exception):
            FastAnswerResponse(not_investment_advice=False)

    def test_mode_defaults_to_fast(self):
        resp = FastAnswerResponse()
        assert resp.mode == "fast"

    def test_cannot_set_mode_to_deep(self):
        with pytest.raises(Exception):
            FastAnswerResponse(mode="deep")

    def test_collections_default_empty(self):
        resp = FastAnswerResponse()
        assert resp.key_takeaways == []
        assert resp.citations == []
        assert resp.warnings == []
        assert resp.scenarios == []
        assert resp.charts == []
        assert resp.risks == []
        assert resp.movement_drivers == []
        assert resp.follow_up_questions == []

    def test_data_quality_defaults(self):
        resp = FastAnswerResponse()
        assert resp.data_quality.overall == "partial"

    def test_full_response_serializes(self):
        resp = FastAnswerResponse(
            ticker="NVDA",
            company_name="NVIDIA Corporation",
            question="Why is NVDA up?",
            answer="Evidence suggests AI demand is driving the move.",
            key_takeaways=["Strong GPU demand", "Datacenter beats estimates"],
        )
        data = resp.model_dump()
        assert data["not_investment_advice"] is True
        assert data["mode"] == "fast"
        assert data["ticker"] == "NVDA"
        assert len(data["key_takeaways"]) == 2

    def test_nia_field_is_true_in_serialized_dict(self):
        resp = FastAnswerResponse(answer="Some research text.")
        data = resp.model_dump()
        assert data["not_investment_advice"] is True


class TestDeepResearchResponse:
    def test_not_investment_advice_defaults_to_true(self):
        resp = DeepResearchResponse()
        assert resp.not_investment_advice is True

    def test_cannot_set_nia_to_false(self):
        with pytest.raises(Exception):
            DeepResearchResponse(not_investment_advice=False)

    def test_mode_defaults_to_deep(self):
        resp = DeepResearchResponse()
        assert resp.mode == "deep"

    def test_cannot_set_mode_to_fast(self):
        with pytest.raises(Exception):
            DeepResearchResponse(mode="fast")

    def test_agent_outputs_default_empty_dict(self):
        resp = DeepResearchResponse()
        assert resp.agent_outputs == {}

    def test_agent_trace_default_empty_list(self):
        resp = DeepResearchResponse()
        assert resp.agent_trace == []

    def test_scenarios_default_none(self):
        resp = DeepResearchResponse()
        assert resp.bull_case is None
        assert resp.base_case is None
        assert resp.bear_case is None

    def test_status_defaults_to_completed(self):
        resp = DeepResearchResponse()
        assert resp.status == "completed"

    def test_full_response_serializes(self):
        resp = DeepResearchResponse(
            ticker="AAPL",
            company_name="Apple Inc.",
            question="Deep research on AAPL",
            executive_summary="Comprehensive research completed.",
            bull_case=Scenario(
                label="Bull Case",
                summary="Services growth accelerating.",
                drivers=["AI integration", "App Store growth"],
            ),
        )
        data = resp.model_dump()
        assert data["not_investment_advice"] is True
        assert data["mode"] == "deep"
        assert data["bull_case"]["label"] == "Bull Case"

    def test_nia_field_is_true_in_serialized_dict(self):
        resp = DeepResearchResponse(ticker="MSFT")
        data = resp.model_dump()
        assert data["not_investment_advice"] is True


class TestAgentOutput:
    def test_required_fields(self):
        output = AgentOutput(agent_id="news_event", agent_name="News Agent")
        assert output.agent_id == "news_event"
        assert output.agent_name == "News Agent"
        assert output.status == "completed"
        assert output.confidence == 0
        assert output.key_findings == []

    def test_confidence_bounds(self):
        output = AgentOutput(agent_id="test", agent_name="Test", confidence=100)
        assert output.confidence == 100
        with pytest.raises(Exception):
            AgentOutput(agent_id="test", agent_name="Test", confidence=101)


class TestEvidenceBundle:
    def test_required_fields(self):
        bundle = EvidenceBundle(ticker="AAPL", question="Why is AAPL moving?")
        assert bundle.ticker == "AAPL"
        assert bundle.question == "Why is AAPL moving?"
        assert bundle.intent == "unknown"
        assert bundle.evidence == []
        assert bundle.citations == []
        assert bundle.warnings == []
