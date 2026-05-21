"""Tests for EvidenceService -- provider orchestration without the agent runtime."""

from __future__ import annotations

import pytest

from tradingagents.core.query.query_plan import QueryPlan
from tradingagents.schemas.research import EvidenceBundle
from tradingagents.services.evidence_service import EvidenceService


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    """All evidence service tests run in demo mode -- no live API calls."""
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")


@pytest.fixture
def service():
    return EvidenceService()


@pytest.fixture
def aapl_fast_plan():
    return QueryPlan(
        mode="fast",
        intent="price_movement",
        ticker="AAPL",
        company_name="Apple Inc.",
        question="Why is AAPL moving today?",
        time_window="1d",
    )


@pytest.fixture
def nvda_deep_plan():
    return QueryPlan(
        mode="deep",
        intent="general",
        ticker="NVDA",
        company_name="NVIDIA Corporation",
        question="Deep research on NVDA",
        time_window="1mo",
    )


class TestBuildFastEvidence:
    def test_returns_evidence_bundle(self, service, aapl_fast_plan):
        bundle = service.build_fast_evidence(aapl_fast_plan)
        assert isinstance(bundle, EvidenceBundle)

    def test_bundle_has_correct_ticker(self, service, aapl_fast_plan):
        bundle = service.build_fast_evidence(aapl_fast_plan)
        assert bundle.ticker == "AAPL"

    def test_bundle_preserves_question(self, service, aapl_fast_plan):
        bundle = service.build_fast_evidence(aapl_fast_plan)
        assert bundle.question == "Why is AAPL moving today?"

    def test_bundle_has_evidence_items(self, service, aapl_fast_plan):
        bundle = service.build_fast_evidence(aapl_fast_plan)
        assert len(bundle.evidence) > 0

    def test_bundle_has_citations(self, service, aapl_fast_plan):
        bundle = service.build_fast_evidence(aapl_fast_plan)
        assert len(bundle.citations) > 0

    def test_citations_have_stable_ids(self, service, aapl_fast_plan):
        bundle = service.build_fast_evidence(aapl_fast_plan)
        for c in bundle.citations:
            assert c.id.startswith("c_")
            assert len(c.id) > 3

    def test_evidence_items_have_source_types(self, service, aapl_fast_plan):
        bundle = service.build_fast_evidence(aapl_fast_plan)
        source_types = {item.source_type for item in bundle.evidence}
        assert "market" in source_types or "profile" in source_types or "news" in source_types

    def test_does_not_contain_nia_field(self, service, aapl_fast_plan):
        bundle = service.build_fast_evidence(aapl_fast_plan)
        dumped = bundle.model_dump()
        assert "not_investment_advice" not in dumped

    def test_no_exception_on_unknown_ticker_in_demo(self, service):
        plan = QueryPlan(
            ticker="XYZ999",
            question="What is this?",
        )
        bundle = service.build_fast_evidence(plan)
        assert isinstance(bundle, EvidenceBundle)
        assert bundle.ticker == "XYZ999"

    def test_warnings_are_list(self, service, aapl_fast_plan):
        bundle = service.build_fast_evidence(aapl_fast_plan)
        assert isinstance(bundle.warnings, list)

    def test_intent_preserved(self, service, aapl_fast_plan):
        bundle = service.build_fast_evidence(aapl_fast_plan)
        assert bundle.intent == "price_movement"


class TestBuildDeepEvidence:
    def test_returns_evidence_bundle(self, service, nvda_deep_plan):
        bundle = service.build_deep_evidence(nvda_deep_plan)
        assert isinstance(bundle, EvidenceBundle)

    def test_bundle_has_correct_ticker(self, service, nvda_deep_plan):
        bundle = service.build_deep_evidence(nvda_deep_plan)
        assert bundle.ticker == "NVDA"

    def test_deep_has_more_evidence_than_fast(self, service):
        ticker = "AAPL"
        fast_plan = QueryPlan(mode="fast", ticker=ticker, question="Fast question")
        deep_plan = QueryPlan(mode="deep", ticker=ticker, question="Deep question")

        fast_bundle = service.build_fast_evidence(fast_plan)
        deep_bundle = service.build_deep_evidence(deep_plan)

        assert len(deep_bundle.evidence) >= len(fast_bundle.evidence)

    def test_deep_bundle_has_macro_evidence(self, service, nvda_deep_plan):
        bundle = service.build_deep_evidence(nvda_deep_plan)
        source_types = {item.source_type for item in bundle.evidence}
        assert "macro" in source_types

    def test_deep_bundle_has_fundamentals_evidence(self, service, nvda_deep_plan):
        bundle = service.build_deep_evidence(nvda_deep_plan)
        source_types = {item.source_type for item in bundle.evidence}
        assert "fundamentals" in source_types

    def test_no_exception_on_deep_evidence(self, service, nvda_deep_plan):
        bundle = service.build_deep_evidence(nvda_deep_plan)
        assert bundle is not None

    def test_citations_deduplicated(self, service, nvda_deep_plan):
        bundle = service.build_deep_evidence(nvda_deep_plan)
        ids = [c.id for c in bundle.citations]
        assert len(ids) == len(set(ids)), "Duplicate citation IDs found in bundle"

    def test_evidence_items_have_ids(self, service, nvda_deep_plan):
        bundle = service.build_deep_evidence(nvda_deep_plan)
        for item in bundle.evidence:
            assert item.id and len(item.id) > 0


class TestEvidenceServiceDoesNotRunAgentRuntime:
    """Verify the evidence layer is decoupled from the agent runtime."""

    def test_fast_evidence_module_has_no_runtime_import(self):
        import tradingagents.services.evidence_service as svc_module
        source = open(svc_module.__file__).read()
        assert "from tradingagents.core.research.runtime import" not in source
        assert "import ExpertAgentRuntime" not in source

    def test_query_plan_is_not_deep_research_response(self):
        from tradingagents.core.query.query_plan import QueryPlan
        from tradingagents.schemas.research import DeepResearchResponse

        plan = QueryPlan(ticker="AAPL", question="Test")
        assert not isinstance(plan, DeepResearchResponse)
