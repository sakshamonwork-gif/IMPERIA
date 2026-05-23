"""ExpertAgentRuntime -- Deep Search orchestrator.

Runs all 14 specialized agents sequentially against an EvidenceBundle,
builds the agent trace, applies optional LLM refinement to the synthesizer,
and returns a structured result dict.

Deep Search pipeline (enforced by this module):
  evidence_bundle
    -> price_action -> news_event -> market_context -> sentiment
    -> fundamentals -> earnings -> sec_filings -> valuation
    -> insider_institutional -> research_factors -> risk
    -> balanced_thesis
    -> research_synthesizer  (LLM-patchable when configured)
    -> evidence_auditor      (always deterministic, always last)
    -> final result

This pipeline must NEVER be shortcircuited. The evidence_auditor
always runs last regardless of LLM availability or errors upstream.
"""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timezone
from typing import Any, Callable

from tradingagents.schemas.research import EvidenceBundle
from tradingagents.core.audit.answer_quality_gate import evaluate_answer_quality
from tradingagents.core.agents.adapters import adapt_agent_output
from tradingagents.core.agents.evidence_packets import (
    build_balanced_thesis_packet,
    build_earnings_packet,
    build_evidence_auditor_packet,
    build_filings_packet,
    build_fundamentals_packet,
    build_insider_institutional_packet,
    build_market_context_packet,
    build_news_packet,
    build_price_action_packet,
    build_research_factors_packet,
    build_research_synthesizer_packet,
    build_risk_packet,
    build_sentiment_packet,
    build_valuation_packet,
)
from tradingagents.core.agents.registry import AgentRegistry, AGENT_FUNCTIONS
from tradingagents.core.agents.prompts import system_prompt_for_agent
from tradingagents.core.agents.specs import AGENT_SPECS, AgentSpec
from tradingagents.core.agents.validation import (
    validate_agent_citations,
    validate_no_investment_advice,
)
from tradingagents.services.agent_evidence_service import AgentEvidenceService

logger = logging.getLogger(__name__)

_REGISTRY = AgentRegistry()
_AGENT_EVIDENCE = AgentEvidenceService()

# Controls which agents may receive LLM refinement.
# "all_except_auditor" (default): all patchable agents except evidence_auditor
# "all": all patchable agents
# "all_except_auditor": all patchable agents except evidence_auditor
# "selected": comma-separated IMPERIA_AGENT_LLM_SELECTED agent IDs
# "none": no LLM refinement
_DEFAULT_LLM_REFINEMENT = "all_except_auditor"


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_llm_configured() -> bool:
    """Return True if at least one LLM provider key appears to be set."""
    keys = [
        os.getenv("LLM_API_KEY", ""),
        os.getenv("ANTHROPIC_API_KEY", ""),
        os.getenv("OPENAI_API_KEY", ""),
        os.getenv("DEEPSEEK_API_KEY", ""),
    ]
    return any(_looks_like_real_key(k) for k in keys)


def _looks_like_real_key(value: str | None) -> bool:
    if not value:
        return False
    v = value.strip()
    return bool(v) and len(v) > 8 and not v.startswith("your_") and not v.startswith("sk-placeholder")


