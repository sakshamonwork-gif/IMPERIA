"""Tests for FallbackService and DeepSeek fallback integration."""

from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch

from tradingagents.schemas.research import FallbackResponse, EvidenceBundle, EvidenceItem
from tradingagents.services.fallback_service import FallbackService
from tradingagents.services.fast_answer_service import FastAnswerService
from tradingagents.services.deep_research_service import DeepResearchService
from tradingagents.services.chat_service import ChatService


@pytest.fixture
def fallback_svc():
    return FallbackService()


@pytest.fixture(autouse=True)
def mock_no_llm():
    with patch("tradingagents.infra.llm.llm_client.get_llm_client", return_value=None):
        yield


@pytest.fixture
def fast_svc():
    return FastAnswerService()


@pytest.fixture
def deep_svc():
    return DeepResearchService()


@pytest.fixture
def chat_svc():
    return ChatService()


class TestFallbackService:
    def test_build_static_fallback(self, fallback_svc):
        # Directly test the static fallback generator
        res = fallback_svc._build_static_fallback(
            question="What is NVDA price today?",
            ticker="NVDA",
            company_name="NVIDIA Corporation",
            intent="price_action",
            failed_categories=["quote", "news"],
        )
        assert isinstance(res, FallbackResponse)
        assert res.mode == "fallback"
        assert res.ticker == "NVDA"
        assert res.company_name == "NVIDIA Corporation"
        assert res.not_investment_advice is True
        assert res.citations == []
        assert len(res.warnings) == 1
        assert res.warnings[0] == (
            "Live data retrieval failed or was insufficient. "
            "This fallback answer is generated from general reasoning and should be verified against primary sources."
        )
        assert res.data_quality.overall == "insufficient"
        assert "Missing quote data" in res.data_gaps
        assert "Missing news data" in res.data_gaps

    def test_generate_fallback_no_llm(self, fallback_svc):
        # With LLM client mocked as None, should return static fallback
        with patch("tradingagents.infra.llm.llm_client.get_llm_client", return_value=None):
            res = fallback_svc.generate_fallback(
                question="What is NVDA price?",
                ticker="NVDA",
                company_name="NVIDIA Corporation",
                intent="price_action",
                failed_categories=["quote", "news"],
            )
            assert isinstance(res, FallbackResponse)
            assert res.mode == "fallback"
            assert "Live market, news, and fundamentals data retrieval failed" in res.answer

    def test_generate_fallback_with_llm(self, fallback_svc):
        # Mock the LLM client to return a valid JSON structure
        mock_client = MagicMock()
        mock_client.complete_json.return_value = {
            "answer": "NVIDIA is a leading GPU provider in a growing sector.",
            "key_takeaways": ["GPU demand remains high"],
            "what_to_verify": ["Verify next earnings release date"],
            "data_gaps": ["Latest quarterly filing"],
            "risks": ["Supply chain constraints"],
            "follow_up_questions": ["What is the current PE ratio?"]
        }

        with patch("tradingagents.infra.llm.llm_client.get_llm_client", return_value=mock_client):
            res = fallback_svc.generate_fallback(
                question="What is NVDA price?",
                ticker="NVDA",
                company_name="NVIDIA Corporation",
                intent="price_action",
                failed_categories=["quote", "news"],
            )
            assert isinstance(res, FallbackResponse)
            assert res.mode == "fallback"
            assert res.answer == "NVIDIA is a leading GPU provider in a growing sector."
            assert res.key_takeaways == ["GPU demand remains high"]
            assert res.what_to_verify == ["Verify next earnings release date"]
            assert res.data_gaps == ["Latest quarterly filing"]
            assert res.risks == ["Supply chain constraints"]
            assert res.follow_up_questions == ["What is the current PE ratio?"]
            assert res.citations == []
            assert res.warnings == [
                "Live data retrieval failed or was insufficient. "
                "This fallback answer is generated from general reasoning and should be verified against primary sources."
            ]


