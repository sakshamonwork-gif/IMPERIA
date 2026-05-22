"""Internal schemas for specialized Deep Search agent outputs.

These schemas are intentionally stricter than the public API schemas. They
represent validated agent-internal contracts before DeepResearchService converts
outputs for the frontend.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class EvidenceClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim: str
    claim_type: str
    citation_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    reasoning: str = ""
    materiality: Literal["high", "medium", "low", "unknown"] = "unknown"


class GuardrailResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    passed: bool
    violations: list[str] = Field(default_factory=list)


class AgentLLMMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")

    used: bool = False
    provider: str | None = None
    model: str | None = None
    prompt_version: str | None = None
    fallback_reason: str | None = None


class BaseSpecialistAgentOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent_id: str
    agent_name: str
    task: str
    status: Literal["completed", "failed", "llm_fallback"] = "completed"

    summary: str
    key_findings: list[EvidenceClaim] = Field(default_factory=list)
    positive_signals: list[EvidenceClaim] = Field(default_factory=list)
    negative_signals: list[EvidenceClaim] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)

    confidence_score: int = Field(ge=0, le=100)
    citation_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    reasoning_mode: Literal["deterministic", "llm_reasoned", "llm_failed"] = "deterministic"
    llm: AgentLLMMetadata = Field(default_factory=AgentLLMMetadata)
    guardrails: GuardrailResult = Field(default_factory=lambda: GuardrailResult(passed=True))

    not_investment_advice: Literal[True] = True


class MaterialNewsEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    catalyst_type: Literal[
        "earnings",
        "guidance",
        "analyst_action",
        "legal_regulatory",
        "product",
        "macro",
        "management",
        "capital_return",
        "other",
    ] = "other"
    direction: Literal["positive", "negative", "mixed", "neutral", "unknown"] = "unknown"
    materiality_score: float = Field(ge=0, le=1)
    rationale: str
    citation_ids: list[str] = Field(default_factory=list)


class RiskItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    risk: str
    category: Literal[
        "market",
        "company",
        "valuation",
        "execution",
        "macro",
        "regulatory",
        "financial",
        "sentiment",
        "other",
    ] = "other"
    severity: Literal["high", "medium", "low", "unknown"] = "unknown"
    rationale: str
    citation_ids: list[str] = Field(default_factory=list)


class MaterialFiling(BaseModel):
    model_config = ConfigDict(extra="forbid")

    form_type: str
    filed_at: str = ""
    description: str = ""
    materiality: Literal["high", "medium", "low", "unknown"] = "unknown"
    citation_ids: list[str] = Field(default_factory=list)


class ThesisScenario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    thesis_summary: str = ""
    supporting_claims: list[EvidenceClaim] = Field(default_factory=list)
    key_assumptions: list[str] = Field(default_factory=list)
    risks_or_breakpoints: list[str] = Field(default_factory=list)
    citation_ids: list[str] = Field(default_factory=list)


class PriceActionAgentOutput(BaseSpecialistAgentOutput):
    model_config = ConfigDict(extra="forbid")

    price: float | None = None
    change_pct: float | None = None
    volume: float | None = None
    avg_volume: float | None = None
    relative_volume: float | None = None
    unusual_movement_flag: bool = False
    movement_direction: Literal["up", "down", "flat", "unknown"] = "unknown"
    movement_explanation: str = ""


class NewsAgentOutput(BaseSpecialistAgentOutput):
    model_config = ConfigDict(extra="forbid")

    news_item_count: int = Field(default=0, ge=0)
    material_events: list[MaterialNewsEvent] = Field(default_factory=list)


class MarketContextAgentOutput(BaseSpecialistAgentOutput):
    model_config = ConfigDict(extra="forbid")

    fed_funds_rate: float | None = None
    cpi_yoy: float | None = None
    gdp_growth: float | None = None
    unemployment_rate: float | None = None
    ten_year_yield: float | None = None
    market_context: str = ""


class SentimentAgentOutput(BaseSpecialistAgentOutput):
    model_config = ConfigDict(extra="forbid")

    sentiment_label: str = "unknown"
    sentiment_score: float | None = Field(default=None, ge=-1, le=1)
    signal_count: int = Field(default=0, ge=0)
    sentiment_explanation: str = ""


class FundamentalsAgentOutput(BaseSpecialistAgentOutput):
    model_config = ConfigDict(extra="forbid")

    pe_ratio: float | None = None
    forward_pe: float | None = None
    market_cap: float | None = None
    revenue: float | None = None
    profit_margin: float | None = None
    revenue_growth: float | None = None
    eps: float | None = None
    debt_to_equity: float | None = None


class EarningsAgentOutput(BaseSpecialistAgentOutput):
    model_config = ConfigDict(extra="forbid")

    beats: int = Field(default=0, ge=0)
    misses: int = Field(default=0, ge=0)
    next_earnings_date: str | None = None
    earnings_history_count: int = Field(default=0, ge=0)
    earnings_trend: Literal["positive", "negative", "mixed", "unknown"] = "unknown"


class FilingsAgentOutput(BaseSpecialistAgentOutput):
    model_config = ConfigDict(extra="forbid")

    filing_count: int = Field(default=0, ge=0)
    material_filing_count: int = Field(default=0, ge=0)
    material_filings: list[MaterialFiling] = Field(default_factory=list)


class ValuationAgentOutput(BaseSpecialistAgentOutput):
    model_config = ConfigDict(extra="forbid")

    pe_ratio: float | None = None
    forward_pe: float | None = None
    price_to_sales: float | None = None
    price_to_book: float | None = None
    ev_to_ebitda: float | None = None
    valuation_context: str = ""


class InsiderInstitutionalAgentOutput(BaseSpecialistAgentOutput):
    model_config = ConfigDict(extra="forbid")

    transaction_count: int = Field(default=0, ge=0)
    buy_count: int = Field(default=0, ge=0)
    sell_count: int = Field(default=0, ge=0)
    institutional_summary: str = ""


class ResearchFactorsAgentOutput(BaseSpecialistAgentOutput):
    model_config = ConfigDict(extra="forbid")

    low_confidence_agents: list[str] = Field(default_factory=list)
    warning_agents: list[str] = Field(default_factory=list)
    uncovered_areas: list[str] = Field(default_factory=list)
    what_to_verify_next: list[str] = Field(default_factory=list)


class RiskAgentOutput(BaseSpecialistAgentOutput):
    model_config = ConfigDict(extra="forbid")

    top_risks: list[RiskItem] = Field(default_factory=list)
    total_risks_identified: int = Field(default=0, ge=0)


class BalancedThesisAgentOutput(BaseSpecialistAgentOutput):
    model_config = ConfigDict(extra="forbid")

    bull_case: ThesisScenario = Field(default_factory=ThesisScenario)
    base_case: ThesisScenario = Field(default_factory=ThesisScenario)
    bear_case: ThesisScenario = Field(default_factory=ThesisScenario)
    balanced_takeaway: str = ""


class ResearchSynthesizerAgentOutput(BaseSpecialistAgentOutput):
    model_config = ConfigDict(extra="forbid")

    executive_summary: str
    direct_answer: str = ""
    what_happened: str
    price_action: str = ""
    why_it_matters: str
    news_catalysts: list[dict[str, Any]] = Field(default_factory=list)
    fundamentals_context: str = ""
    macro_context: str = ""
    earnings_context: str = ""
    filings_context: str = ""
    key_risks: list[str] = Field(default_factory=list)
    bull_case: str | dict[str, Any]
    base_case: str | dict[str, Any]
    bear_case: str | dict[str, Any]
    final_research_summary: str
    citations_used: list[str] = Field(default_factory=list)
    key_drivers: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    what_to_watch_next: list[str] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)


class EvidenceAuditorAgentOutput(BaseSpecialistAgentOutput):
    model_config = ConfigDict(extra="forbid")

    fabricated_citation_ids: list[str] = Field(default_factory=list)
    advice_language_violations: list[str] = Field(default_factory=list)
    final_answer_safe: bool = False
    recommended_action: Literal["release", "redact_and_release", "reject_and_regenerate"] = "reject_and_regenerate"
    data_quality: Literal["high", "partial", "low", "unknown"] = "unknown"
    citation_coverage: float = Field(default=0.0, ge=0, le=1)
    failed_providers: list[str] = Field(default_factory=list)


AGENT_OUTPUT_SCHEMAS: dict[str, type[BaseSpecialistAgentOutput]] = {
    "price_action": PriceActionAgentOutput,
    "news_event": NewsAgentOutput,
    "market_context": MarketContextAgentOutput,
    "sentiment": SentimentAgentOutput,
    "fundamentals": FundamentalsAgentOutput,
    "earnings": EarningsAgentOutput,
    "sec_filings": FilingsAgentOutput,
    "valuation": ValuationAgentOutput,
    "insider_institutional": InsiderInstitutionalAgentOutput,
    "research_factors": ResearchFactorsAgentOutput,
    "risk": RiskAgentOutput,
    "balanced_thesis": BalancedThesisAgentOutput,
    "research_synthesizer": ResearchSynthesizerAgentOutput,
    "evidence_auditor": EvidenceAuditorAgentOutput,
}


__all__ = [
    "AgentLLMMetadata",
    "AGENT_OUTPUT_SCHEMAS",
    "BalancedThesisAgentOutput",
    "BaseSpecialistAgentOutput",
    "EarningsAgentOutput",
    "EvidenceAuditorAgentOutput",
    "EvidenceClaim",
    "FilingsAgentOutput",
    "FundamentalsAgentOutput",
    "GuardrailResult",
    "InsiderInstitutionalAgentOutput",
    "MarketContextAgentOutput",
    "MaterialFiling",
    "MaterialNewsEvent",
    "NewsAgentOutput",
    "PriceActionAgentOutput",
    "ResearchFactorsAgentOutput",
    "ResearchSynthesizerAgentOutput",
    "RiskAgentOutput",
    "RiskItem",
    "SentimentAgentOutput",
    "ThesisScenario",
    "ValuationAgentOutput",
]
