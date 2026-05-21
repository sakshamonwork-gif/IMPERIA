"""Tests for no-investment-advice guardrail validation."""

from __future__ import annotations

import pytest

from tradingagents.core.agents.validation import validate_no_investment_advice


@pytest.mark.parametrize(
    "text",
    [
        "You should buy this stock.",
        "You should sell this stock.",
        "Increase your position after the report.",
        "Reduce your position because of the risk.",
        "Change your allocation to this sector.",
        "This has a guaranteed return.",
        "This is the best stock to buy now.",
        "I recommend buying the shares.",
        "We recommend selling the shares.",
        "Strong buy recommendation for the stock.",
    ],
)
def test_direct_advice_language_is_rejected(text):
    violations = validate_no_investment_advice({"summary": text})
    assert violations, f"Expected guardrail violation for: {text}"


@pytest.mark.parametrize(
    "text",
    [
        "The source reports an analyst rating labeled Buy.",
        "The company announced a share buyback.",
        "The filing reports insider purchases.",
        "The article discusses a buyback authorization.",
        "The news headline contains the word buy as part of a quoted title.",
    ],
)
def test_source_attributed_or_factual_language_is_allowed(text):
    violations = validate_no_investment_advice({"summary": text})
    assert violations == []


def test_nested_direct_advice_language_is_rejected():
    output = {
        "sections": [
            {"name": "scenario", "text": "Evidence is mixed."},
            {"name": "unsafe", "text": "You should buy after the pullback."},
        ]
    }
    violations = validate_no_investment_advice(output)
    assert any("sections[1].text" in v for v in violations)


def test_source_title_is_not_treated_as_agent_advice():
    output = {
        "material_events": [
            {
                "title": "Analyst says buy rating remains under review",
                "rationale": "The source reports an analyst rating labeled Buy.",
            }
        ]
    }
    assert validate_no_investment_advice(output) == []


def test_attributed_sentence_does_not_mask_later_direct_advice():
    output = {
        "summary": "The source reports an analyst rating labeled Buy. You should buy the stock."
    }
    violations = validate_no_investment_advice(output)
    assert any("you_should_buy" in v for v in violations)
