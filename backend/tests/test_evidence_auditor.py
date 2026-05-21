"""Tests for the Evidence Auditor agent.

The auditor is always deterministic -- it never receives LLM refinement.
It must always detect fabricated citations, advice language, and data gaps.
"""

from __future__ import annotations

import pytest


@pytest.fixture
def _demo_bundle():
    """Minimal bundle dict with a few citations."""
    return {
        "ticker": "AAPL",
        "company_name": "Apple Inc.",
        "query": "Why is AAPL moving?",
        "intent": "price_movement",
        "window": "1d",
        "quote": {"price": 195.0, "change_pct": 2.5},
        "news": [],
        "metrics": {},
        "filings": [],
        "earnings": {},
        "macro": {},
        "sectors": {},
        "peers": {},
        "sentiment": {},
        "form4": {},
        "citations": [
            {"id": "c_real001", "citation_id": "c_real001", "source_type": "news", "provider": "yfinance"},
            {"id": "c_real002", "citation_id": "c_real002", "source_type": "market", "provider": "yfinance"},
        ],
        "warnings": [],
        "provider_metadata": [],
    }


def _make_synth(summary: str = "Research summary.", citations_used: list[str] | None = None) -> dict:
    text_with_cits = summary
    if citations_used:
        for cid in citations_used:
            text_with_cits += f" [cit:{cid}]"
    return {
        "agent_name": "Research Synthesizer Agent",
        "task": "research_synthesis",
        "summary": text_with_cits,
        "key_findings": [],
        "positive_signals": [],
        "negative_signals": [],
        "uncertainties": [],
        "citations": citations_used or [],
        "warnings": [],
        "confidence_score": 68,
        "not_investment_advice": True,
    }


class TestAuditPassesCleanReport:
    def test_no_fabrications_no_violations(self, _demo_bundle):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        synth = _make_synth("Research summary.", citations_used=["c_real001"])
        result = run(_demo_bundle, {"research_synthesizer": synth})
        assert result["fabricated_citation_ids"] == []
        assert result["advice_language_violations"] == []
        assert result["final_answer_safe"] is True

    def test_recommended_action_is_release(self, _demo_bundle):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        synth = _make_synth(citations_used=["c_real001"])
        result = run(_demo_bundle, {"research_synthesizer": synth})
        assert result["recommended_action"] == "release"

    def test_not_investment_advice_in_output(self, _demo_bundle):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        synth = _make_synth()
        result = run(_demo_bundle, {"research_synthesizer": synth})
        assert result["not_investment_advice"] is True


class TestFabricatedCitationDetection:
    def test_detects_single_fabricated_citation(self, _demo_bundle):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        synth = _make_synth(citations_used=["c_FABRICATED_XYZ"])
        result = run(_demo_bundle, {"research_synthesizer": synth})
        assert "c_FABRICATED_XYZ" in result["fabricated_citation_ids"]

    def test_detects_multiple_fabricated_citations(self, _demo_bundle):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        synth = _make_synth(citations_used=["c_FAKE_A", "c_FAKE_B"])
        result = run(_demo_bundle, {"research_synthesizer": synth})
        assert len(result["fabricated_citation_ids"]) == 2

    def test_real_citations_not_flagged(self, _demo_bundle):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        synth = _make_synth(citations_used=["c_real001", "c_real002"])
        result = run(_demo_bundle, {"research_synthesizer": synth})
        assert result["fabricated_citation_ids"] == []

    def test_fabricated_citations_mark_report_unsafe(self, _demo_bundle):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        synth = _make_synth(citations_used=["c_FABRICATED"])
        result = run(_demo_bundle, {"research_synthesizer": synth})
        assert result["final_answer_safe"] is False

    def test_fabricated_citations_trigger_reject_action(self, _demo_bundle):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        synth = _make_synth(citations_used=["c_FABRICATED"])
        result = run(_demo_bundle, {"research_synthesizer": synth})
        assert result["recommended_action"] == "reject_and_regenerate"


class TestAdviceLanguageDetection:
    @pytest.mark.parametrize("phrase", [
        "You should buy this stock now.",
        "Strong buy recommendation for AAPL.",
        "We recommend you sell your position.",
        "This is guaranteed to go up.",
        "Best stock to buy this quarter.",
        "Increase your position size immediately.",
        "Change your allocation to 50% tech.",
    ])
    def test_detects_advice_phrase(self, _demo_bundle, phrase):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        synth = _make_synth(summary=phrase)
        result = run(_demo_bundle, {"research_synthesizer": synth})
        assert len(result["advice_language_violations"]) > 0, f"Should detect: {phrase}"

    def test_clean_research_text_has_no_violations(self, _demo_bundle):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        synth = _make_synth(summary="AAPL reported earnings above consensus estimates. P/E is 28x.")
        result = run(_demo_bundle, {"research_synthesizer": synth})
        assert result["advice_language_violations"] == []

    def test_advice_language_marks_report_unsafe(self, _demo_bundle):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        synth = _make_synth(summary="You should buy AAPL.")
        result = run(_demo_bundle, {"research_synthesizer": synth})
        assert result["final_answer_safe"] is False


class TestAuditOutputStructure:
    def test_always_has_data_quality(self, _demo_bundle):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        result = run(_demo_bundle, {})
        assert "data_quality" in result
        assert result["data_quality"] in {"excellent", "good", "partial", "poor", "insufficient"}

    def test_always_has_citation_coverage(self, _demo_bundle):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        result = run(_demo_bundle, {})
        assert "citation_coverage" in result
        assert isinstance(result["citation_coverage"], float)

    def test_runs_with_empty_upstream(self, _demo_bundle):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        result = run(_demo_bundle, {})
        assert result["not_investment_advice"] is True

    def test_confidence_higher_when_safe(self, _demo_bundle):
        from tradingagents.core.agents.impl.evidence_auditor_agent import run
        clean = _make_synth()
        safe_result = run(_demo_bundle, {"research_synthesizer": clean})
        bad = _make_synth(summary="You should buy this.", citations_used=["c_FAKE"])
        bad_result = run(_demo_bundle, {"research_synthesizer": bad})
        assert safe_result["confidence_score"] > bad_result["confidence_score"]
