"""Tests for Checkpoint 3 per-agent LLM reasoning path.

All LLM behavior is mocked. These tests must never call real providers.
"""

from __future__ import annotations

from typing import Any, Callable

import pytest

from tradingagents.core.query.query_plan import QueryPlan
from tradingagents.core.research.expert_agent_runtime import ExpertAgentRuntime
from tradingagents.schemas.agents import AGENT_OUTPUT_SCHEMAS
from tradingagents.services.evidence_service import EvidenceService


class FakeLLMClient:
    provider = "deepseek"
    model = "mock-deepseek"

    def __init__(self, responder: Callable[[str, dict[str, Any]], dict[str, Any]] | dict[str, Any]):
        self.responder = responder
        self.calls: list[str] = []
        self.payloads: dict[str, dict[str, Any]] = {}
        self.kwargs_by_agent: dict[str, dict[str, Any]] = {}

    def complete_json(self, *, system_prompt: str, user_payload: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
        agent_id = user_payload["agent_id"]
        self.calls.append(agent_id)
        self.payloads[agent_id] = user_payload
        self.kwargs_by_agent[agent_id] = kwargs
        if callable(self.responder):
            return self.responder(agent_id, user_payload)
        return dict(self.responder)


class RaisingLLMClient(FakeLLMClient):
    def __init__(self):
        super().__init__({})

    def complete_json(self, *, system_prompt: str, user_payload: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
        agent_id = user_payload["agent_id"]
        self.calls.append(agent_id)
        self.payloads[agent_id] = user_payload
        raise RuntimeError("mock llm failure")


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setenv("IMPERIA_DEMO_MODE", "true")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek_test_key_12345678")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_PROVIDER", raising=False)


@pytest.fixture
def bundle():
    svc = EvidenceService()
    plan = QueryPlan(
        mode="deep",
        ticker="NVDA",
        company_name="NVIDIA Corporation",
        question="Deep research on NVDA",
        time_window="1mo",
    )
    return svc.build_deep_evidence(plan)


def _run(bundle):
    return ExpertAgentRuntime().run(
        question="Deep research on NVDA",
        ticker="NVDA",
        company_name="NVIDIA Corporation",
        evidence_bundle=bundle,
    )


def _patch_client(monkeypatch, fake: FakeLLMClient):
    import tradingagents.infra.llm.llm_client as llm_mod

    monkeypatch.setattr(llm_mod, "get_llm_client", lambda: fake)
    return fake


def test_llm_mode_none_makes_no_llm_calls(monkeypatch, bundle):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "none")
    fake = _patch_client(monkeypatch, FakeLLMClient({"summary": "Should not be used."}))

    result = _run(bundle)

    assert fake.calls == []
    for output in result["agent_outputs"].values():
        assert output["reasoning_mode"] == "deterministic"


def test_synthesis_only_attempts_only_research_synthesizer(monkeypatch, bundle):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "synthesis_only")
    fake = _patch_client(monkeypatch, FakeLLMClient({"summary": "LLM-refined synthesizer summary."}))

    result = _run(bundle)

    assert fake.calls == ["research_synthesizer"]
    assert result["agent_outputs"]["research_synthesizer"]["reasoning_mode"] == "llm_reasoned"
    assert result["agent_outputs"]["evidence_auditor"]["reasoning_mode"] == "deterministic"


def test_selected_mode_attempts_only_selected_agents(monkeypatch, bundle):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "selected")
    monkeypatch.setenv("IMPERIA_AGENT_LLM_SELECTED", "news_event,price_action,risk,valuation")
    fake = _patch_client(monkeypatch, FakeLLMClient(lambda agent_id, payload: {"summary": f"LLM summary for {agent_id}."}))

    result = _run(bundle)

    assert fake.calls == ["price_action", "news_event", "valuation", "risk"]
    assert result["agent_outputs"]["price_action"]["reasoning_mode"] == "llm_reasoned"
    assert result["agent_outputs"]["news_event"]["reasoning_mode"] == "llm_reasoned"
    assert result["agent_outputs"]["fundamentals"]["reasoning_mode"] == "deterministic"
    assert result["agent_outputs"]["research_synthesizer"]["reasoning_mode"] == "deterministic"
    assert result["agent_outputs"]["evidence_auditor"]["reasoning_mode"] == "deterministic"


def test_selected_mode_ignores_evidence_auditor_even_if_listed(monkeypatch, bundle):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "selected")
    monkeypatch.setenv("IMPERIA_AGENT_LLM_SELECTED", "evidence_auditor,research_synthesizer")
    fake = _patch_client(monkeypatch, FakeLLMClient({"summary": "LLM summary."}))

    result = _run(bundle)

    assert fake.calls == ["research_synthesizer"]
    assert result["agent_outputs"]["research_synthesizer"]["reasoning_mode"] == "llm_reasoned"
    assert result["agent_outputs"]["evidence_auditor"]["reasoning_mode"] == "deterministic"


