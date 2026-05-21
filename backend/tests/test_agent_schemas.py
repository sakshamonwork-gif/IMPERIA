"""Tests for strict internal specialist-agent schemas."""

from __future__ import annotations

import pytest

from tradingagents.schemas.agents import (
    AGENT_OUTPUT_SCHEMAS,
    EvidenceClaim,
    MaterialNewsEvent,
    ResearchSynthesizerAgentOutput,
)


def _base_payload(agent_id: str) -> dict:
    payload = {
        "agent_id": agent_id,
        "agent_name": f"{agent_id} agent",
        "task": f"{agent_id}_task",
        "summary": "Evidence-based research summary.",
        "confidence_score": 60,
    }
    if AGENT_OUTPUT_SCHEMAS[agent_id] is ResearchSynthesizerAgentOutput:
        payload.update(
            {
                "executive_summary": "Executive summary.",
                "what_happened": "What happened.",
                "why_it_matters": "Why it matters.",
                "bull_case": "Constructive scenario.",
                "base_case": "Base scenario.",
                "bear_case": "Cautious scenario.",
                "final_research_summary": "Final research summary.",
            }
        )
    return payload


class TestAgentOutputSchemas:
    def test_all_agent_output_schemas_forbid_extra_fields(self):
        for agent_id, schema in AGENT_OUTPUT_SCHEMAS.items():
            payload = _base_payload(agent_id)
            payload["unexpected"] = "not allowed"
            with pytest.raises(Exception):
                schema.model_validate(payload)

    def test_all_agent_outputs_include_not_investment_advice_true(self):
        for agent_id, schema in AGENT_OUTPUT_SCHEMAS.items():
            output = schema.model_validate(_base_payload(agent_id))
            assert output.not_investment_advice is True
            assert output.model_dump()["not_investment_advice"] is True

    def test_all_agent_outputs_reject_false_not_investment_advice(self):
        for agent_id, schema in AGENT_OUTPUT_SCHEMAS.items():
            payload = _base_payload(agent_id)
            payload["not_investment_advice"] = False
            with pytest.raises(Exception):
                schema.model_validate(payload)

    def test_confidence_score_is_bounded_zero_to_one_hundred(self):
        for bad_score in (-1, 101):
            payload = _base_payload("price_action")
            payload["confidence_score"] = bad_score
            with pytest.raises(Exception):
                AGENT_OUTPUT_SCHEMAS["price_action"].model_validate(payload)

    def test_key_findings_validate_as_evidence_claims(self):
        payload = _base_payload("price_action")
        payload["key_findings"] = [
            {
                "claim": "Price rose on elevated volume.",
                "claim_type": "price_action",
                "citation_ids": ["c_market"],
                "confidence": 0.75,
                "materiality": "medium",
            }
        ]
        output = AGENT_OUTPUT_SCHEMAS["price_action"].model_validate(payload)
        assert output.key_findings[0].citation_ids == ["c_market"]


class TestEvidenceClaim:
    def test_confidence_is_bounded_zero_to_one(self):
        EvidenceClaim(claim="x", claim_type="test", confidence=0)
        EvidenceClaim(claim="x", claim_type="test", confidence=1)
        with pytest.raises(Exception):
            EvidenceClaim(claim="x", claim_type="test", confidence=-0.1)
        with pytest.raises(Exception):
            EvidenceClaim(claim="x", claim_type="test", confidence=1.1)

    def test_invalid_citation_field_shape_fails_validation(self):
        with pytest.raises(Exception):
            EvidenceClaim(
                claim="x",
                claim_type="test",
                citation_ids="c_001",
                confidence=0.5,
            )

    def test_invalid_materiality_value_fails_validation(self):
        with pytest.raises(Exception):
            EvidenceClaim(
                claim="x",
                claim_type="test",
                confidence=0.5,
                materiality="critical",
            )


class TestDomainSpecificSchemas:
    def test_material_news_event_enforces_materiality_score_bounds(self):
        MaterialNewsEvent(
            title="Headline",
            materiality_score=0.8,
            rationale="Potentially material.",
            citation_ids=["c_news"],
        )
        with pytest.raises(Exception):
            MaterialNewsEvent(
                title="Headline",
                materiality_score=1.2,
                rationale="Too high.",
            )

    def test_news_agent_rejects_unknown_domain_field(self):
        payload = _base_payload("news_event")
        payload["news_item_count"] = 1
        payload["material_events"] = []
        payload["raw_model_output"] = "must not be accepted"
        with pytest.raises(Exception):
            AGENT_OUTPUT_SCHEMAS["news_event"].model_validate(payload)