def _bundle_to_dict(bundle: EvidenceBundle, question: str) -> dict[str, Any]:
    """Convert an EvidenceBundle Pydantic model to the flat dict format agents expect.

    The resulting dict mirrors the source runtime's assemble_evidence_bundle()
    output shape so that all agent pure functions work without modification.
    """
    # Group evidence items by source_type
    items_by_type: dict[str, list[Any]] = {}
    for item in bundle.evidence:
        items_by_type.setdefault(item.source_type, []).append(item)

    def first_data(source_type: str) -> dict[str, Any]:
        items = items_by_type.get(source_type, [])
        if not items:
            return {}
        d = dict(items[0].data)
        d["warnings"] = list(items[0].warnings)
        return d

    def all_data(source_type: str) -> list[dict[str, Any]]:
        result = []
        for item in items_by_type.get(source_type, []):
            d = dict(item.data)
            d.setdefault("form_type", item.source_type)
            d.setdefault("description", item.title or "")
            d.setdefault("filed_at", "")
            d.setdefault("source", item.provider)
            result.append(d)
        return result

    # News items need to surface title/summary at the top level
    news_evidence = items_by_type.get("news", [])
    news = [
        {
            "title": item.title or "",
            "summary": item.summary or "",
            "snippet": item.summary or "",
            "url": item.url or "",
            "source": item.provider,
            **(item.data or {}),
        }
        for item in news_evidence
    ]

    # Profile / company info
    profile_data = first_data("profile")

    # Fundamentals / metrics
    fund_data = first_data("fundamentals")
    if fund_data and "latest_metrics" in fund_data:
        for key, field_dict in fund_data["latest_metrics"].items():
            if isinstance(field_dict, dict) and "value" in field_dict:
                fund_data[key] = field_dict["value"]
    metrics = {"fundamentals": fund_data, "profile": profile_data}

    # Citations as plain dicts (compatible with citation_ids() helper)
    citations = [
        {
            "id": c.id,
            "citation_id": c.id,
            "source_type": c.source_type,
            "provider": c.provider,
            "title": c.title,
            "url": c.url,
            "ticker": c.ticker,
        }
        for c in bundle.citations
    ]

    # Provider metadata -- used by evidence_auditor to detect failures
    provider_metadata = [
        {
            "source": item.source_type,
            "provider": item.provider,
            "status": "failed" if item.warnings else "ok",
        }
        for item in bundle.evidence
    ]

    return {
        "ticker": bundle.ticker,
        "company_name": bundle.company_name,
        "query": question,
        "intent": bundle.intent,
        "window": bundle.time_window,
        "quote": first_data("market"),
        "news": news,
        "metrics": metrics,
        "filings": all_data("sec_filing"),
        "earnings": first_data("earnings"),
        "macro": first_data("macro"),
        "sectors": {},
        "peers": {},
        "sentiment": first_data("sentiment"),
        "polymarket": {},
        "analyst_consensus": {},
        "form4": first_data("insider"),
        "thirteen_f": {},
        "institutional_holders": {},
        "citations": citations,
        "warnings": list(bundle.warnings),
        "providers_used": sorted({item.provider for item in bundle.evidence}),
        "provider_metadata": provider_metadata,
    }


def _trace_event(event: str, agent_id: str | None, status: str, message: str, **meta: Any) -> dict[str, Any]:
    return {
        "event": event,
        "agent_id": agent_id,
        "agent_name": _REGISTRY.display_name(agent_id) if agent_id else None,
        "status": status,
        "message": message,
        "timestamp": _utc_iso(),
        "metadata": meta,
    }


def _llm_refinement_mode() -> str:
    mode = os.getenv("IMPERIA_AGENT_LLM_REFINEMENT", _DEFAULT_LLM_REFINEMENT).strip().lower()
    allowed = {"none", "synthesis_only", "selected", "all", "all_except_auditor"}
    return mode if mode in allowed else _DEFAULT_LLM_REFINEMENT


def _selected_llm_agents() -> set[str]:
    raw = os.getenv("IMPERIA_AGENT_LLM_SELECTED", "")
    return {part.strip() for part in raw.split(",") if part.strip()}


def _should_refine(agent_id: str, spec: AgentSpec) -> bool:
    """Return True if this agent should receive LLM refinement."""
    if not _is_llm_configured():
        return False
    if not spec.allow_llm_reasoning:
        return False
    mode = _llm_refinement_mode()
    if mode == "none":
        return False
    if mode == "synthesis_only":
        return agent_id == "research_synthesizer"
    if mode == "selected":
        return agent_id in _selected_llm_agents()
    if mode == "all_except_auditor":
        return agent_id != "evidence_auditor"
    if mode == "all":
        return True
    return False


