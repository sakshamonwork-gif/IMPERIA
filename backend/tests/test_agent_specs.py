"""Tests for Phase 9 AgentSpec registry."""

from __future__ import annotations

from pydantic import BaseModel

from tradingagents.core.agents.registry import AgentRegistry
from tradingagents.core.agents.prompts import SYSTEM_PROMPT_BY_AGENT, system_prompt_for_agent
from tradingagents.core.agents.specs import AGENT_ORDER, AGENT_SPECS, AgentSpec


EXPECTED_14 = [
    "price_action",
    "news_event",
    "market_context",
    "sentiment",
    "fundamentals",
    "earnings",
    "sec_filings",
    "valuation",
    "insider_institutional",
    "research_factors",
    "risk",
    "balanced_thesis",
    "research_synthesizer",
    "evidence_auditor",
]


class TestAgentSpecs:
    def test_all_14_agent_ids_have_agent_spec(self):
        assert list(AGENT_SPECS) == EXPECTED_14
        assert tuple(EXPECTED_14) == AGENT_ORDER
        for agent_id in EXPECTED_14:
            assert isinstance(AGENT_SPECS[agent_id], AgentSpec)

    def test_agent_specs_match_existing_registry_order(self):
        assert list(AGENT_ORDER) == AgentRegistry().default_deep_search_order()

    def test_evidence_auditor_llm_reasoning_is_disabled(self):
        spec = AGENT_SPECS["evidence_auditor"]
        assert spec.allow_llm_reasoning is False
        assert spec.llm_reasoning_enabled_by_default is False

    def test_research_synthesizer_appears_before_evidence_auditor(self):
        order = list(AGENT_ORDER)
        assert order[-2] == "research_synthesizer"
        assert order[-1] == "evidence_auditor"

    def test_every_analytical_agent_has_allowed_source_types(self):
        for agent_id, spec in AGENT_SPECS.items():
            if agent_id != "evidence_auditor":
                assert spec.allowed_source_types, f"{agent_id} missing allowed_source_types"

    def test_every_spec_has_prompt_version(self):
        for agent_id, spec in AGENT_SPECS.items():
            assert spec.prompt_version, f"{agent_id} missing prompt_version"

    def test_every_spec_has_callable_deterministic_runner(self):
        for agent_id, spec in AGENT_SPECS.items():
            assert callable(spec.deterministic_runner), f"{agent_id} runner is not callable"

    def test_every_spec_has_pydantic_output_schema(self):
        for agent_id, spec in AGENT_SPECS.items():
            assert issubclass(spec.output_schema, BaseModel), f"{agent_id} schema must be Pydantic"

    def test_key_allowed_source_types_are_registered(self):
        assert AGENT_SPECS["price_action"].allowed_source_types == ("market", "chart", "quote")
        assert AGENT_SPECS["news_event"].allowed_source_types == ("news", "web")
        assert AGENT_SPECS["research_synthesizer"].allowed_source_types == ("agent_outputs", "citations")
        assert AGENT_SPECS["evidence_auditor"].allowed_source_types == ("citations", "agent_outputs")

    def test_llm_enabled_agents_have_prompt_templates(self):
        expected_prompt_agents = [
            agent_id
            for agent_id, spec in AGENT_SPECS.items()
            if spec.allow_llm_reasoning
        ]
        assert sorted(SYSTEM_PROMPT_BY_AGENT) == sorted(expected_prompt_agents)
        assert "evidence_auditor" not in SYSTEM_PROMPT_BY_AGENT

    def test_prompt_templates_include_safety_and_schema_rules(self):
        for agent_id in SYSTEM_PROMPT_BY_AGENT:
            prompt = system_prompt_for_agent(agent_id)
            assert "Analyze only the provided evidence packet" in prompt
            assert "Do not use outside knowledge" in prompt
            assert "Do not make price predictions" in prompt
            assert "Do not provide investment advice" in prompt
            assert "Do not instruct the user to buy, sell, or hold" in prompt
            assert "Return valid JSON only" in prompt
            assert "citation_ids from allowed_citation_ids" in prompt
            assert "Do not invent citation IDs" in prompt
            assert "Output must match the provided schema" in prompt
