"""API request and response models for IMPERIA backend routes.

These are HTTP boundary models -- separate from the domain schemas in
tradingagents/schemas/research.py which govern internal data flow.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(..., min_length=1, max_length=2000)
    ticker: str | None = None
    mode: Literal["fast", "deep", "deep_search"] = "fast"
    time_window: str = "1mo"


class ResearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticker: str = Field(..., min_length=1, max_length=10)
    question: str | None = None
    time_window: str = "1mo"
    mode: Literal["fast", "deep"] = "deep"


class CompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tickers: list[str] = Field(..., min_length=2, max_length=5)
    question: str = ""


class ScreenerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(..., min_length=1, max_length=500)
    max_results: int = Field(default=10, ge=1, le=50)


class WatchlistAddRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticker: str = Field(..., min_length=1, max_length=10)
    # Explicitly forbidden fields -- watchlist is ticker-only
    # (Pydantic extra="forbid" enforces this at the boundary)