def _max_tokens_for_agent(agent_id: str, client: Any) -> int | None:
    """Return configured output token budget for the agent LLM call.

    DeepSeek can safely use provider defaults when no explicit env cap is set.
    Other providers receive IMPERIA's larger defaults to avoid the historical
    1200/1600-token truncation.
    """
    is_final = agent_id == "research_synthesizer"
    env_key = (
        "IMPERIA_DEEPSEARCH_MAX_FINAL_OUTPUT_TOKENS"
        if is_final
        else "IMPERIA_DEEPSEARCH_MAX_AGENT_OUTPUT_TOKENS"
    )
    raw = os.getenv(env_key)
    if raw is not None and raw.strip():
        try:
            value = int(raw)
            return value if value > 0 else None
        except ValueError:
            logger.debug("invalid_token_limit key=%s value=%r", env_key, raw)
            return None if getattr(client, "provider", None) == "deepseek" else (64000 if is_final else 16000)
    if getattr(client, "provider", None) == "deepseek":
        return None
    return 64000 if is_final else 16000


_PACKET_BUILDERS: dict[str, Callable[..., dict[str, Any]]] = {
    "price_action": build_price_action_packet,
    "news_event": build_news_packet,
    "market_context": build_market_context_packet,
    "sentiment": build_sentiment_packet,
    "fundamentals": build_fundamentals_packet,
    "earnings": build_earnings_packet,
    "sec_filings": build_filings_packet,
    "valuation": build_valuation_packet,
    "insider_institutional": build_insider_institutional_packet,
    "research_factors": build_research_factors_packet,
    "risk": build_risk_packet,
    "balanced_thesis": build_balanced_thesis_packet,
    "research_synthesizer": build_research_synthesizer_packet,
    "evidence_auditor": build_evidence_auditor_packet,
}


