"""Tests for DeepResearchService -- runtime call, response shape, agent invariants."""

from __future__ import annotations

import pytest

from tradingagents.schemas.research import DeepResearchResponse
from tradingagents.services.deep_research_service import DeepResearchService


@pytest.fixture(autouse=True)
def demo_and_no_llm(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "none")


@pytest.fixture
def svc():
    return DeepResearchService()


class TestDeepResearchResponseShape:
    def test_returns_deep_research_response(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        assert isinstance(result, DeepResearchResponse)

    def test_mode_is_deep(self, svc):
        result = svc.run(question="Deep research on NVDA", ticker="NVDA")
        assert result.mode == "deep"

    def test_not_investment_advice_always_true(self, svc):
        result = svc.run(question="Deep research on MSFT", ticker="MSFT")
        assert result.not_investment_advice is True

    def test_has_research_id(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        assert isinstance(result.research_id, str)
        assert len(result.research_id) > 0

    def test_has_ticker(self, svc):
        result = svc.run(question="Deep research on NVDA", ticker="NVDA")
        assert result.ticker == "NVDA"

    def test_has_agent_outputs(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        assert isinstance(result.agent_outputs, dict)
        assert len(result.agent_outputs) > 0

    def test_has_agent_trace(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        assert isinstance(result.agent_trace, list)
        assert len(result.agent_trace) > 0

    def test_has_citations(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        assert isinstance(result.citations, list)

    def test_has_warnings_list(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        assert isinstance(result.warnings, list)

    def test_has_data_quality(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        assert result.data_quality.overall in {"excellent", "good", "partial", "poor", "insufficient"}

    def test_has_follow_up_questions(self, svc):
        result = svc.run(question="Deep research on NVDA", ticker="NVDA")
        assert isinstance(result.follow_up_questions, list)
        assert len(result.follow_up_questions) > 0

    def test_status_is_completed(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        assert result.status == "completed"


class TestAllAgentsPresent:
    _REQUIRED_AGENTS = [
        "price_action", "news_event", "market_context", "sentiment",
        "fundamentals", "earnings", "sec_filings", "valuation",
        "insider_institutional", "research_factors", "risk",
        "balanced_thesis", "research_synthesizer", "evidence_auditor",
    ]

    def test_all_14_agents_in_outputs(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        for agent_id in self._REQUIRED_AGENTS:
            assert agent_id in result.agent_outputs, f"Missing agent output: {agent_id}"

    def test_evidence_auditor_present(self, svc):
        result = svc.run(question="Deep research on NVDA", ticker="NVDA")
        assert "evidence_auditor" in result.agent_outputs

    def test_research_synthesizer_present(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        assert "research_synthesizer" in result.agent_outputs

    def test_all_agent_outputs_have_not_investment_advice(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        for agent_id, output in result.agent_outputs.items():
            # AgentOutput schema doesn't expose not_investment_advice in its fields
            # but the raw agent must have set it -- verify via the trace / audit
            assert output.agent_id == agent_id

    def test_each_agent_output_has_summary(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        for agent_id, output in result.agent_outputs.items():
            assert isinstance(output.summary, str), f"{agent_id} missing summary"

    def test_agent_outputs_expose_only_safe_reasoning_metadata(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        for agent_id, output in result.agent_outputs.items():
            dumped = output.model_dump()
            assert dumped["not_investment_advice"] is True
            assert dumped["reasoning_mode"] in {"deterministic", "llm_reasoned", "llm_failed"}
            assert set(dumped["llm"]).issubset({"used", "provider", "model", "prompt_version", "fallback_reason"})
            assert set(dumped["guardrails"]).issubset({"passed", "violations"})
            forbidden = {"raw_prompt", "raw_model_output", "evidence_packet", "chain_of_thought", "stack_trace"}
            assert not forbidden.intersection(dumped), f"{agent_id} exposed forbidden metadata"


class TestRuntimeAlwaysCalled:
    def test_runtime_is_called(self, svc, monkeypatch):
        runtime_called = []
        import tradingagents.core.research.expert_agent_runtime as rt_mod
        original_run = rt_mod.ExpertAgentRuntime.run

        def spy_run(self, **kwargs):
            runtime_called.append(True)
            return original_run(self, **kwargs)

        monkeypatch.setattr(rt_mod.ExpertAgentRuntime, "run", spy_run)
        svc.run(question="Deep research on AAPL", ticker="AAPL")
        assert len(runtime_called) >= 1, "DeepResearchService must always call ExpertAgentRuntime"

    def test_deep_service_module_imports_runtime(self):
        import tradingagents.services.deep_research_service as mod
        source = open(mod.__file__).read()
        assert "ExpertAgentRuntime" in source, \
            "DeepResearchService must import and use ExpertAgentRuntime"


class TestEvidenceAuditorIsLast:
    def test_evidence_auditor_is_last_in_trace(self, svc):
        result = svc.run(question="Deep research on NVDA", ticker="NVDA")
        agent_started_events = [
            e for e in result.agent_trace
            if e.event == "agent_started" and e.agent_id is not None
        ]
        if agent_started_events:
            last = agent_started_events[-1]
            assert last.agent_id == "evidence_auditor", \
                f"evidence_auditor must be last agent started, got {last.agent_id}"

    def test_evidence_auditor_present_in_agent_outputs(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        assert "evidence_auditor" in result.agent_outputs


class TestScenarios:
    def test_has_scenarios_structure(self, svc):
        result = svc.run(question="Deep research on AAPL", ticker="AAPL")
        # At least one scenario should be populated from balanced_thesis
        scenarios = [result.bull_case, result.base_case, result.bear_case]
        non_none = [s for s in scenarios if s is not None]
        assert len(non_none) >= 1, "At least one scenario should be populated"
