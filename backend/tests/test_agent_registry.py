"""Tests for AgentRegistry -- agent lookup, ordering, and display names."""

from __future__ import annotations

import pytest

from tradingagents.core.agents.registry import AGENT_FUNCTIONS, AgentRegistry

_EXPECTED_14 = [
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


@pytest.fixture
def registry():
    return AgentRegistry()


class TestRegistryContents:
    def test_has_exactly_14_agents(self, registry):
        assert len(registry.list_agents()) == 14

    def test_all_expected_agent_ids_present(self, registry):
        registered = set(registry.list_agents())
        for agent_id in _EXPECTED_14:
            assert agent_id in registered, f"Missing agent: {agent_id}"

    def test_all_agents_are_callable(self, registry):
        for agent_id in registry.list_agents():
            fn = registry.get_agent(agent_id)
            assert callable(fn), f"{agent_id} is not callable"

    def test_get_agent_raises_for_unknown_id(self, registry):
        with pytest.raises(KeyError):
            registry.get_agent("nonexistent_agent")

    def test_agent_functions_dict_matches_registry(self, registry):
        for agent_id in _EXPECTED_14:
            assert agent_id in AGENT_FUNCTIONS


class TestDefaultDeepSearchOrder:
    def test_returns_list_of_14(self, registry):
        order = registry.default_deep_search_order()
        assert len(order) == 14

    def test_evidence_auditor_is_last(self, registry):
        order = registry.default_deep_search_order()
        assert order[-1] == "evidence_auditor"

    def test_research_synthesizer_is_second_to_last(self, registry):
        order = registry.default_deep_search_order()
        assert order[-2] == "research_synthesizer"

    def test_price_action_is_first(self, registry):
        order = registry.default_deep_search_order()
        assert order[0] == "price_action"

    def test_order_contains_all_14_agents(self, registry):
        order = set(registry.default_deep_search_order())
        for agent_id in _EXPECTED_14:
            assert agent_id in order

    def test_returns_new_list_each_call(self, registry):
        a = registry.default_deep_search_order()
        b = registry.default_deep_search_order()
        assert a == b
        assert a is not b  # independent copies


class TestDisplayNames:
    def test_display_name_returns_string(self, registry):
        for agent_id in registry.list_agents():
            name = registry.display_name(agent_id)
            assert isinstance(name, str) and len(name) > 0

    def test_evidence_auditor_display_name(self, registry):
        assert "Auditor" in registry.display_name("evidence_auditor")

    def test_research_synthesizer_display_name(self, registry):
        assert "Report" in registry.display_name("research_synthesizer") or \
               "Synth" in registry.display_name("research_synthesizer")

    def test_unknown_agent_returns_id_as_fallback(self, registry):
        assert registry.display_name("unknown_xyz") == "unknown_xyz"


class TestLlmPatchable:
    def test_evidence_auditor_not_patchable(self, registry):
        assert registry.is_llm_patchable("evidence_auditor") is False

    def test_research_synthesizer_is_patchable(self, registry):
        assert registry.is_llm_patchable("research_synthesizer") is True

    def test_all_agents_except_auditor_patchable(self, registry):
        for agent_id in registry.list_agents():
            if agent_id != "evidence_auditor":
                assert registry.is_llm_patchable(agent_id) is True