def _apply_agent_reasoning(
    *,
    agent_id: str,
    deterministic: dict[str, Any],
    bundle_dict: dict[str, Any],
    base_bundle: EvidenceBundle,
    upstream: dict[str, dict[str, Any]],
    spec: AgentSpec,
) -> dict[str, Any]:
    """Validate deterministic output and optionally replace it with LLM reasoning."""
    deterministic_model = adapt_agent_output(agent_id, deterministic, bundle_dict)
    deterministic_output = deterministic_model.model_dump()
    packet = _build_agent_packet(agent_id, bundle_dict, upstream)
    packet = _merge_agent_evidence(
        packet,
        _build_agent_specific_evidence(agent_id, bundle_dict, base_bundle),
    )

    refinement_attempted = _should_refine(agent_id, spec)
    if not refinement_attempted:
        # Attach trace metadata for the loop to extract
        deterministic_output["_trace_refinement_attempted"] = False
        deterministic_output["_trace_llm_provider"] = None
        deterministic_output["_trace_llm_model"] = None
        deterministic_output["_trace_fallback_reason"] = None
        deterministic_output["_trace_validation_error_type"] = None
        return deterministic_output

    try:
        from tradingagents.infra.llm.llm_client import get_llm_client

        client = get_llm_client()
    except Exception:
        return deterministic_output

    try:
        llm_json = client.complete_json(
            system_prompt=system_prompt_for_agent(agent_id),
            user_payload={
                "agent_id": agent_id,
                "task": spec.task,
                "prompt_version": spec.prompt_version,
                "evidence_packet": packet,
                "deterministic_output": deterministic_output,
                "schema": spec.output_schema.model_json_schema(),
                "return_json_only": True,
            },
            max_tokens=_max_tokens_for_agent(agent_id, client),
            temperature=0.1,
        )
    except Exception:
        fb = _llm_fallback(deterministic_output, "request_failed", spec, client=client)
        fb["_trace_refinement_attempted"] = True
        fb["_trace_llm_provider"] = getattr(client, "provider", None)
        fb["_trace_llm_model"] = getattr(client, "model", None)
        fb["_trace_fallback_reason"] = "request_failed"
        fb["_trace_validation_error_type"] = None
        return fb

    if not isinstance(llm_json, dict):
        fb = _llm_fallback(deterministic_output, "malformed_json", spec)
        fb["_trace_refinement_attempted"] = True
        fb["_trace_llm_provider"] = None
        fb["_trace_llm_model"] = None
        fb["_trace_fallback_reason"] = "malformed_json"
        fb["_trace_validation_error_type"] = None
        return fb

    llm_error = llm_json.get("__llm_error__")
    if llm_error:
        reason = str(llm_error)
        if reason not in {"empty_response", "malformed_json", "request_failed", "unknown_provider"}:
            reason = "request_failed"
        fb = _llm_fallback(deterministic_output, reason, spec)
        fb["_trace_refinement_attempted"] = True
        fb["_trace_llm_provider"] = None
        fb["_trace_llm_model"] = None
        fb["_trace_fallback_reason"] = reason
        fb["_trace_validation_error_type"] = None
        return fb

    candidate = {
        **deterministic_output,
        **llm_json,
        "agent_id": agent_id,
        "agent_name": deterministic_output.get("agent_name") or spec.agent_name,
        "task": deterministic_output.get("task") or spec.task,
        "status": "completed",
        "reasoning_mode": "llm_reasoned",
        "not_investment_advice": True,
        "llm": {
            "used": True,
            "provider": getattr(client, "provider", None),
            "model": getattr(client, "model", None),
            "prompt_version": spec.prompt_version,
            "fallback_reason": None,
        },
        "guardrails": {"passed": True, "violations": []},
    }

    try:
        validated = spec.output_schema.model_validate(candidate).model_dump()
    except Exception:
        fb = _llm_fallback(deterministic_output, "schema_validation_failed", spec, client=client)
        fb["_trace_refinement_attempted"] = True
        fb["_trace_llm_provider"] = getattr(client, "provider", None)
        fb["_trace_llm_model"] = getattr(client, "model", None)
        fb["_trace_fallback_reason"] = "schema_validation_failed"
        fb["_trace_validation_error_type"] = "schema_validation_failed"
        return fb

    citation_violations = validate_agent_citations(
        agent_id=agent_id,
        output=validated,
        allowed_citation_ids=_allowed_citation_ids(
            packet,
            upstream,
            include_upstream="agent_outputs" in spec.allowed_source_types,
        ),
        require_material_claim_citations=spec.requires_claim_citations,
    )
    if citation_violations:
        fb = _llm_fallback(
            deterministic_output,
            "citation_validation_failed",
            spec,
            client=client,
            guardrail_violations=[],
        )
        fb["_trace_refinement_attempted"] = True
        fb["_trace_llm_provider"] = getattr(client, "provider", None)
        fb["_trace_llm_model"] = getattr(client, "model", None)
        fb["_trace_fallback_reason"] = "citation_validation_failed"
        fb["_trace_validation_error_type"] = "citation_validation_failed"
        return fb

    guardrail_violations = validate_no_investment_advice(validated)
    if guardrail_violations:
        fb = _llm_fallback(
            deterministic_output,
            "guardrail_validation_failed",
            spec,
            client=client,
            guardrail_violations=guardrail_violations,
        )
        fb["_trace_refinement_attempted"] = True
        fb["_trace_llm_provider"] = getattr(client, "provider", None)
        fb["_trace_llm_model"] = getattr(client, "model", None)
        fb["_trace_fallback_reason"] = "guardrail_validation_failed"
        fb["_trace_validation_error_type"] = "guardrail_validation_failed"
        return fb

    # Successful LLM reasoning
    validated["_trace_refinement_attempted"] = True
    validated["_trace_llm_provider"] = getattr(client, "provider", None)
    validated["_trace_llm_model"] = getattr(client, "model", None)
    validated["_trace_fallback_reason"] = None
    validated["_trace_validation_error_type"] = None
    return validated


