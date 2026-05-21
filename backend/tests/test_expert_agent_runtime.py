"""Tests for ExpertAgentRuntime -- pipeline execution, trace, and result shape."""

from __future__ import annotations

import pytest

from tradingagents.core.query.query_plan import QueryPlan
from tradingagents.core.research.expert_agent_runtime import ExpertAgentRuntime
from tradingagents.schemas.research import EvidenceBundle
from tradingagents.services.evidence_service import EvidenceService


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    """All runtime tests run in demo mode -- no live API calls."""
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
    # Disable LLM refinement to keep tests deterministic
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "none")


@pytest.fixture
def aapl_bundle():
    svc = EvidenceService()
    plan = QueryPlan(
        mode="deep",
        intent="general",
        ticker="AAPL",
        company_name="Apple Inc.",
        question="Deep research on AAPL",
        time_window="1mo",
    )
    return svc.build_deep_evidence(plan)


@pytest.fixture
def runtime():
    return ExpertAgentRuntime()


class TestRuntimeRunReturnsShape:
    def test_returns_dict(self, runtime, aapl_bundle):
        result = runtime.run(
            question="Deep research on AAPL",
            ticker="AAPL",
            evidence_bundle=aapl_bundle,
        )
        assert isinstance(result, dict)

    def test_has_agent_outputs(self, runtime, aapl_bundle):
        result = runtime.run(question="Deep research on AAPL", ticker="AAPL", evidence_bundle=aapl_bundle)
        assert "agent_outputs" in result
        assert isinstance(result["agent_outputs"], dict)

    def test_has_agent_trace(self, runtime, aapl_bundle):
        result = runtime.run(question="Deep research on AAPL", ticker="AAPL", evidence_bundle=aapl_bundle)
        assert "agent_trace" in result
        assert isinstance(result["agent_trace"], list)

    def test_has_final_report(self, runtime, aapl_bundle):
        result = runtime.run(question="Deep research on AAPL", ticker="AAPL", evidence_bundle=aapl_bundle)
        assert "final_report" in result
        assert isinstance(result["final_report"], dict)

    def test_has_audit_result(self, runtime, aapl_bundle):
        result = runtime.run(question="Deep research on AAPL", ticker="AAPL", evidence_bundle=aapl_bundle)
        assert "audit_result" in result
        assert isinstance(result["audit_result"], dict)

    def test_not_investment_advice_always_true(self, runtime, aapl_bundle):
        result = runtime.run(question="Deep research on AAPL", ticker="AAPL", evidence_bundle=aapl_bundle)
        assert result["not_investment_advice"] is True

    def test_ticker_present_in_result(self, runtime, aapl_bundle):
        result = runtime.run(question="Deep research on AAPL", ticker="AAPL", evidence_bundle=aapl_bundle)
        assert result["ticker"] == "AAPL"

    def test_warnings_is_list(self, runtime, aapl_bundle):
        result = runtime.run(question="Deep research on AAPL", ticker="AAPL", evidence_bundle=aapl_bundle)
        assert isinstance(result["warnings"], list)

    def test_data_quality_is_string(self, runtime, aapl_bundle):
        result = runtime.run(question="Deep research on AAPL", ticker="AAPL", evidence_bundle=aapl_bundle)
        assert isinstance(result["data_quality"], str)
        assert result["data_quality"] in {"excellent", "good", "partial", "poor", "insufficient"}


