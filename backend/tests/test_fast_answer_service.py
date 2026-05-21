"""Tests for FastAnswerService -- response shape and no-runtime invariant."""

from __future__ import annotations

import pytest

from tradingagents.schemas.research import FastAnswerResponse
from tradingagents.services.fast_answer_service import FastAnswerService


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")


@pytest.fixture
def svc():
    return FastAnswerService()


class TestFastAnswerResponseShape:
    def test_returns_fast_answer_response(self, svc):
        result = svc.run(question="Why is AAPL up?", ticker="AAPL")
        assert isinstance(result, FastAnswerResponse)

    def test_mode_is_fast(self, svc):
        result = svc.run(question="What is NVDA price?", ticker="NVDA")
        assert result.mode == "fast"

    def test_not_investment_advice_always_true(self, svc):
        result = svc.run(question="What is MSFT doing?", ticker="MSFT")
        assert result.not_investment_advice is True

    def test_ticker_is_set(self, svc):
        result = svc.run(question="AAPL news", ticker="AAPL")
        assert result.ticker == "AAPL"

    def test_answer_is_non_empty_string(self, svc):
        result = svc.run(question="What is NVDA's price?", ticker="NVDA")
        assert isinstance(result.answer, str)
        assert len(result.answer) > 0

    def test_key_takeaways_is_list(self, svc):
        result = svc.run(question="AAPL fundamentals", ticker="AAPL")
        assert isinstance(result.key_takeaways, list)

    def test_citations_is_list(self, svc):
        result = svc.run(question="AAPL news", ticker="AAPL")
        assert isinstance(result.citations, list)

    def test_warnings_is_list(self, svc):
        result = svc.run(question="AAPL news", ticker="AAPL")
        assert isinstance(result.warnings, list)

    def test_scenarios_has_three_entries(self, svc):
        result = svc.run(question="AAPL outlook", ticker="AAPL")
        assert len(result.scenarios) == 3

    def test_follow_up_questions_is_list(self, svc):
        result = svc.run(question="NVDA price?", ticker="NVDA")
        assert isinstance(result.follow_up_questions, list)
        assert len(result.follow_up_questions) > 0

    def test_data_quality_has_overall(self, svc):
        result = svc.run(question="AAPL", ticker="AAPL")
        assert result.data_quality.overall in {"excellent", "good", "partial", "poor", "insufficient"}

    def test_movement_drivers_is_list(self, svc):
        result = svc.run(question="Why is NVDA moving?", ticker="NVDA", intent="why_moving")
        assert isinstance(result.movement_drivers, list)

    def test_answer_does_not_contain_advice_language(self, svc):
        result = svc.run(question="What should I do with AAPL?", ticker="AAPL")
        forbidden = ["you should buy", "you should sell", "strong buy", "recommendation"]
        answer_lower = result.answer.lower()
        for phrase in forbidden:
            assert phrase not in answer_lower, f"Advice language '{phrase}' found in answer"


class TestFastAnswerServiceNoRuntime:
    def test_module_does_not_import_expert_agent_runtime(self):
        import tradingagents.services.fast_answer_service as mod
        source = open(mod.__file__).read()
        # Check for import statements only -- docstring mentions are allowed
        assert "from tradingagents.core.research.expert_agent_runtime import" not in source, \
            "FastAnswerService must not import ExpertAgentRuntime"
        assert "import ExpertAgentRuntime" not in source, \
            "FastAnswerService must not import ExpertAgentRuntime"

    def test_fast_answer_does_not_trigger_runtime(self, svc, monkeypatch):
        runtime_called = []
        import tradingagents.core.research.expert_agent_runtime as rt_mod
        original_run = rt_mod.ExpertAgentRuntime.run

        def spy_run(self, **kwargs):
            runtime_called.append(True)
            return original_run(self, **kwargs)

        monkeypatch.setattr(rt_mod.ExpertAgentRuntime, "run", spy_run)
        svc.run(question="AAPL price today", ticker="AAPL")
        assert runtime_called == [], "FastAnswerService must never call ExpertAgentRuntime"

    def test_fast_answer_cannot_return_deep_research_response(self, svc):
        from tradingagents.schemas.research import DeepResearchResponse
        result = svc.run(question="Deep research on NVDA", ticker="NVDA")
        assert not isinstance(result, DeepResearchResponse), \
            "FastAnswerService must never return DeepResearchResponse"


class TestFastAnswerIntents:
    def test_price_action_intent(self, svc):
        result = svc.run(question="NVDA price today", ticker="NVDA", intent="price_action")
        assert isinstance(result, FastAnswerResponse)

    def test_latest_news_intent(self, svc):
        result = svc.run(question="Latest AAPL news", ticker="AAPL", intent="latest_news")
        assert isinstance(result, FastAnswerResponse)

    def test_fundamentals_intent(self, svc):
        result = svc.run(question="MSFT fundamentals", ticker="MSFT", intent="fundamentals_snapshot")
        assert isinstance(result, FastAnswerResponse)