def _build_agent_packet(agent_id: str, bundle_dict: dict[str, Any], upstream: dict[str, dict[str, Any]]) -> dict[str, Any]:
    builder = _PACKET_BUILDERS[agent_id]
    if agent_id in {
        "research_factors",
        "risk",
        "balanced_thesis",
        "research_synthesizer",
        "evidence_auditor",
    }:
        return builder(bundle_dict, upstream)
    return builder(bundle_dict)


def _build_agent_specific_evidence(
    agent_id: str,
    bundle_dict: dict[str, Any],
    base_bundle: EvidenceBundle,
) -> dict[str, Any]:
    try:
        return _AGENT_EVIDENCE.build_for_agent(
            agent_id=agent_id,
            question=str(bundle_dict.get("query") or ""),
            ticker=str(bundle_dict.get("ticker") or ""),
            company_name=str(bundle_dict.get("company_name") or ""),
            intent=str(bundle_dict.get("intent") or ""),
            base_bundle=base_bundle,
        )
    except Exception as exc:
        logger.debug("agent_specific_evidence_failed agent=%s error=%s", agent_id, type(exc).__name__)
        return {}


def _merge_agent_evidence(packet: dict[str, Any], agent_evidence: dict[str, Any]) -> dict[str, Any]:
    if not agent_evidence:
        return packet
    merged = dict(packet)
    merged["agent_specific_evidence"] = agent_evidence
    existing_items = list(merged.get("evidence_items") or [])
    extra_items = agent_evidence.get("evidence_items")
    if isinstance(extra_items, list):
        seen = {_evidence_item_key(item) for item in existing_items if isinstance(item, dict)}
        for item in extra_items:
            if not isinstance(item, dict):
                continue
            key = _evidence_item_key(item)
            if key in seen:
                continue
            seen.add(key)
            existing_items.append(item)
        merged["evidence_items"] = existing_items
    allowed = list(merged.get("allowed_citation_ids") or [])
    for citation_id in agent_evidence.get("citation_ids") or []:
        if isinstance(citation_id, str) and citation_id and citation_id not in allowed:
            allowed.append(citation_id)
    merged["allowed_citation_ids"] = allowed
    return merged


def _evidence_item_key(item: dict[str, Any]) -> str:
    return str(item.get("id") or item.get("citation_id") or item.get("title") or item)


def _allowed_citation_ids(
    packet: dict[str, Any],
    upstream: dict[str, dict[str, Any]],
    *,
    include_upstream: bool,
) -> set[str]:
    allowed = {str(cid) for cid in packet.get("allowed_citation_ids", []) if cid}
    if not include_upstream:
        return allowed
    for output in upstream.values():
        for field in ("citation_ids", "citations", "citations_used"):
            values = output.get(field, [])
            if isinstance(values, list):
                allowed.update(str(value) for value in values if isinstance(value, str))
    return allowed


def _llm_fallback(
    deterministic_output: dict[str, Any],
    reason: str,
    spec: AgentSpec,
    *,
    client: Any | None = None,
    guardrail_violations: list[str] | None = None,
) -> dict[str, Any]:
    result = dict(deterministic_output)
    warnings = list(result.get("warnings", []))
    warning = f"llm_fallback:{reason}"
    if warning not in warnings:
        warnings.append(warning)
    result.update(
        {
            "status": "llm_fallback",
            "reasoning_mode": "llm_failed",
            "warnings": warnings,
            "not_investment_advice": True,
            "llm": {
                "used": False,
                "provider": getattr(client, "provider", None),
                "model": getattr(client, "model", None),
                "prompt_version": spec.prompt_version,
                "fallback_reason": reason,
            },
            "guardrails": {
                "passed": not guardrail_violations,
                "violations": guardrail_violations or [],
            },
        }
    )
    return spec.output_schema.model_validate(result).model_dump()


