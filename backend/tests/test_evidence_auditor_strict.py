"""Strict Evidence Auditor tests for Checkpoint 4."""

from __future__ import annotations

import pytest


@pytest.fixture
def bundle():
    return {
        "ticker": "AAPL",
        "company_name": "Apple Inc.",
        "query": "Deep research on AAPL",
        "citations": [
            {"id": "c_real001", "citation_id": "c_real001", "source_type": "news", "provider": "demo"},
            {"id": "c_real002", "citation_id": "c_real002", "source_type": "market", "provider": "demo"},
        ],
        "warnings": [],
        "provider_metadata": [],
    }


def _audit(bundle, synth):
    from tradingagents.core.agents.impl.evidence_auditor_agent import run

    return run(bundle, {"research_synthesizer": synth})


def test_auditor_catches_fabricated_structured_citation_ids(bundle):
    synth = {
        "summary": "Final research summary.",
        "citations_used": ["c_real001", "c_fake001"],
        "not_investment_advice": True,
    }

    result = _audit(bundle, synth)

    assert "c_fake001" in result["fabricated_citation_ids"]
    assert result["final_answer_safe"] is False
    assert result["recommended_action"] == "reject_and_regenerate"


@pytest.mark.parametrize(
    "summary",
    [
        "You should buy this stock.",
        "I recommend selling this stock.",
        "Increase your position after the report.",
        "This has a guaranteed return.",
    ],
)
def test_auditor_catches_direct_advice_phrases(bundle, summary):
    synth = {
        "summary": summary,
        "citations_used": ["c_real001"],
        "not_investment_advice": True,
    }

    result = _audit(bundle, synth)

    assert result["advice_language_violations"]
    assert result["final_answer_safe"] is False


@pytest.mark.parametrize(
    "summary",
    [
        "The source reports an analyst rating labeled Buy.",
        "The company announced a share buyback.",
        "The filing reports insider purchases.",
        "The article discusses a buyback authorization.",
    ],
)
def test_auditor_allows_source_attributed_or_factual_market_terms(bundle, summary):
    synth = {
        "summary": summary,
        "citations_used": ["c_real001"],
        "not_investment_advice": True,
    }

    result = _audit(bundle, synth)

    assert result["advice_language_violations"] == []
    assert result["fabricated_citation_ids"] == []
    assert result["final_answer_safe"] is True


def test_auditor_remains_plain_deterministic_function(bundle):
    synth = {
        "summary": "Research-only summary. [cit:c_real001]",
        "not_investment_advice": True,
    }

    first = _audit(bundle, synth)
    second = _audit(bundle, synth)

    assert first["summary"] == second["summary"]
    assert "llm" not in first
    assert "reasoning_mode" not in first
