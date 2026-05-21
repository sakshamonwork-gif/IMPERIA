"""Agent specifications for the Phase 9 specialist-agent architecture.

This registry is declarative. Runtime behavior is not changed until
ExpertAgentRuntime explicitly consumes these specs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from pydantic import BaseModel

from tradingagents.core.agents.registry import AGENT_DISPLAY_NAMES, AGENT_FUNCTIONS
from tradingagents.schemas.agents import (
    BalancedThesisAgentOutput,
    EarningsAgentOutput,
    EvidenceAuditorAgentOutput,
    FilingsAgentOutput,
    FundamentalsAgentOutput,
    InsiderInstitutionalAgentOutput,
    MarketContextAgentOutput,
    NewsAgentOutput,
    PriceActionAgentOutput,
    ResearchFactorsAgentOutput,
    ResearchSynthesizerAgentOutput,
    RiskAgentOutput,
    SentimentAgentOutput,
    ValuationAgentOutput,
)


DeterministicRunner = Callable[[dict[str, Any], dict[str, dict[str, Any]] | None], dict[str, Any]]


@dataclass(frozen=True)
class AgentSpec:
    agent_id: str
    agent_name: str
    task: str
    prompt_version: str
    output_schema: type[BaseModel]
    deterministic_runner: DeterministicRunner
    allowed_source_types: tuple[str, ...]
    allow_llm_reasoning: bool = True
    llm_reasoning_enabled_by_default: bool = True
    requires_claim_citations: bool = True
    min_citations_for_material_claims: int = 1
    user_facing_name: str | None = None


AGENT_ORDER: tuple[str, ...] = (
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
)


_PROMPT_VERSION = "phase9.v1"


def _spec(
    *,
    agent_id: str,
    agent_name: str,
    task: str,
    output_schema: type[BaseModel],
    allowed_source_types: tuple[str, ...],
    allow_llm_reasoning: bool = True,
    llm_reasoning_enabled_by_default: bool = True,
    requires_claim_citations: bool = True,
    min_citations_for_material_claims: int = 1,
) -> AgentSpec:
    return AgentSpec(
        agent_id=agent_id,
        agent_name=agent_name,
        task=task,
        prompt_version=_PROMPT_VERSION,
        output_schema=output_schema,
        deterministic_runner=AGENT_FUNCTIONS[agent_id],
        allowed_source_types=allowed_source_types,
        allow_llm_reasoning=allow_llm_reasoning,
        llm_reasoning_enabled_by_default=llm_reasoning_enabled_by_default,
        requires_claim_citations=requires_claim_citations,
        min_citations_for_material_claims=min_citations_for_material_claims,
        user_facing_name=AGENT_DISPLAY_NAMES.get(agent_id, agent_name),
    )


AGENT_SPECS: dict[str, AgentSpec] = {
    "price_action": _spec(
        agent_id="price_action",
        agent_name="Price Action Agent",
        task="price_action_analysis",
        output_schema=PriceActionAgentOutput,
        allowed_source_types=("market", "chart", "quote"),
    ),
    "news_event": _spec(
        agent_id="news_event",
        agent_name="News Agent",
        task="news_event_analysis",
        output_schema=NewsAgentOutput,
        allowed_source_types=("news", "web"),
    ),
    "market_context": _spec(
        agent_id="market_context",
        agent_name="Macro & Market Agent",
        task="market_context_analysis",
        output_schema=MarketContextAgentOutput,
        allowed_source_types=("macro", "market", "news"),
    ),
    "sentiment": _spec(
        agent_id="sentiment",
        agent_name="Sentiment Agent",
        task="sentiment_analysis",
        output_schema=SentimentAgentOutput,
        allowed_source_types=("sentiment", "news", "market"),
    ),
    "fundamentals": _spec(
        agent_id="fundamentals",
        agent_name="Fundamentals Agent",
        task="fundamentals_analysis",
        output_schema=FundamentalsAgentOutput,
        allowed_source_types=("fundamentals", "profile"),
    ),
    "earnings": _spec(
        agent_id="earnings",
        agent_name="Earnings Agent",
        task="earnings_analysis",
        output_schema=EarningsAgentOutput,
        allowed_source_types=("earnings", "fundamentals", "news"),
    ),
    "sec_filings": _spec(
        agent_id="sec_filings",
        agent_name="Filings Agent",
        task="sec_filings_analysis",
        output_schema=FilingsAgentOutput,
        allowed_source_types=("filings", "sec"),
    ),
    "valuation": _spec(
        agent_id="valuation",
        agent_name="Valuation Agent",
        task="valuation_analysis",
        output_schema=ValuationAgentOutput,
        allowed_source_types=("fundamentals", "market", "profile"),
    ),
    "insider_institutional": _spec(
        agent_id="insider_institutional",
        agent_name="Insider & Institutional Agent",
        task="insider_institutional_analysis",
        output_schema=InsiderInstitutionalAgentOutput,
        allowed_source_types=("insider", "institutional", "filings"),
    ),
    "research_factors": _spec(
        agent_id="research_factors",
        agent_name="Research Factors Agent",
        task="research_factors_analysis",
        output_schema=ResearchFactorsAgentOutput,
        allowed_source_types=("fundamentals", "market", "macro", "news"),
    ),
    "risk": _spec(
        agent_id="risk",
        agent_name="Risk Agent",
        task="risk_analysis",
        output_schema=RiskAgentOutput,
        allowed_source_types=("news", "macro", "fundamentals", "filings", "earnings", "market"),
    ),
    "balanced_thesis": _spec(
        agent_id="balanced_thesis",
        agent_name="Scenario Agent",
        task="balanced_thesis",
        output_schema=BalancedThesisAgentOutput,
        allowed_source_types=("agent_outputs",),
    ),
    "research_synthesizer": _spec(
        agent_id="research_synthesizer",
        agent_name="Research Synthesizer Agent",
        task="research_synthesis",
        output_schema=ResearchSynthesizerAgentOutput,
        allowed_source_types=("agent_outputs", "citations"),
    ),
    "evidence_auditor": _spec(
        agent_id="evidence_auditor",
        agent_name="Evidence Auditor",
        task="evidence_audit",
        output_schema=EvidenceAuditorAgentOutput,
        allowed_source_types=("citations", "agent_outputs"),
        allow_llm_reasoning=False,
        llm_reasoning_enabled_by_default=False,
    ),
}


__all__ = ["AGENT_ORDER", "AGENT_SPECS", "AgentSpec", "DeterministicRunner"]
