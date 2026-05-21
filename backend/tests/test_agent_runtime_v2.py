"""Checkpoint 2 runtime tests for strict deterministic agent outputs."""

from __future__ import annotations

import pytest

from tradingagents.core.query.query_plan import QueryPlan
from tradingagents.core.research.expert_agent_runtime import ExpertAgentRuntime
from tradingagents.schemas.agents import AGENT_OUTPUT_SCHEMAS
from tradingagents.services.evidence_service import EvidenceService


@pytest.fixture(autouse=True)
def demo_no_llm(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "none")


def _bundle():
    return EvidenceService().build_deep_evidence(
        QueryPlan(mode="deep", ticker="NVDA", question="Deep research on NVDA")
    )


def test_runtime_returns_strict_schema_compatible_agent_outputs():
    result = ExpertAgentRuntime().run(
        question="Deep research on NVDA",
        ticker="NVDA",
        evidence_bundle=_bundle(),
    )
    for agent_id, schema in AGENT_OUTPUT_SCHEMAS.items():
        assert agent_id in result["agent_outputs"]
        schema.model_validate(result["agent_outputs"][agent_id])


def test_runtime_outputs_remain_deterministic_without_llm_calls():
    result = ExpertAgentRuntime().run(
        question="Deep research on NVDA",
        ticker="NVDA",
        evidence_bundle=_bundle(),
    )
    for output in result["agent_outputs"].values():
        assert output["reasoning_mode"] == "deterministic"
        assert output["llm"]["used"] is False
        assert output["not_investment_advice"] is True


def test_runtime_preserves_synthesizer_and_auditor_order():
    result = ExpertAgentRuntime().run(
        question="Deep research on NVDA",
        ticker="NVDA",
        evidence_bundle=_bundle(),
    )
    started = [event["agent_id"] for event in result["agent_trace"] if event["event"] == "agent_started"]
    assert started[-2] == "research_synthesizer"
    assert started[-1] == "evidence_auditor"
