"""Invariant tests: Deep Search must never be a generic LLM call.

These tests verify the architectural constraint:
  user question -> ... -> ExpertAgentRuntime -> 14 agents -> synthesizer -> auditor

No deep-mode request may complete without:
  - All 14 specialized agents running
  - agent_outputs dict being populated
  - agent_trace being populated
  - research_synthesizer agent output present
  - evidence_auditor agent output present (always last)
  - not_investment_advice = True in every output

These tests do NOT test LLM behavior -- they test the structural invariant.
"""

from __future__ import annotations

import importlib

import pytest

from tradingagents.core.agents.registry import AgentRegistry
from tradingagents.core.query.query_plan import QueryPlan
from tradingagents.core.research.expert_agent_runtime import ExpertAgentRuntime
from tradingagents.services.evidence_service import EvidenceService


@pytest.fixture(autouse=True)
def demo_and_no_llm(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "none")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)


@pytest.fixture
def nvda_bundle():
    svc = EvidenceService()
    plan = QueryPlan(mode="deep", ticker="NVDA", question="Deep research on NVDA")
    return svc.build_deep_evidence(plan)


class TestDeepSearchPipelineInvariant:
    """The pipeline must always run all 14 agents -- no shortcuts."""

    _REQUIRED_AGENTS = [
        "price_action", "news_event", "market_context", "sentiment",
        "fundamentals", "earnings", "sec_filings", "valuation",
        "insider_institutional", "research_factors", "risk",
        "balanced_thesis", "research_synthesizer", "evidence_auditor",
    ]

    def test_all_14_agents_run_regardless_of_llm(self, nvda_bundle):
        runtime = ExpertAgentRuntime()
        result = runtime.run(question="Deep NVDA research", ticker="NVDA", evidence_bundle=nvda_bundle)
        for agent_id in self._REQUIRED_AGENTS:
            assert agent_id in result["agent_outputs"], f"Agent not in outputs: {agent_id}"

    def test_evidence_auditor_always_last_in_trace(self, nvda_bundle):
        runtime = ExpertAgentRuntime()
        result = runtime.run(question="Test", ticker="NVDA", evidence_bundle=nvda_bundle)
        agent_events = [e for e in result["agent_trace"] if e.get("agent_id") == "evidence_auditor"]
        assert len(agent_events) >= 1
        last_agent_event = [e for e in result["agent_trace"] if e.get("agent_id")][-1]
        assert last_agent_event["agent_id"] == "evidence_auditor"

    def test_synthesizer_runs_before_auditor(self, nvda_bundle):
        runtime = ExpertAgentRuntime()
        result = runtime.run(question="Test", ticker="NVDA", evidence_bundle=nvda_bundle)
        trace = result["agent_trace"]
        agent_ids_in_order = [e["agent_id"] for e in trace if e.get("agent_id") and e["event"] == "agent_started"]
        synth_idx = next((i for i, a in enumerate(agent_ids_in_order) if a == "research_synthesizer"), -1)
        audit_idx = next((i for i, a in enumerate(agent_ids_in_order) if a == "evidence_auditor"), -1)
        assert synth_idx != -1, "research_synthesizer not started"
        assert audit_idx != -1, "evidence_auditor not started"
        assert synth_idx < audit_idx

    def test_final_report_is_synthesizer_not_generic_llm(self, nvda_bundle):
        runtime = ExpertAgentRuntime()
        result = runtime.run(question="Test", ticker="NVDA", evidence_bundle=nvda_bundle)
        final = result["final_report"]
        # The final report must come from a named Research Synthesizer Agent
        assert "research_synthesis" in (final.get("task") or ""), \
            "final_report.task must be research_synthesis -- not a generic LLM call"

    def test_audit_result_present_and_structured(self, nvda_bundle):
        runtime = ExpertAgentRuntime()
        result = runtime.run(question="Test", ticker="NVDA", evidence_bundle=nvda_bundle)
        audit = result["audit_result"]
        assert "final_answer_safe" in audit
        assert "recommended_action" in audit
        assert audit["not_investment_advice"] is True

    def test_not_investment_advice_in_every_agent_output(self, nvda_bundle):
        runtime = ExpertAgentRuntime()
        result = runtime.run(question="Test", ticker="NVDA", evidence_bundle=nvda_bundle)
        for agent_id, output in result["agent_outputs"].items():
            assert output.get("not_investment_advice") is True, \
                f"not_investment_advice must be True in {agent_id} output"

    def test_top_level_not_investment_advice_true(self, nvda_bundle):
        runtime = ExpertAgentRuntime()
        result = runtime.run(question="Test", ticker="NVDA", evidence_bundle=nvda_bundle)
        assert result["not_investment_advice"] is True


class TestEvidenceServiceDecoupledFromRuntime:
    """EvidenceService must not import or call ExpertAgentRuntime."""

    def test_evidence_service_module_has_no_runtime_import(self):
        import tradingagents.services.evidence_service as mod
        source = open(mod.__file__).read()
        # Must not import the runtime -- docstring mentions are fine
        assert "from tradingagents.core.research.expert_agent_runtime import" not in source
        assert "import ExpertAgentRuntime" not in source

    def test_evidence_bundle_does_not_contain_agent_outputs(self):
        svc = EvidenceService()
        plan = QueryPlan(mode="deep", ticker="AAPL", question="Test")
        bundle = svc.build_deep_evidence(plan)
        dumped = bundle.model_dump()
        assert "agent_outputs" not in dumped
        assert "agent_trace" not in dumped
        assert "final_report" not in dumped


class TestAllAgentRunFunctionsArePureFunctions:
    """Each agent run() must accept (bundle, upstream) and return a dict."""

    def test_all_run_functions_accept_empty_upstream(self):
        from tradingagents.core.agents.registry import AGENT_FUNCTIONS
        minimal_bundle = {
            "ticker": "TEST",
            "company_name": "Test Corp",
            "query": "Test",
            "intent": "general",
            "window": "1mo",
            "quote": {},
            "news": [],
            "metrics": {},
            "filings": [],
            "earnings": {},
            "macro": {},
            "sectors": {},
            "peers": {},
            "sentiment": {},
            "form4": {},
            "citations": [],
            "warnings": [],
            "provider_metadata": [],
        }
        for agent_id, fn in AGENT_FUNCTIONS.items():
            result = fn(minimal_bundle, {})
            assert isinstance(result, dict), f"{agent_id}.run() must return dict"
            assert result.get("not_investment_advice") is True, f"{agent_id} missing NIA"

    def test_all_agents_survive_none_upstream(self):
        from tradingagents.core.agents.registry import AGENT_FUNCTIONS
        minimal_bundle = {
            "ticker": "TEST", "company_name": "Test", "query": "Test",
            "intent": "general", "window": "1d", "quote": {}, "news": [],
            "metrics": {}, "filings": [], "earnings": {}, "macro": {},
            "sectors": {}, "peers": {}, "sentiment": {}, "form4": {},
            "citations": [], "warnings": [], "provider_metadata": [],
        }
        for agent_id, fn in AGENT_FUNCTIONS.items():
            result = fn(minimal_bundle, None)
            assert isinstance(result, dict), f"{agent_id} crashed with None upstream"