def _quality_gate_research_synthesizer(
    *,
    result: dict[str, Any],
    bundle_dict: dict[str, Any],
    upstream: dict[str, dict[str, Any]],
    base_bundle: EvidenceBundle,
    spec: AgentSpec,
) -> dict[str, Any]:
    """Run deterministic quality gate and optionally regenerate final report once."""
    allowed_ids = {str(c.get("id") or c.get("citation_id")) for c in bundle_dict.get("citations", []) if c}
    evidence_types = {str(item.source_type) for item in base_bundle.evidence}
    gate = evaluate_answer_quality(
        final_answer=result,
        allowed_citation_ids={cid for cid in allowed_ids if cid},
        evidence_source_types=evidence_types,
    )
    if gate.passed:
        return result

    gated = dict(result)
    warnings = list(gated.get("warnings", []))
    warnings.extend(gate.warning_codes())
    gated["warnings"] = sorted({w for w in warnings if w})

    if not _is_llm_configured():
        return gated

    try:
        from tradingagents.infra.llm.llm_client import get_llm_client

        client = get_llm_client()
    except Exception:
        return gated

    packet = _build_agent_packet("research_synthesizer", bundle_dict, upstream)
    packet = _merge_agent_evidence(
        packet,
        _build_agent_specific_evidence("research_synthesizer", bundle_dict, base_bundle),
    )

    try:
        llm_json = client.complete_json(
            system_prompt=(
                f"{system_prompt_for_agent('research_synthesizer')}\n\n"
                "The deterministic AnswerQualityGate rejected the prior draft. "
                "Regenerate the final report so every issue is fixed. "
                "Keep the answer concise, cite only allowed citation IDs, disclose missing evidence, "
                "and keep not_investment_advice=true."
            ),
            user_payload={
                "agent_id": "research_synthesizer",
                "task": spec.task,
                "prompt_version": spec.prompt_version,
                "evidence_packet": packet,
                "prior_final_report": gated,
                "quality_gate": gate.model_dump(),
                "schema": spec.output_schema.model_json_schema(),
                "return_json_only": True,
            },
            max_tokens=_max_tokens_for_agent("research_synthesizer", client),
            temperature=0.1,
        )
    except Exception:
        gated["warnings"] = sorted(set(gated.get("warnings", []) + ["quality_gate_regeneration_failed:request_failed"]))
        return gated

    if not isinstance(llm_json, dict) or llm_json.get("__llm_error__"):
        reason = str(llm_json.get("__llm_error__", "malformed_json")) if isinstance(llm_json, dict) else "malformed_json"
        gated["warnings"] = sorted(set(gated.get("warnings", []) + [f"quality_gate_regeneration_failed:{reason}"]))
        return gated

    candidate = {
        **result,
        **llm_json,
        "agent_id": "research_synthesizer",
        "agent_name": spec.agent_name,
        "task": spec.task,
        "status": "completed",
        "reasoning_mode": "llm_reasoned",
        "not_investment_advice": True,
        "llm": {
            "used": True,
            "provider": getattr(client, "provider", None),
            "model": getattr(client, "model", None),
            "prompt_version": spec.prompt_version,
            "fallback_reason": None,
        },
        "guardrails": {"passed": True, "violations": []},
    }
    try:
        validated = spec.output_schema.model_validate(candidate).model_dump()
    except Exception:
        gated["warnings"] = sorted(set(gated.get("warnings", []) + ["quality_gate_regeneration_failed:schema_validation_failed"]))
        return gated

    citation_violations = validate_agent_citations(
        agent_id="research_synthesizer",
        output=validated,
        allowed_citation_ids=_allowed_citation_ids(packet, upstream, include_upstream=True),
        require_material_claim_citations=spec.requires_claim_citations,
    )
    guardrail_violations = validate_no_investment_advice(validated)
    regenerated_gate = evaluate_answer_quality(
        final_answer=validated,
        allowed_citation_ids={cid for cid in allowed_ids if cid},
        evidence_source_types=evidence_types,
    )
    if citation_violations or guardrail_violations or not regenerated_gate.passed:
        gated["warnings"] = sorted(set(gated.get("warnings", []) + ["quality_gate_regeneration_failed:validation_failed"]))
        return gated

    validated["warnings"] = sorted(set(validated.get("warnings", []) + ["quality_gate_regenerated_final_report"]))
    return validated


