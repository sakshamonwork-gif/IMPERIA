"""Tests for user-facing Evidence Auditor gating."""

from __future__ import annotations

from tradingagents.schemas.research import Citation, EvidenceBundle
from tradingagents.services.deep_research_service import _apply_auditor_gate


def _bundle() -> EvidenceBundle:
    return EvidenceBundle(
        ticker="AAPL",
        question="Deep research on AAPL",
        citations=[
            Citation(id="c_real", source_type="news", provider="demo"),
            Citation(id="c_market", source_type="market", provider="demo"),
        ],
    )


def test_fabricated_citation_is_removed_before_release():
    final_report = {
        "executive_summary": "Claim [cit:c_fake]",
        "citations_used": ["c_real", "c_fake"],
        "not_investment_advice": True,
    }
    audit = {
        "final_answer_safe": False,
        "recommended_action": "reject_and_regenerate",
        "fabricated_citation_ids": ["c_fake"],
        "advice_language_violations": [],
    }

    gated, warnings, modified = _apply_auditor_gate(final_report, audit, [], _bundle())

    assert modified is True
    assert "c_fake" not in gated["executive_summary"]
    assert gated["citations_used"] == ["c_real"]
    assert any("fabricated_citations_removed" in warning for warning in warnings)


def test_advice_language_replaces_final_report():
    final_report = {
        "executive_summary": "You should buy this stock.",
        "citations_used": ["c_real"],
        "not_investment_advice": True,
    }
    audit = {
        "final_answer_safe": False,
        "recommended_action": "reject_and_regenerate",
        "fabricated_citation_ids": [],
        "advice_language_violations": ["direct_buy_advice"],
    }

    gated, warnings, modified = _apply_auditor_gate(final_report, audit, [], _bundle())

    assert modified is True
    assert "should buy" not in gated["executive_summary"].lower()
    assert gated["not_investment_advice"] is True
    assert any("unsafe_advice_language_replaced" in warning for warning in warnings)


def test_safe_report_is_released_unchanged():
    final_report = {
        "executive_summary": "Evidence suggests a mixed setup.",
        "citations_used": ["c_real"],
        "not_investment_advice": True,
    }
    audit = {
        "final_answer_safe": True,
        "recommended_action": "release",
        "fabricated_citation_ids": [],
        "advice_language_violations": [],
    }

    gated, warnings, modified = _apply_auditor_gate(final_report, audit, [], _bundle())

    assert modified is False
    assert gated == final_report
    assert warnings == []
