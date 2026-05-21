"""Tests for IMPERIA safety validation utilities."""

from __future__ import annotations

import pytest

from tradingagents.utils.safety import (
    contains_advice_language,
    ensure_not_investment_advice,
    sanitize_advice_language,
    validate_research_only_response,
)


class TestContainsAdviceLanguage:
    def test_detects_you_should_buy(self):
        assert contains_advice_language("You should buy NVDA stock") is True

    def test_detects_you_should_sell(self):
        assert contains_advice_language("You should sell your position") is True

    def test_detects_you_should_hold(self):
        assert contains_advice_language("You should hold for the long term") is True

    def test_detects_strong_buy(self):
        assert contains_advice_language("Analyst gives NVDA a strong buy rating") is True

    def test_detects_strong_sell(self):
        assert contains_advice_language("Strong sell on TSLA") is True

    def test_detects_guaranteed(self):
        assert contains_advice_language("This is guaranteed to go up") is True

    def test_detects_risk_free(self):
        assert contains_advice_language("This is a risk-free investment") is True

    def test_detects_best_stock_to_buy(self):
        assert contains_advice_language("NVDA is the best stock to buy right now") is True

    def test_detects_increase_position(self):
        assert contains_advice_language("You should increase your position in AAPL") is True

    def test_detects_reduce_position(self):
        assert contains_advice_language("It is time to reduce your position") is True

    def test_detects_change_allocation(self):
        assert contains_advice_language("Change your allocation to 30% NVDA") is True

    def test_detects_financial_advice(self):
        assert contains_advice_language("This is financial advice") is True

    def test_detects_investment_advice(self):
        assert contains_advice_language("This is investment advice") is True

    def test_detects_recommendation_buy(self):
        assert contains_advice_language("Recommendation: buy") is True

    # Safe research language must NOT be flagged
    def test_safe_bull_case_not_flagged(self):
        assert contains_advice_language("Bull case: AI tailwinds could support upside") is False

    def test_safe_bear_case_not_flagged(self):
        assert contains_advice_language("Bear case: margin compression could pressure growth") is False

    def test_safe_evidence_language_not_flagged(self):
        assert contains_advice_language("Evidence suggests NVDA is benefiting from AI demand") is False

    def test_safe_factors_to_watch_not_flagged(self):
        assert contains_advice_language("Factors to watch: tariff risk and FX headwinds") is False

    def test_safe_risks_not_flagged(self):
        assert contains_advice_language("Key risks include regulatory scrutiny and valuation") is False

    def test_empty_string_is_safe(self):
        assert contains_advice_language("") is False

    def test_none_like_empty_string_is_safe(self):
        assert contains_advice_language("") is False

    def test_case_insensitive_detection(self):
        assert contains_advice_language("YOU SHOULD BUY NVDA") is True
        assert contains_advice_language("STRONG BUY") is True


class TestSanitizeAdviceLanguage:
    def test_sanitizes_you_should_buy(self):
        result = sanitize_advice_language("You should buy NVDA stock")
        assert "you should buy" not in result.lower()

    def test_sanitizes_you_should_sell(self):
        result = sanitize_advice_language("You should sell your TSLA shares")
        assert "you should sell" not in result.lower()

    def test_sanitizes_strong_buy(self):
        result = sanitize_advice_language("Strong buy on NVDA")
        assert "strong buy" not in result.lower()

    def test_sanitizes_strong_sell(self):
        result = sanitize_advice_language("Strong sell on TSLA")
        assert "strong sell" not in result.lower()

    def test_sanitizes_guaranteed(self):
        result = sanitize_advice_language("This is guaranteed to succeed")
        assert "guaranteed" not in result.lower()

    def test_sanitizes_increase_position(self):
        result = sanitize_advice_language("You should increase your position now")
        assert "increase your position" not in result.lower()

    def test_sanitizes_reduce_position(self):
        result = sanitize_advice_language("reduce your position to limit losses")
        assert "reduce your position" not in result.lower()

    def test_does_not_alter_safe_research_text(self):
        text = "Evidence suggests bull case could support upside."
        result = sanitize_advice_language(text)
        assert result == text

    def test_preserves_factors_to_watch(self):
        text = "Factors to watch include margin pressure and capex cycles."
        assert sanitize_advice_language(text) == text

    def test_preserves_risks_language(self):
        text = "Key risks: regulatory, valuation, and macro headwinds."
        assert sanitize_advice_language(text) == text

    def test_empty_string_returns_empty(self):
        assert sanitize_advice_language("") == ""

    def test_returns_string(self):
        result = sanitize_advice_language("You should buy AAPL")
        assert isinstance(result, str)


class TestEnsureNotInvestmentAdvice:
    def test_adds_flag_to_empty_dict(self):
        response: dict = {"answer": "Some research text."}
        result = ensure_not_investment_advice(response)
        assert result["not_investment_advice"] is True

    def test_overwrites_false_value(self):
        response = {"answer": "Some answer", "not_investment_advice": False}
        result = ensure_not_investment_advice(response)
        assert result["not_investment_advice"] is True

    def test_preserves_true_value(self):
        response = {"answer": "Some answer", "not_investment_advice": True}
        result = ensure_not_investment_advice(response)
        assert result["not_investment_advice"] is True

    def test_returns_same_dict_object(self):
        response = {"answer": "test"}
        result = ensure_not_investment_advice(response)
        assert result is response

    def test_non_dict_returned_unchanged(self):
        non_dict = "just a string"
        result = ensure_not_investment_advice(non_dict)
        assert result == non_dict

    def test_works_with_full_response_dict(self):
        response = {
            "answer": "Research on NVDA.",
            "key_takeaways": ["Strong demand"],
            "mode": "fast",
        }
        result = ensure_not_investment_advice(response)
        assert result["not_investment_advice"] is True
        assert result["answer"] == "Research on NVDA."


class TestValidateResearchOnlyResponse:
    def test_valid_response_passes(self):
        response = {
            "answer": "Evidence suggests NVDA could benefit from AI tailwinds.",
            "not_investment_advice": True,
        }
        is_safe, violations = validate_research_only_response(response)
        assert is_safe is True
        assert violations == []

    def test_missing_nia_flag_is_violation(self):
        response = {"answer": "Some research text about AAPL."}
        is_safe, violations = validate_research_only_response(response)
        assert is_safe is False
        assert any("not_investment_advice" in v for v in violations)

    def test_false_nia_flag_is_violation(self):
        response = {
            "answer": "Neutral research text.",
            "not_investment_advice": False,
        }
        is_safe, violations = validate_research_only_response(response)
        assert is_safe is False

    def test_advice_language_in_answer_is_violation(self):
        response = {
            "answer": "You should buy this stock immediately.",
            "not_investment_advice": True,
        }
        is_safe, violations = validate_research_only_response(response)
        assert is_safe is False
        assert any("advice" in v.lower() for v in violations)

    def test_both_violations_reported(self):
        response = {
            "answer": "You should buy NVDA right now.",
            "not_investment_advice": False,
        }
        is_safe, violations = validate_research_only_response(response)
        assert is_safe is False
        assert len(violations) >= 2

    def test_pydantic_model_with_nia_passes(self):
        from tradingagents.schemas.research import FastAnswerResponse

        resp = FastAnswerResponse(
            answer="Evidence suggests NVDA could benefit from AI demand.",
        )
        is_safe, violations = validate_research_only_response(resp)
        assert is_safe is True
        assert violations == []

    def test_returns_tuple(self):
        response = {"not_investment_advice": True, "answer": "OK"}
        result = validate_research_only_response(response)
        assert isinstance(result, tuple)
        assert len(result) == 2