class ExpertAgentRuntime:
    """Orchestrates the 14-agent Deep Search pipeline.

    Usage::

        runtime = ExpertAgentRuntime()
        result = runtime.run(
            question="Why is AAPL up today?",
            ticker="AAPL",
            company_name="Apple Inc.",
            intent="price_movement",
            evidence_bundle=bundle,   # EvidenceBundle from EvidenceService
        )

    The result dict always contains:
        - agent_outputs: dict[agent_id, agent_output_dict]
        - agent_trace: list of trace event dicts
        - final_report: synthesizer output dict
        - audit_result: evidence auditor output dict
        - data_quality: str ("good" | "partial" | "poor" | "insufficient")
        - warnings: list[str]
        - not_investment_advice: True
    """

    def run(
        self,
        *,
        question: str,
        ticker: str,
        company_name: str = "",
        intent: str = "general",
        evidence_bundle: EvidenceBundle,
        options: dict[str, Any] | None = None,
        emit_event: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """Run the full Deep Search pipeline and return a structured result.

        Args:
            question: The original user question.
            ticker: Resolved ticker symbol (uppercase).
            company_name: Human-readable company name (may be empty).
            intent: Research intent string from the query plan.
            evidence_bundle: Pre-built EvidenceBundle from EvidenceService.
            options: Optional runtime overrides (reserved for future use).
            emit_event: Optional callback called with (event_name, payload_dict)
                        for streaming progress to callers.

        Returns:
            Dict with keys: agent_outputs, agent_trace, final_report, audit_result,
            data_quality, warnings, citations, not_investment_advice.
        """
        options = options or {}
        agent_order = _REGISTRY.default_deep_search_order()
        # Normalize EvidenceBundle to the flat dict agents expect
        bundle_dict = _bundle_to_dict(evidence_bundle, question)
        trace: list[dict[str, Any]] = []
        outputs: dict[str, dict[str, Any]] = {}
        raw_outputs: dict[str, dict[str, Any]] = {}
        all_warnings: list[str] = list(bundle_dict.get("warnings", []))

        def _emit(event: str, agent_id: str | None = None, status: str = "ok", message: str = "", **meta: Any) -> None:
            evt = _trace_event(event, agent_id, status, message, **meta)
            trace.append(evt)
            if emit_event:
                try:
                    emit_event(event, evt)
                except Exception:
                    pass

        _emit("data_collection_completed", status="ok", message="Evidence bundle assembled.")

        for agent_id in agent_order:
            started = time.perf_counter()
            _emit("agent_started", agent_id=agent_id, status="running", message=f"Starting {agent_id}.")
            try:
                agent_fn = AGENT_FUNCTIONS[agent_id]
                deterministic_upstream = outputs if agent_id == "evidence_auditor" else raw_outputs
                deterministic = agent_fn(bundle_dict, deterministic_upstream)
                raw_outputs[agent_id] = deterministic
                spec = AGENT_SPECS[agent_id]
                result = _apply_agent_reasoning(
                    agent_id=agent_id,
                    deterministic=deterministic,
                    bundle_dict=bundle_dict,
                    base_bundle=evidence_bundle,
                    upstream=outputs,
                    spec=spec,
                )
                if agent_id == "research_synthesizer":
                    result = _quality_gate_research_synthesizer(
                        result=result,
                        bundle_dict=bundle_dict,
                        upstream=outputs,
                        base_bundle=evidence_bundle,
                        spec=spec,
                    )
                # Extract and clean trace metadata from result
                trace_refinement_attempted = result.pop("_trace_refinement_attempted", False)
                trace_llm_provider = result.pop("_trace_llm_provider", None)
                trace_llm_model = result.pop("_trace_llm_model", None)
                trace_fallback_reason = result.pop("_trace_fallback_reason", None)
                trace_validation_error_type = result.pop("_trace_validation_error_type", None)

                outputs[agent_id] = result
                latency_ms = int((time.perf_counter() - started) * 1000)
                result_warnings = result.get("warnings", [])
                agent_failed = any(str(w).startswith("agent_failed") for w in result_warnings)
                _emit(
                    "agent_failed" if agent_failed else "agent_completed",
                    agent_id=agent_id,
                    status="failed" if agent_failed else "completed",
                    message=f"{agent_id} {'failed' if agent_failed else 'completed'} in {latency_ms}ms.",
                    latency_ms=latency_ms,
                    warnings=result_warnings[:3],
                    reasoning_mode=result.get("reasoning_mode", "deterministic"),
                    llm_provider=trace_llm_provider or ((result.get("llm") or {}).get("provider") if isinstance(result.get("llm"), dict) else None),
                    llm_model=trace_llm_model or ((result.get("llm") or {}).get("model") if isinstance(result.get("llm"), dict) else None),
                    fallback_reason=trace_fallback_reason or ((result.get("llm") or {}).get("fallback_reason") if isinstance(result.get("llm"), dict) else None),
                    was_refinement_attempted=trace_refinement_attempted,
                    validation_error_type=trace_validation_error_type,
                )
                all_warnings.extend(result_warnings)
            except Exception as exc:
                latency_ms = int((time.perf_counter() - started) * 1000)
                logger.warning("agent_error agent=%s ticker=%s error=%s", agent_id, ticker, type(exc).__name__)
                fallback = _fallback_output(agent_id, bundle_dict, exc)
                raw_outputs[agent_id] = fallback
                outputs[agent_id] = adapt_agent_output(agent_id, fallback, bundle_dict).model_dump()
                all_warnings.append(f"agent_error:{agent_id}:{type(exc).__name__}")
                _emit(
                    "agent_failed",
                    agent_id=agent_id,
                    status="failed",
                    message=f"{agent_id} raised {type(exc).__name__}.",
                    latency_ms=latency_ms,
                    error=type(exc).__name__,
                )

        final_report = outputs.get("research_synthesizer", {})
        audit_result = outputs.get("evidence_auditor", {})
        data_quality = _normalize_data_quality(audit_result.get("data_quality")) or (
            "partial" if any("failed" in w or "unavailable" in w for w in all_warnings) else "good"
        )
        deduplicated_warnings = sorted({w for w in all_warnings if w})
        _emit("pipeline_completed", status="ok", message="Deep Search pipeline complete.")
        return {
            "ticker": ticker,
            "company_name": company_name or bundle_dict.get("company_name", ""),
            "question": question,
            "intent": intent,
            "agent_outputs": outputs,
            "agent_trace": trace,
            "final_report": final_report,
            "audit_result": audit_result,
            "data_quality": data_quality,
            "warnings": deduplicated_warnings,
            "citations": bundle_dict.get("citations", []),
            "not_investment_advice": True,
        }


def _fallback_output(agent_id: str, bundle_dict: dict[str, Any], exc: Exception) -> dict[str, Any]:
    """Return a minimal safe fallback output for a crashed agent."""
    return {
        "agent_name": _REGISTRY.display_name(agent_id),
        "ticker": bundle_dict.get("ticker", ""),
        "company_name": bundle_dict.get("company_name", ""),
        "task": agent_id,
        "summary": f"{agent_id} failed gracefully.",
        "key_findings": [],
        "positive_signals": [],
        "negative_signals": [],
        "uncertainties": [],
        "confidence_score": 0,
        "citations": [],
        "warnings": [f"agent_failed:{type(exc).__name__}"],
        "not_investment_advice": True,
        "generated_at": _utc_iso(),
    }


def _normalize_data_quality(value: Any) -> str | None:
    mapping = {
        "excellent": "excellent",
        "good": "good",
        "partial": "partial",
        "poor": "poor",
        "insufficient": "insufficient",
        "high": "good",
        "low": "poor",
        "unknown": "partial",
    }
    return mapping.get(str(value)) if value is not None else None
