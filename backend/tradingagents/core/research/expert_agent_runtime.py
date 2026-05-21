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

import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any, Callable

from tradingagents.schemas.research import EvidenceBundle
from tradingagents.core.agents.registry import AgentRegistry, AGENT_FUNCTIONS

logger = logging.getLogger(__name__)

_REGISTRY = AgentRegistry()

# Controls which agents may receive LLM refinement.
# "synthesis_only" (default): only research_synthesizer
# "all": all patchable agents
# "none": no LLM refinement
_DEFAULT_LLM_REFINEMENT = "synthesis_only"

# Fields that the LLM patch prompt is allowed to modify.
# The LLM may only improve prose quality -- it must not alter
# citations, confidence scores, warnings, or structured data.
_PATCHABLE_FIELDS = {"summary", "key_findings", "executive_summary",
                     "what_happened", "why_it_matters", "final_research_summary"}


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_llm_configured() -> bool:
    """Return True if at least one LLM provider key appears to be set."""
    keys = [
        os.getenv("ANTHROPIC_API_KEY", ""),
        os.getenv("OPENAI_API_KEY", ""),
        os.getenv("DEEPSEEK_API_KEY", ""),
    ]
    return any(k and len(k) > 8 and not k.startswith("your_") and not k.startswith("sk-placeholder") for k in keys)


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
    return os.getenv("IMPERIA_AGENT_LLM_REFINEMENT", _DEFAULT_LLM_REFINEMENT).strip().lower()


def _should_refine(agent_id: str) -> bool:
    """Return True if this agent should receive LLM refinement."""
    if not _is_llm_configured():
        return False
    if not _REGISTRY.is_llm_patchable(agent_id):
        return False
    mode = _llm_refinement_mode()
    if mode == "none":
        return False
    if mode == "synthesis_only":
        return agent_id == "research_synthesizer"
    if mode == "all":
        return True
    return False


def _apply_llm_patch(agent_id: str, deterministic: dict[str, Any], bundle_dict: dict[str, Any]) -> dict[str, Any]:
    """Attempt to refine prose fields via LLM.

    Falls back to deterministic output on any failure.
    Only modifies _PATCHABLE_FIELDS -- never alters citations, warnings,
    confidence scores, or the not_investment_advice flag.
    """
    try:
        from tradingagents.infra.llm.llm_client import get_llm_client  # noqa: F401
        client = get_llm_client()
        prompt = (
            f"You are a research editor. Improve the prose quality of the following "
            f"research agent output fields. You may ONLY edit these fields: "
            f"{sorted(_PATCHABLE_FIELDS)}. "
            f"Do NOT change citations, warnings, confidence_score, not_investment_advice, "
            f"or any other structured fields. "
            f"Do NOT add investment advice, recommendations, or action language. "
            f"Return a JSON object with only the fields you changed.\n\n"
            f"Current output:\n{json.dumps(deterministic, indent=2)[:4000]}"
        )
        raw = client.complete(prompt, max_tokens=800)
        patch = json.loads(raw)
        result = dict(deterministic)
        for field, value in patch.items():
            if field in _PATCHABLE_FIELDS and isinstance(value, (str, list)):
                result[field] = value
        # Safety: always enforce not_investment_advice
        result["not_investment_advice"] = True
        return result
    except Exception as exc:
        logger.debug("LLM patch failed for %s -- using deterministic output: %s", agent_id, exc)
        return deterministic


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
                deterministic = agent_fn(bundle_dict, outputs)
                # Apply optional LLM refinement (research_synthesizer only by default)
                if _should_refine(agent_id):
                    result = _apply_llm_patch(agent_id, deterministic, bundle_dict)
                else:
                    result = deterministic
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
                )
                all_warnings.extend(result_warnings)
            except Exception as exc:
                latency_ms = int((time.perf_counter() - started) * 1000)
                logger.warning("agent_error agent=%s ticker=%s error=%s", agent_id, ticker, type(exc).__name__)
                fallback = _fallback_output(agent_id, bundle_dict, exc)
                outputs[agent_id] = fallback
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
        data_quality = audit_result.get("data_quality") or (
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
