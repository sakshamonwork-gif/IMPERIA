"""Agent Registry for IMPERIA specialized research agents.

Maps agent IDs to their run() callables and provides the canonical
Deep Search execution order.
"""

from __future__ import annotations

from typing import Any, Callable

from . import impl
from .impl import (
    balanced_thesis_agent,
    earnings_agent,
    evidence_auditor_agent,
    fundamentals_agent,
    insider_institutional_agent,
    market_context_agent,
    news_event_agent,
    price_action_agent,
    research_factors_agent,
    research_synthesizer_agent,
    risk_agent,
    sec_filings_agent,
    sentiment_agent,
    valuation_agent,
)

# Canonical map from agent_id to run() callable.
# All run() functions share the signature:
#   run(bundle: dict, upstream: dict | None) -> dict
AGENT_FUNCTIONS: dict[str, Callable[..., dict[str, Any]]] = {
    "price_action": price_action_agent.run,
    "news_event": news_event_agent.run,
    "market_context": market_context_agent.run,
    "sentiment": sentiment_agent.run,
    "fundamentals": fundamentals_agent.run,
    "earnings": earnings_agent.run,
    "sec_filings": sec_filings_agent.run,
    "valuation": valuation_agent.run,
    "insider_institutional": insider_institutional_agent.run,
    "research_factors": research_factors_agent.run,
    "risk": risk_agent.run,
    "balanced_thesis": balanced_thesis_agent.run,
    "research_synthesizer": research_synthesizer_agent.run,
    "evidence_auditor": evidence_auditor_agent.run,
}

# User-facing display names for each agent_id.
AGENT_DISPLAY_NAMES: dict[str, str] = {
    "price_action": "Price Action Agent",
    "news_event": "News Agent",
    "market_context": "Macro & Market Agent",
    "sentiment": "Sentiment Agent",
    "fundamentals": "Fundamentals Agent",
    "earnings": "Earnings Agent",
    "sec_filings": "Filings Agent",
    "valuation": "Valuation Agent",
    "insider_institutional": "Insider & Institutional Agent",
    "research_factors": "Research Factors Agent",
    "risk": "Risk Agent",
    "balanced_thesis": "Scenario Agent",
    "research_synthesizer": "Final Report Agent",
    "evidence_auditor": "Evidence Auditor",
}

# Default Deep Search execution order.
# This is the ONLY valid order for Deep Search.
# research_synthesizer always runs second-to-last.
# evidence_auditor always runs last.
_DEFAULT_ORDER: list[str] = [
    "price_action",           # 1 -- immediate market signal
    "news_event",             # 2 -- headline catalysts
    "market_context",         # 3 -- macro & sector backdrop
    "sentiment",              # 4 -- market/social sentiment
    "fundamentals",           # 5 -- financial metrics
    "earnings",               # 6 -- earnings history & catalysts
    "sec_filings",            # 7 -- regulatory disclosures
    "valuation",              # 8 -- valuation multiples
    "insider_institutional",  # 9 -- insider/institutional activity
    "research_factors",       # 10 -- cross-agent gap analysis
    "risk",                   # 11 -- risk synthesis
    "balanced_thesis",        # 12 -- scenario framework
    "research_synthesizer",   # 13 -- final narrative (LLM-patchable)
    "evidence_auditor",       # 14 -- always last, never LLM-patched
]


class AgentRegistry:
    """Registry for looking up and listing specialized research agents."""

    def get_agent(self, agent_id: str) -> Callable[..., dict[str, Any]]:
        """Return the run() callable for the given agent_id.

        Raises KeyError if agent_id is not registered.
        """
        if agent_id not in AGENT_FUNCTIONS:
            raise KeyError(f"Unknown agent_id: {agent_id!r}. Registered: {list(AGENT_FUNCTIONS)}")
        return AGENT_FUNCTIONS[agent_id]

    def list_agents(self) -> list[str]:
        """Return all registered agent IDs."""
        return list(AGENT_FUNCTIONS.keys())

    def display_name(self, agent_id: str) -> str:
        """Return the user-facing display name for an agent_id."""
        return AGENT_DISPLAY_NAMES.get(agent_id, agent_id)

    def default_deep_search_order(self) -> list[str]:
        """Return the canonical Deep Search agent execution order.

        research_synthesizer is always second-to-last.
        evidence_auditor is always last and never LLM-patched.
        """
        return list(_DEFAULT_ORDER)

    def is_llm_patchable(self, agent_id: str) -> bool:
        """Return True if the agent may receive LLM refinement.

        evidence_auditor is never LLM-patched -- it must remain deterministic.
        """
        return agent_id != "evidence_auditor"
