"""QueryPlan: the typed input to EvidenceService and agent routing."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class QueryPlan(BaseModel):
    """Structured plan produced by the query router, consumed by EvidenceService."""

    model_config = ConfigDict(extra="forbid")

    mode: Literal["fast", "deep"] = "fast"
    intent: str = "general"
    ticker: str
    company_name: str | None = None
    question: str
    time_window: str = "1mo"
    required_sources: list[str] = Field(default_factory=list)
    resolved: bool = False