class TestAllAgentsRun:
    _EXPECTED_14 = [
        "price_action", "news_event", "market_context", "sentiment",
        "fundamentals", "earnings", "sec_filings", "valuation",
        "insider_institutional", "research_factors", "risk",
        "balanced_thesis", "research_synthesizer", "evidence_auditor",
    ]

    def test_all_14_agents_produce_output(self, runtime, aapl_bundle):
        result = runtime.run(question="Test", ticker="AAPL", evidence_bundle=aapl_bundle)
        outputs = result["agent_outputs"]
        for agent_id in self._EXPECTED_14:
            assert agent_id in outputs, f"Missing output for: {agent_id}"

    def test_evidence_auditor_always_runs(self, runtime, aapl_bundle):
        result = runtime.run(question="Test", ticker="AAPL", evidence_bundle=aapl_bundle)
        assert "evidence_auditor" in result["agent_outputs"]

    def test_research_synthesizer_always_runs(self, runtime, aapl_bundle):
        result = runtime.run(question="Test", ticker="AAPL", evidence_bundle=aapl_bundle)
        assert "research_synthesizer" in result["agent_outputs"]

    def test_each_agent_output_has_not_investment_advice(self, runtime, aapl_bundle):
        result = runtime.run(question="Test", ticker="AAPL", evidence_bundle=aapl_bundle)
        for agent_id, output in result["agent_outputs"].items():
            assert output.get("not_investment_advice") is True, f"{agent_id} missing NIA flag"

    def test_each_agent_output_has_summary(self, runtime, aapl_bundle):
        result = runtime.run(question="Test", ticker="AAPL", evidence_bundle=aapl_bundle)
        for agent_id, output in result["agent_outputs"].items():
            assert "summary" in output, f"{agent_id} missing summary"


class TestAgentTrace:
    def test_trace_has_started_events(self, runtime, aapl_bundle):
        result = runtime.run(question="Test", ticker="AAPL", evidence_bundle=aapl_bundle)
        events = {e["event"] for e in result["agent_trace"]}
        assert "agent_started" in events

    def test_trace_has_completed_events(self, runtime, aapl_bundle):
        result = runtime.run(question="Test", ticker="AAPL", evidence_bundle=aapl_bundle)
        events = {e["event"] for e in result["agent_trace"]}
        assert "agent_completed" in events or "agent_failed" in events

    def test_trace_has_pipeline_completed(self, runtime, aapl_bundle):
        result = runtime.run(question="Test", ticker="AAPL", evidence_bundle=aapl_bundle)
        events = {e["event"] for e in result["agent_trace"]}
        assert "pipeline_completed" in events

    def test_trace_events_have_timestamps(self, runtime, aapl_bundle):
        result = runtime.run(question="Test", ticker="AAPL", evidence_bundle=aapl_bundle)
        for evt in result["agent_trace"]:
            assert "timestamp" in evt and evt["timestamp"]

    def test_trace_at_least_14_agent_events(self, runtime, aapl_bundle):
        result = runtime.run(question="Test", ticker="AAPL", evidence_bundle=aapl_bundle)
        agent_events = [e for e in result["agent_trace"] if e.get("agent_id")]
        assert len(agent_events) >= 14


class TestEmitEventCallback:
    def test_emit_event_called_per_agent(self, runtime, aapl_bundle):
        received = []

        def on_event(event_name: str, payload: dict):
            received.append(event_name)

        runtime.run(question="Test", ticker="AAPL", evidence_bundle=aapl_bundle, emit_event=on_event)
        assert "agent_started" in received
        assert "pipeline_completed" in received

    def test_emit_event_failure_does_not_crash_pipeline(self, runtime, aapl_bundle):
        def bad_callback(event_name, payload):
            raise RuntimeError("callback error")

        result = runtime.run(question="Test", ticker="AAPL", evidence_bundle=aapl_bundle, emit_event=bad_callback)
        assert result["not_investment_advice"] is True


class TestDeterministicWithoutLlm:
    def test_pipeline_completes_without_llm_keys(self, runtime, aapl_bundle, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
        result = runtime.run(question="Test", ticker="AAPL", evidence_bundle=aapl_bundle)
        assert len(result["agent_outputs"]) == 14

    def test_all_14_agents_produce_output_without_llm(self, runtime, aapl_bundle, monkeypatch):
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
        result = runtime.run(question="Test", ticker="AAPL", evidence_bundle=aapl_bundle)
        assert "evidence_auditor" in result["agent_outputs"]
        assert "research_synthesizer" in result["agent_outputs"]