def test_default_mode_attempts_all_agents_except_evidence_auditor(monkeypatch, bundle):
    monkeypatch.delenv("IMPERIA_AGENT_LLM_REFINEMENT", raising=False)
    fake = _patch_client(monkeypatch, FakeLLMClient(lambda agent_id, payload: {"summary": f"LLM summary for {agent_id}."}))

    result = _run(bundle)

    assert len(fake.calls) == 13
    assert "research_synthesizer" in fake.calls
    assert "evidence_auditor" not in fake.calls
    assert result["agent_outputs"]["price_action"]["reasoning_mode"] == "llm_reasoned"
    assert result["agent_outputs"]["evidence_auditor"]["reasoning_mode"] == "deterministic"


def test_all_except_auditor_mode_attempts_all_agents_except_evidence_auditor(monkeypatch, bundle):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "all_except_auditor")
    fake = _patch_client(monkeypatch, FakeLLMClient(lambda agent_id, payload: {"summary": f"LLM summary for {agent_id}."}))

    result = _run(bundle)

    assert len(fake.calls) == 13
    assert "research_synthesizer" in fake.calls
    assert "evidence_auditor" not in fake.calls
    assert result["agent_outputs"]["evidence_auditor"]["reasoning_mode"] == "deterministic"


def test_all_mode_attempts_all_agents_except_evidence_auditor(monkeypatch, bundle):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "all")
    fake = _patch_client(monkeypatch, FakeLLMClient(lambda agent_id, payload: {"summary": f"LLM summary for {agent_id}."}))

    result = _run(bundle)

    assert len(fake.calls) == 13
    assert "research_synthesizer" in fake.calls
    assert "evidence_auditor" not in fake.calls
    assert "price_action" in fake.calls
    assert "risk" in fake.calls
    assert result["agent_outputs"]["evidence_auditor"]["reasoning_mode"] == "deterministic"


def test_unknown_llm_mode_falls_back_to_default_all_except_auditor(monkeypatch, bundle):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "unexpected_mode")
    fake = _patch_client(monkeypatch, FakeLLMClient(lambda agent_id, payload: {"summary": f"LLM summary for {agent_id}."}))

    result = _run(bundle)

    assert len(fake.calls) == 13
    assert result["agent_outputs"]["research_synthesizer"]["reasoning_mode"] == "llm_reasoned"
    assert result["agent_outputs"]["evidence_auditor"]["reasoning_mode"] == "deterministic"


def test_llm_token_limits_use_deepsearch_env(monkeypatch, bundle):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "selected")
    monkeypatch.setenv("IMPERIA_AGENT_LLM_SELECTED", "price_action,research_synthesizer")
    monkeypatch.setenv("IMPERIA_DEEPSEARCH_MAX_AGENT_OUTPUT_TOKENS", "16000")
    monkeypatch.setenv("IMPERIA_DEEPSEARCH_MAX_FINAL_OUTPUT_TOKENS", "64000")
    fake = _patch_client(monkeypatch, FakeLLMClient(lambda agent_id, payload: {"summary": f"LLM summary for {agent_id}."}))

    _run(bundle)

    assert fake.kwargs_by_agent["price_action"]["max_tokens"] == 16000
    assert fake.kwargs_by_agent["research_synthesizer"]["max_tokens"] == 64000


def test_deepseek_omits_max_tokens_when_env_limits_empty(monkeypatch, bundle):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "selected")
    monkeypatch.setenv("IMPERIA_AGENT_LLM_SELECTED", "price_action")
    monkeypatch.delenv("IMPERIA_DEEPSEARCH_MAX_AGENT_OUTPUT_TOKENS", raising=False)
    fake = _patch_client(monkeypatch, FakeLLMClient(lambda agent_id, payload: {"summary": f"LLM summary for {agent_id}."}))

    _run(bundle)

    assert fake.kwargs_by_agent["price_action"]["max_tokens"] is None


@pytest.mark.parametrize("selected", ["", "not_a_real_agent"])
def test_selected_mode_with_empty_or_invalid_selected_list_does_not_crash(monkeypatch, bundle, selected):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "selected")
    monkeypatch.setenv("IMPERIA_AGENT_LLM_SELECTED", selected)
    fake = _patch_client(monkeypatch, FakeLLMClient({"summary": "Should not be used."}))

    result = _run(bundle)

    assert fake.calls == []
    assert len(result["agent_outputs"]) == 14
    assert result["agent_outputs"]["evidence_auditor"]["reasoning_mode"] == "deterministic"


