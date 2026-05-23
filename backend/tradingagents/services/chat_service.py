"""ChatService -- mode-aware research request router.

ChatService responsibilities:
  - Accept user request (question, ticker, mode)
  - Resolve ticker via TickerResolverService
  - Route via QueryRouter
  - Delegate mode="fast" to FastAnswerService
  - Delegate mode="deep" / mode="deep_search" to DeepResearchService
  - NEVER directly generate a DeepResearchResponse
  - NEVER bypass DeepResearchService for deep mode
  - NEVER bypass FastAnswerService for fast mode

The routing invariant is structural: ChatService cannot produce a
DeepResearchResponse by itself -- it can only obtain one from DeepResearchService.
"""

from __future__ import annotations

import logging
from typing import Any, Union

from tradingagents.core.query.query_router import QueryRouter
from tradingagents.schemas.research import DeepResearchResponse, FastAnswerResponse, FallbackResponse
from tradingagents.services.deep_research_service import DeepResearchService
from tradingagents.services.fast_answer_service import FastAnswerService
from tradingagents.services.ticker_resolver_service import resolve_ticker

logger = logging.getLogger(__name__)

_ROUTER = QueryRouter()
_FAST_SVC = FastAnswerService()
_DEEP_SVC = DeepResearchService()


class ChatService:
    """Routes research requests to Fast Answer or Deep Search."""

    def __init__(self) -> None:
        self._router = _ROUTER
        self._fast_svc = _FAST_SVC
        self._deep_svc = _DEEP_SVC

    def ask(
        self,
        question: str,
        ticker: str | None = None,
        mode: str = "fast",
        time_window: str = "1mo",
        emit_event: Any | None = None,
    ) -> Union[FastAnswerResponse, DeepResearchResponse, FallbackResponse]:
        """Process a research question and return a structured response.

        Args:
            question: User question string.
            ticker: Optional pre-specified ticker (may be in question text).
            mode: "fast" or "deep" (or "deep_search").
            time_window: Time window string.
            emit_event: Optional streaming callback.

        Returns:
            FastAnswerResponse for fast mode; DeepResearchResponse for deep mode; FallbackResponse for fallback.
        """
        # Resolve ticker from question text if not provided
        resolved = resolve_ticker(ticker) if ticker else None
        if not resolved:
            # Try to extract ticker from the question
            resolved = _extract_ticker_from_question(question)
        resolved_ticker = resolved.resolved_ticker if resolved and resolved.resolved_ticker else None
        resolved_company = resolved.company_name if resolved else ""

        if not resolved_ticker:
            from tradingagents.services.fallback_service import FallbackService

            return FallbackService().generate_fallback(
                question=question,
                ticker=None,
                company_name=resolved_company,
                intent="unresolved_ticker",
                failed_categories=["ticker_resolution", "quote", "profile", "news"],
            )

        # Route the question
        mode_hint = "deep" if mode in {"deep", "deep_search"} else "fast"
        route = self._router.route(
            question,
            ticker=resolved_ticker,
            mode_hint=mode_hint,
            company_name=resolved_company,
        )

        logger.debug(
            "chat_service_routing question=%r mode=%s resolved_mode=%s intent=%s ticker=%s",
            question[:60],
            mode,
            route.mode,
            route.intent,
            resolved_ticker,
        )

        # Delegate to the appropriate service
        if route.mode == "deep":
            return self._deep_svc.run(
                question=question,
                ticker=resolved_ticker,
                company_name=resolved_company,
                intent=route.intent,
                time_window=route.time_window,
                emit_event=emit_event,
            )
        else:
            return self._fast_svc.run(
                question=question,
                ticker=resolved_ticker,
                company_name=resolved_company,
                intent=route.intent,
                time_window=route.time_window,
            )


def _extract_ticker_from_question(question: str) -> Any:
    """Attempt to extract a ticker or company name from the question text.

    Resolution order:
    1. Uppercase ticker patterns (1-5 chars: NVDA, AAPL, AMD)
    2. Individual words as company-name lookup (Microsoft, NVIDIA, Tesla)
    3. Bigrams as company-name lookup (Advanced Micro, Meta Platforms)
    """
    import re

    # 1. Uppercase ticker patterns (strict: 1-5 alpha chars)
    matches = re.findall(r'\b([A-Z]{1,5})\b', question.upper())
    _skip = {"A", "I", "IT", "ON", "AT", "IN", "OR", "BE", "BY", "THE", "FOR",
              "IS", "NOT", "OF", "IF", "UP", "AI", "DO", "SO", "US", "AN", "NO",
              "WHY", "HOW", "WHAT", "WHEN", "WHERE", "WHO", "WILL", "CAN", "TO",
              "ITS", "MY", "ME", "DO", "GET", "SET", "NEW", "ALL", "AND", "NET",
              "NOW", "KEY", "TOP", "WAY", "BUY", "ASK", "BID", "LOW", "HIGH",
              "ETF", "CEO", "CFO", "COO", "GDP", "CPI", "IPO", "EPS", "PE",
              "WAR", "OIL", "SEC", "FED",
              "YOY", "QOQ", "YTD", "TTM"}
    for candidate in matches:
        if candidate not in _skip and len(candidate) >= 2:
            resolved = resolve_ticker(candidate)
            if resolved and resolved.resolved_ticker and resolved.resolved_ticker != "UNKNOWN":
                return resolved

    # 2. Scan individual words for company name matches
    words = re.findall(r'\b[A-Za-z][A-Za-z0-9&]+\b', question)
    for word in words:
        resolved = resolve_ticker(word)
        if resolved and resolved.resolved_ticker and resolved.resolved_ticker != "UNKNOWN":
            if resolved.confidence >= 0.8:
                return resolved

    # 3. Scan bigrams (two consecutive capitalized words)
    bigram_pattern = re.findall(r'\b([A-Z][a-z]+ [A-Z][a-z]+)\b', question)
    for bigram in bigram_pattern:
        resolved = resolve_ticker(bigram)
        if resolved and resolved.resolved_ticker and resolved.resolved_ticker != "UNKNOWN":
            return resolved

    return None