class TestFastAnswerServiceFallback:
    def test_fast_answer_fallback_empty_evidence(self, fast_svc):
        # Mock build_fast_evidence to return an empty bundle
        empty_bundle = EvidenceBundle(
            ticker="AAPL",
            question="AAPL news",
            evidence=[]
        )
        with patch.object(fast_svc._evidence_svc, "build_fast_evidence", return_value=empty_bundle):
            res = fast_svc.run(question="AAPL news", ticker="AAPL")
            assert isinstance(res, FallbackResponse)
            assert res.mode == "fallback"
            assert any("quote" in gap for gap in res.data_gaps)
            assert any("news" in gap for gap in res.data_gaps)

    def test_fast_answer_fallback_quote_and_news_failed(self, fast_svc):
        # Profile succeeded, but quote and news failed (no market or news source_types in evidence)
        partial_bundle = EvidenceBundle(
            ticker="AAPL",
            question="AAPL profile",
            evidence=[
                EvidenceItem(
                    id="ev_profile",
                    source_type="profile",
                    provider="yfinance",
                    title="AAPL Profile",
                    summary="Apple Inc."
                )
            ]
        )
        with patch.object(fast_svc._evidence_svc, "build_fast_evidence", return_value=partial_bundle):
            res = fast_svc.run(question="AAPL profile", ticker="AAPL")
            assert isinstance(res, FallbackResponse)
            assert res.mode == "fallback"
            assert any("quote" in gap for gap in res.data_gaps)
            assert any("news" in gap for gap in res.data_gaps)
            assert not any("profile" in gap for gap in res.data_gaps)

    def test_fast_answer_exception_triggers_fallback(self, fast_svc):
        # Force synthesis to raise an exception, checking the safety try-except wrapper
        with patch.object(fast_svc, "_synthesize", side_effect=ValueError("Boom!")):
            res = fast_svc.run(question="AAPL news", ticker="AAPL")
            assert isinstance(res, FallbackResponse)
            assert res.mode == "fallback"


class TestDeepResearchServiceFallback:
    def test_deep_research_fallback_empty_evidence(self, deep_svc):
        empty_bundle = EvidenceBundle(
            ticker="AAPL",
            question="AAPL deep research",
            evidence=[]
        )
        with patch.object(deep_svc._evidence_svc, "build_deep_evidence", return_value=empty_bundle):
            res = deep_svc.run(question="AAPL deep research", ticker="AAPL")
            assert isinstance(res, FallbackResponse)
            assert res.mode == "fallback"
            assert any("quote" in gap for gap in res.data_gaps)
            assert any("news" in gap for gap in res.data_gaps)
            assert any("fundamentals" in gap for gap in res.data_gaps)

    def test_deep_research_fallback_core_failed(self, deep_svc):
        # Quote, news, and fundamentals failed (market, news, and fundamentals source_types missing)
        # But filings succeeded
        partial_bundle = EvidenceBundle(
            ticker="AAPL",
            question="AAPL deep filings",
            evidence=[
                EvidenceItem(
                    id="ev_filing",
                    source_type="sec_filing",
                    provider="SEC EDGAR",
                    title="AAPL 10-K",
                    summary="Apple 10-K filing"
                )
            ]
        )
        with patch.object(deep_svc._evidence_svc, "build_deep_evidence", return_value=partial_bundle):
            res = deep_svc.run(question="AAPL deep filings", ticker="AAPL")
            assert isinstance(res, FallbackResponse)
            assert res.mode == "fallback"
            assert any("quote" in gap for gap in res.data_gaps)
            assert any("news" in gap for gap in res.data_gaps)
            assert any("fundamentals" in gap for gap in res.data_gaps)
            assert not any("filings" in gap or "sec_filing" in gap for gap in res.data_gaps)

    def test_deep_research_exception_triggers_fallback(self, deep_svc):
        # Force ExpertAgentRuntime run to throw an exception, checking the safety wrapper
        with patch.object(deep_svc._runtime, "run", side_effect=RuntimeError("Runtime fail!")):
            res = deep_svc.run(question="AAPL deep research", ticker="AAPL")
            assert isinstance(res, FallbackResponse)
            assert res.mode == "fallback"


class TestChatServiceFallbackRouting:
    def test_chat_service_fast_mode_fallback(self, chat_svc):
        empty_bundle = EvidenceBundle(
            ticker="AAPL",
            question="AAPL query",
            evidence=[]
        )
        with patch("tradingagents.services.evidence_service.EvidenceService.build_fast_evidence", return_value=empty_bundle):
            res = chat_svc.ask(question="AAPL query", ticker="AAPL", mode="fast")
            assert isinstance(res, FallbackResponse)
            assert res.mode == "fallback"

    def test_chat_service_deep_mode_fallback(self, chat_svc):
        empty_bundle = EvidenceBundle(
            ticker="AAPL",
            question="AAPL query",
            evidence=[]
        )
        with patch("tradingagents.services.evidence_service.EvidenceService.build_deep_evidence", return_value=empty_bundle):
            res = chat_svc.ask(question="AAPL query", ticker="AAPL", mode="deep")
            assert isinstance(res, FallbackResponse)
            assert res.mode == "fallback"
