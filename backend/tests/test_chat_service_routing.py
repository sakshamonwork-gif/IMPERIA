"""Tests for ChatService routing invariants.

Critical checks:
  1. mode="fast" calls FastAnswerService.run(), not DeepResearchService.run()
  2. mode="deep" calls DeepResearchService.run(), not FastAnswerService.run()
  3. ChatService cannot directly produce a DeepResearchResponse
  4. Fast mode returns FastAnswerResponse
  5. Deep mode returns DeepResearchResponse
"""

from __future__ import annotations

import pytest

from tradingagents.schemas.research import DeepResearchResponse, FastAnswerResponse
from tradingagents.services.chat_service import ChatService


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "none")


@pytest.fixture
def svc():
    return ChatService()


class TestFastModeRouting:
    def test_fast_mode_returns_fast_answer_response(self, svc):
        result = svc.ask(question="What is AAPL's price?", ticker="AAPL", mode="fast")
        assert isinstance(result, FastAnswerResponse)

    def test_fast_mode_not_investment_advice(self, svc):
        result = svc.ask(question="Why is NVDA up?", ticker="NVDA", mode="fast")
        assert result.not_investment_advice is True

    def test_fast_mode_has_correct_schema_type(self, svc):
        result = svc.ask(question="News for MSFT", ticker="MSFT", mode="fast")
        assert result.mode == "fast"

    def test_fast_mode_does_not_call_runtime(self, svc, monkeypatch):
        """FastAnswerService must never call ExpertAgentRuntime."""
        runtime_called = []

        import tradingagents.core.research.expert_agent_runtime as rt_mod
        original_run = rt_mod.ExpertAgentRuntime.run

        def spy_run(self, **kwargs):
            runtime_called.append(True)
            return original_run(self, **kwargs)

        monkeypatch.setattr(rt_mod.ExpertAgentRuntime, "run", spy_run)
        svc.ask(question="What is AAPL price?", ticker="AAPL", mode="fast")
        assert runtime_called == [], "ExpertAgentRuntime.run must NOT be called in fast mode"

    def test_fast_mode_does_not_return_deep_research_response(self, svc):
        result = svc.ask(question="Quick summary of TSLA", ticker="TSLA", mode="fast")
        assert not isinstance(result, DeepResearchResponse)


class TestDeepModeRouting:
    def test_deep_mode_returns_deep_research_response(self, svc):
        result = svc.ask(question="Deep research on AAPL", ticker="AAPL", mode="deep")
        assert isinstance(result, DeepResearchResponse)

    def test_deep_search_mode_returns_deep_research_response(self, svc):
        result = svc.ask(question="Deep research on NVDA", ticker="NVDA", mode="deep_search")
        assert isinstance(result, DeepResearchResponse)

    def test_deep_mode_not_investment_advice(self, svc):
        result = svc.ask(question="Deep research on MSFT", ticker="MSFT", mode="deep")
        assert result.not_investment_advice is True

    def test_deep_mode_has_agent_outputs(self, svc):
        result = svc.ask(question="Deep research on AAPL", ticker="AAPL", mode="deep")
        assert isinstance(result, DeepResearchResponse)
        assert isinstance(result.agent_outputs, dict)
        assert len(result.agent_outputs) > 0

    def test_deep_mode_has_agent_trace(self, svc):
        result = svc.ask(question="Deep research on AAPL", ticker="AAPL", mode="deep")
        assert isinstance(result, DeepResearchResponse)
        assert isinstance(result.agent_trace, list)
        assert len(result.agent_trace) > 0

    def test_deep_mode_calls_runtime(self, svc, monkeypatch):
        """DeepResearchService MUST call ExpertAgentRuntime for every deep request."""
        runtime_called = []
        import tradingagents.core.research.expert_agent_runtime as rt_mod
        original_run = rt_mod.ExpertAgentRuntime.run

        def spy_run(self, **kwargs):
            runtime_called.append(True)
            return original_run(self, **kwargs)

        monkeypatch.setattr(rt_mod.ExpertAgentRuntime, "run", spy_run)
        svc.ask(question="Deep research on AAPL", ticker="AAPL", mode="deep")
        assert len(runtime_called) >= 1, "ExpertAgentRuntime.run MUST be called in deep mode"


class TestChatServiceDoesNotDirectlyProduceDeepResponse:
    def test_chat_service_has_no_deepresearchresponse_constructor_call(self):
        """ChatService source must not construct DeepResearchResponse directly."""
        import tradingagents.services.chat_service as mod
        source = open(mod.__file__).read()
        assert "DeepResearchResponse(" not in source, \
            "ChatService must not directly construct DeepResearchResponse -- delegate to DeepResearchService"

    def test_chat_service_delegates_via_deep_svc(self):
        """ChatService source must reference _deep_svc for deep requests."""
        import tradingagents.services.chat_service as mod
        source = open(mod.__file__).read()
        assert "self._deep_svc.run(" in source, \
            "ChatService must delegate deep requests via self._deep_svc"


class TestQueryRouter:
    def test_fast_question_routes_fast(self):
        from tradingagents.core.query.query_router import QueryRouter
        router = QueryRouter()
        route = router.route("Why is AAPL up today?", ticker="AAPL", mode_hint="fast")
        assert route.mode == "fast"

    def test_deep_keyword_routes_deep(self):
        from tradingagents.core.query.query_router import QueryRouter
        router = QueryRouter()
        route = router.route("Give me a deep research report on NVDA")
        assert route.mode == "deep"
        assert route.requires_agents is True

    def test_mode_hint_deep_overrides_fast_pattern(self):
        from tradingagents.core.query.query_router import QueryRouter
        router = QueryRouter()
        route = router.route("What is AAPL price?", mode_hint="deep")
        assert route.mode == "deep"

    def test_route_has_all_required_fields(self):
        from tradingagents.core.query.query_router import QueryRouter
        router = QueryRouter()
        route = router.route("Why is NVDA moving?", ticker="NVDA")
        assert hasattr(route, "mode")
        assert hasattr(route, "intent")
        assert hasattr(route, "tickers")
        assert hasattr(route, "company_names")
        assert hasattr(route, "time_window")
        assert hasattr(route, "requires_agents")
        assert hasattr(route, "required_sources")
        assert hasattr(route, "confidence")
        assert hasattr(route, "reason")

    def test_fast_mode_requires_agents_false(self):
        from tradingagents.core.query.query_router import QueryRouter
        router = QueryRouter()
        route = router.route("Latest AAPL news", ticker="AAPL", mode_hint="fast")
        assert route.requires_agents is False

    def test_deep_mode_requires_agents_true(self):
        from tradingagents.core.query.query_router import QueryRouter
        router = QueryRouter()
        route = router.route("Full deep research on NVDA", ticker="NVDA")
        assert route.requires_agents is True

    @pytest.mark.parametrize(
        ("question", "expected_intent"),
        [
            ("Why is NVDA moving today?", "price_movement"),
            ("What will be the impact of ongoing war on Pepsi stock?", "geopolitical_impact"),
            ("Analyze META before earnings", "pre_earnings"),
            ("What are AMD's biggest risks?", "risk_review"),
            ("Compare MSFT vs GOOGL", "comparison"),
            ("Is AAPL valuation stretched?", "valuation"),
            ("What do NVDA SEC filings say?", "filings"),
        ],
    )
    def test_normal_investor_intents_route_explicitly(self, question, expected_intent):
        from tradingagents.core.query.query_router import QueryRouter
        router = QueryRouter()
        route = router.route(question)
        assert route.intent == expected_intent
