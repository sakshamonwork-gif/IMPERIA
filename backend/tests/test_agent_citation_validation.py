"""Tests for specialist-agent citation validation helpers."""

from __future__ import annotations

from tradingagents.core.agents.validation import validate_agent_citations


ALLOWED = {"c_market", "c_news", "c_risk", "c_synth"}


def test_fabricated_citation_ids_are_rejected():
    output = {"key_findings": [{"claim": "A claim", "citation_ids": ["c_fake"], "materiality": "low"}]}
    violations = validate_agent_citations(
        agent_id="news_event",
        output=output,
        allowed_citation_ids=ALLOWED,
    )
    assert any("unknown_citation_id:c_fake" in v for v in violations)


def test_high_materiality_claim_requires_citation_ids():
    output = {
        "key_findings": [
            {"claim": "Material claim", "claim_type": "news_event", "materiality": "high", "citation_ids": []}
        ]
    }
    violations = validate_agent_citations(
        agent_id="news_event",
        output=output,
        allowed_citation_ids=ALLOWED,
    )
    assert any("missing_material_claim_citation" in v for v in violations)


def test_medium_materiality_claim_requires_citation_ids():
    output = {
        "key_findings": [
            {"claim": "Medium material claim", "claim_type": "risk", "materiality": "medium"}
        ]
    }
    violations = validate_agent_citations(
        agent_id="risk",
        output=output,
        allowed_citation_ids=ALLOWED,
    )
    assert any("missing_material_claim_citation" in v for v in violations)


def test_low_materiality_claim_may_be_uncited_when_uncertain():
    output = {
        "key_findings": [
            {"claim": "Low materiality note", "claim_type": "sentiment", "materiality": "low"}
        ],
        "uncertainties": ["Evidence is insufficient to cite this as material."],
    }
    violations = validate_agent_citations(
        agent_id="sentiment",
        output=output,
        allowed_citation_ids=ALLOWED,
    )
    assert not any("missing_material_claim_citation" in v for v in violations)


def test_material_news_events_require_citations():
    output = {
        "material_events": [
            {
                "title": "Company updates guidance",
                "catalyst_type": "guidance",
                "direction": "mixed",
                "materiality_score": 0.8,
                "rationale": "Potentially material.",
                "citation_ids": [],
            }
        ]
    }
    violations = validate_agent_citations(
        agent_id="news_event",
        output=output,
        allowed_citation_ids=ALLOWED,
    )
    assert any("missing_material_news_event_citation" in v for v in violations)


def test_high_severity_risks_require_citations():
    output = {
        "top_risks": [
            {
                "risk": "High valuation risk",
                "category": "valuation",
                "severity": "high",
                "rationale": "Multiple is elevated.",
                "citation_ids": [],
            }
        ]
    }
    violations = validate_agent_citations(
        agent_id="risk",
        output=output,
        allowed_citation_ids=ALLOWED,
    )
    assert any("missing_high_severity_risk_citation" in v for v in violations)


def test_synthesizer_citations_used_must_exist_in_bundle():
    output = {"citations_used": ["c_synth", "c_missing"]}
    violations = validate_agent_citations(
        agent_id="research_synthesizer",
        output=output,
        allowed_citation_ids=ALLOWED,
    )
    assert any("unknown_citation_id:c_missing" in v for v in violations)


def test_recursive_citation_fields_are_inspected():
    output = {
        "sections": [
            {"heading": "Drivers", "citations": [{"id": "c_market"}]},
            {"heading": "Risks", "citation_ids": ["c_unknown_nested"]},
        ]
    }
    violations = validate_agent_citations(
        agent_id="research_synthesizer",
        output=output,
        allowed_citation_ids=ALLOWED,
    )
    assert any("unknown_citation_id:c_unknown_nested" in v for v in violations)


def test_invalid_citation_field_shape_is_reported_safely():
    output = {"key_findings": [{"claim": "Claim", "citation_ids": {"bad": "shape"}}]}
    violations = validate_agent_citations(
        agent_id="price_action",
        output=output,
        allowed_citation_ids=ALLOWED,
    )
    assert any("invalid_citation_shape" in v for v in violations)
