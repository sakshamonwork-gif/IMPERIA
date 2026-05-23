"""Core Pydantic schemas for IMPERIA research requests and responses.

Every user-facing response schema enforces not_investment_advice=True.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Citation(BaseModel):
    """A single source citation attached to research evidence."""

    model_config = ConfigDict(extra="forbid")

    id: str
    source_type: str
    provider: str
    title: str | None = None
    url: str | None = None
    ticker: str | None = None
    published_at: datetime | None = None
    accessed_at: datetime = Field(default_factory=_utc_now)
    snippet: str | None = None


class EvidenceItem(BaseModel):
    """A discrete piece of research evidence from a single provider call."""

    model_config = ConfigDict(extra="forbid")

    id: str
    source_type: str
    provider: str
    ticker: str = ""
    title: str | None = None
    summary: str | None = None
    data: dict[str, Any] = Field(default_factory=dict)
    url: str | None = None
    published_at: datetime | None = None
    accessed_at: datetime = Field(default_factory=_utc_now)
    freshness: Literal["fresh", "stale", "unknown"] = "unknown"
    citation_id: str | None = None
    warnings: list[str] = Field(default_factory=list)


class DataQuality(BaseModel):
    """Data quality assessment for a research response."""

    model_config = ConfigDict(extra="forbid")

    overall: Literal["excellent", "good", "partial", "poor", "insufficient"] = "partial"
    missing_sources: list[str] = Field(default_factory=list)
    stale_sources: list[str] = Field(default_factory=list)
    provider_warnings: list[str] = Field(default_factory=list)
    auditor_notes: list[str] = Field(default_factory=list)
    # Frontend-expected fields
    providers_used: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    citation_coverage: float | None = None
    fabrication_risk: Literal["low", "medium", "high"] | None = None


class EvidenceBundle(BaseModel):
    """All collected evidence for a single research request, before agent processing."""

    model_config = ConfigDict(extra="forbid")

    ticker: str
    company_name: str = ""
    question: str
    intent: str = "unknown"
    time_window: str = "today"
    evidence: list[EvidenceItem] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    data_quality: DataQuality = Field(default_factory=DataQuality)


class ChartPayload(BaseModel):
    """A chart payload for the frontend rendering layer."""

    model_config = ConfigDict(extra="forbid")

    type: str
    title: str
    ticker: str | None = None
    data: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class MovementDriver(BaseModel):
    """A single identified driver of price or news movement."""

    model_config = ConfigDict(extra="forbid")

    label: str
    summary: str
    # Frontend-expected fields
    driver: str = ""
    direction: Literal["bullish", "bearish", "neutral"] = "neutral"
    magnitude: Literal["large", "moderate", "small"] = "moderate"
    evidence: list[str] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list)
    citation_ids: list[str] = Field(default_factory=list)


class Scenario(BaseModel):
    """A bull, base, or bear research scenario."""

    model_config = ConfigDict(extra="forbid")

    label: str
    summary: str
    # Frontend-expected fields
    thesis: str = ""
    key_factors: list[str] = Field(default_factory=list)
    drivers: list[str] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list)
    citation_ids: list[str] = Field(default_factory=list)


class FastAnswerResponse(BaseModel):
    """Structured response for Fast Answer mode.

    not_investment_advice is always True -- it cannot be overridden.
    """

    model_config = ConfigDict(extra="forbid")

    mode: Literal["fast"] = "fast"
    ticker: str | None = None
    company_name: str = ""
    question: str = ""
    answer: str = ""
    key_takeaways: list[str] = Field(default_factory=list)
    movement_drivers: list[MovementDriver] = Field(default_factory=list)
    charts: list[ChartPayload] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    scenarios: list[Scenario] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    data_quality: DataQuality = Field(default_factory=DataQuality)
    not_investment_advice: Literal[True] = True


class FallbackResponse(BaseModel):
    """Structured response when provider retrieval fails and LLM fallback is triggered."""

    model_config = ConfigDict(extra="forbid")

    mode: Literal["fallback"] = "fallback"
    ticker: str | None = None
    company_name: str = ""
    question: str = ""
    answer: str = ""
    key_takeaways: list[str] = Field(default_factory=list)
    what_to_verify: list[str] = Field(default_factory=list)
    data_gaps: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    data_quality: DataQuality = Field(default_factory=DataQuality)
    not_investment_advice: Literal[True] = True



class AgentTraceEvent(BaseModel):
    """A single event in the Deep Search agent execution trace."""

    model_config = ConfigDict(extra="forbid")

    event: str
    agent_id: str | None = None
    agent_name: str | None = None
    status: str = "unknown"
    message: str = ""
    timestamp: datetime = Field(default_factory=_utc_now)
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentOutput(BaseModel):
    """Output from a single specialized research agent."""

    model_config = ConfigDict(extra="forbid")

    agent_id: str
    agent_name: str
    status: Literal["completed", "failed", "cached", "skipped", "llm_fallback"] = "completed"
    task: str = ""
    summary: str = ""
    key_findings: list[str] = Field(default_factory=list)
    confidence: int = Field(default=0, ge=0, le=100)
    citations: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    reasoning_mode: Literal["deterministic", "llm_reasoned", "llm_failed"] = "deterministic"
    llm: dict[str, Any] = Field(default_factory=dict)
    guardrails: dict[str, Any] = Field(default_factory=dict)
    not_investment_advice: Literal[True] = True


class DeepResearchResponse(BaseModel):
    """Structured response for Deep Search mode.

    Contains all 14 specialized agent outputs, agent trace, cited evidence,
    bull/base/bear scenarios, and data quality assessment.

    not_investment_advice is always True -- it cannot be overridden.
    """

    model_config = ConfigDict(extra="forbid")

    mode: Literal["deep"] = "deep"
    research_id: str = ""
    ticker: str | None = None
    company_name: str = ""
    question: str = ""
    status: Literal["pending", "running", "completed", "failed"] = "completed"
    executive_summary: str = ""
    direct_answer: str = ""
    answer: str = ""
    what_happened: str = ""
    price_action: str = ""
    news_catalysts: list[dict[str, Any]] = Field(default_factory=list)
    fundamentals_context: str = ""
    macro_context: str = ""
    earnings_context: str = ""
    filings_context: str = ""
    key_drivers: list[MovementDriver] = Field(default_factory=list)
    agent_outputs: dict[str, AgentOutput] = Field(default_factory=dict)
    agent_trace: list[AgentTraceEvent] = Field(default_factory=list)
    bull_case: Scenario | None = None
    base_case: Scenario | None = None
    bear_case: Scenario | None = None
    risks: list[str] = Field(default_factory=list)
    what_to_watch_next: list[str] = Field(default_factory=list)
    charts: list[ChartPayload] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    data_quality: DataQuality = Field(default_factory=DataQuality)
    follow_up_questions: list[str] = Field(default_factory=list)
    not_investment_advice: Literal[True] = True