def test_valid_llm_json_updates_schema_fields_and_stays_strict(monkeypatch, bundle):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "selected")
    monkeypatch.setenv("IMPERIA_AGENT_LLM_SELECTED", "price_action")

    def responder(agent_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        citation_id = payload["evidence_packet"]["allowed_citation_ids"][0]
        return {
            "summary": "LLM-refined price action summary.",
            "key_findings": [
                {
                    "claim": "Price action moved higher on the provided market evidence.",
                    "claim_type": "price_action",
                    "citation_ids": [citation_id],
                    "confidence": 0.72,
                    "reasoning": "Concise evidence-based rationale.",
                    "materiality": "medium",
                }
            ],
            "movement_explanation": "LLM-refined explanation using cited market evidence.",
        }

    fake = _patch_client(monkeypatch, FakeLLMClient(responder))

    result = _run(bundle)
    price = result["agent_outputs"]["price_action"]

    assert fake.calls == ["price_action"]
    assert price["summary"] == "LLM-refined price action summary."
    assert price["reasoning_mode"] == "llm_reasoned"
    assert price["llm"]["used"] is True
    assert price["not_investment_advice"] is True
    AGENT_OUTPUT_SCHEMAS["price_action"].model_validate(price)


@pytest.mark.parametrize(
    ("llm_response", "fallback_reason"),
    [
        ({"__llm_error__": "malformed_json"}, "malformed_json"),
        ({"__llm_error__": "empty_response"}, "empty_response"),
        ({"__llm_error__": "malformed_json", "note": "markdown_wrapped"}, "malformed_json"),
        ({"summary": {"bad": "shape"}}, "schema_validation_failed"),
        (
            {
                "key_findings": [
                    {
                        "claim": "A fabricated cited claim.",
                        "claim_type": "research_synthesizer",
                        "citation_ids": ["c_fabricated"],
                        "confidence": 0.8,
                        "materiality": "medium",
                    }
                ]
            },
            "citation_validation_failed",
        ),
        ({"summary": "You should buy this stock."}, "guardrail_validation_failed"),
    ],
)
def test_invalid_llm_outputs_fall_back_to_strict_deterministic_output(
    monkeypatch,
    bundle,
    llm_response,
    fallback_reason,
):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "synthesis_only")
    fake = _patch_client(monkeypatch, FakeLLMClient(llm_response))

    result = _run(bundle)
    synth = result["agent_outputs"]["research_synthesizer"]

    assert fake.calls == ["research_synthesizer"]
    assert synth["status"] == "llm_fallback"
    assert synth["reasoning_mode"] == "llm_failed"
    assert synth["llm"]["fallback_reason"] == fallback_reason
    assert synth["not_investment_advice"] is True
    AGENT_OUTPUT_SCHEMAS["research_synthesizer"].model_validate(synth)


def test_exception_from_llm_client_falls_back(monkeypatch, bundle):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "synthesis_only")
    fake = _patch_client(monkeypatch, RaisingLLMClient())

    result = _run(bundle)
    synth = result["agent_outputs"]["research_synthesizer"]

    assert fake.calls == ["research_synthesizer"]
    assert synth["status"] == "llm_fallback"
    assert synth["reasoning_mode"] == "llm_failed"
    assert synth["llm"]["fallback_reason"] == "request_failed"
    assert synth["not_investment_advice"] is True
    AGENT_OUTPUT_SCHEMAS["research_synthesizer"].model_validate(synth)


def test_missing_llm_key_does_not_crash_deep_search(monkeypatch, bundle):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "all")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    fake = _patch_client(monkeypatch, FakeLLMClient({"summary": "Should not be called."}))

    result = _run(bundle)

    assert fake.calls == []
    assert len(result["agent_outputs"]) == 14
    assert result["not_investment_advice"] is True


def test_deep_search_still_runs_all_14_with_synthesizer_before_auditor(monkeypatch, bundle):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "synthesis_only")
    _patch_client(monkeypatch, FakeLLMClient({"summary": "LLM-refined synthesizer summary."}))

    result = _run(bundle)

    assert len(result["agent_outputs"]) == 14
    started = [event["agent_id"] for event in result["agent_trace"] if event["event"] == "agent_started"]
    assert started[-2] == "research_synthesizer"
    assert started[-1] == "evidence_auditor"


def test_synthesizer_llm_payload_contains_structured_upstream_claims(monkeypatch, bundle):
    monkeypatch.setenv("IMPERIA_AGENT_LLM_REFINEMENT", "synthesis_only")

    def responder(agent_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        citation_id = payload["evidence_packet"]["allowed_citation_ids"][0]
        return {
            "summary": "LLM-refined synthesizer summary.",
            "executive_summary": "LLM executive summary.",
            "what_happened": "Structured claims were considered.",
            "why_it_matters": "They provide cited context.",
            "bull_case": "Constructive factors remain evidence-dependent.",
            "base_case": "Base case remains mixed.",
            "bear_case": "Risks remain evidence-dependent.",
            "final_research_summary": "Final cited synthesis.",
            "citations_used": [citation_id],
        }

    fake = _patch_client(monkeypatch, FakeLLMClient(responder))

    result = _run(bundle)
    synth_payload = fake.payloads["research_synthesizer"]
    upstream = synth_payload["evidence_packet"]["upstream_summaries"]

    assert "price_action" in upstream
    assert isinstance(upstream["price_action"]["key_findings"][0], dict)
    assert "claim" in upstream["price_action"]["key_findings"][0]
    assert result["agent_outputs"]["research_synthesizer"]["reasoning_mode"] == "llm_reasoned"
    AGENT_OUTPUT_SCHEMAS["research_synthesizer"].model_validate(
        result["agent_outputs"]["research_synthesizer"]
    )
