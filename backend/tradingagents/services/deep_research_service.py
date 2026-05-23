"""DeepResearchService -- full specialized-agent research pipeline.

Deep Search flow:
  user question
    -> ticker resolver
    -> query router
    -> deep evidence bundle     (EvidenceService.build_deep_evidence)
    -> ExpertAgentRuntime.run() (all 14 specialized agents)
    -> DeepResearchResponse

DeepResearchService MUST call ExpertAgentRuntime for every deep request.
DeepResearchService MUST return agent_outputs, agent_trace, and audit result.
The Evidence Auditor MUST run last, always.
"""

from __future__ import annotations

import logging
import re
import uuid
from typing import Any

from tradingagents.core.query.query_plan import QueryPlan
from tradingagents.core.research.expert_agent_runtime import ExpertAgentRuntime
from tradingagents.schemas.research import (
    AgentOutput,
    AgentTraceEvent,
    Citation,
    DataQuality,
    DeepResearchResponse,
    FallbackResponse,
    EvidenceBundle,
    MovementDriver,
    Scenario,
)
from tradingagents.services.evidence_service import EvidenceService

logger = logging.getLogger(__name__)

_EVIDENCE_SVC = EvidenceService()
_RUNTIME = ExpertAgentRuntime()


class DeepResearchService:
    """Orchestrates the full Deep Search pipeline via ExpertAgentRuntime."""

    def __init__(self) -> None:
        self._evidence_svc = _EVIDENCE_SVC
        self._runtime = _RUNTIME

    def run(
        self,
        question: str,
        ticker: str,
        company_name: str = "",
        intent: str = "general",
        time_window: str = "1mo",
        research_id: str | None = None,
        emit_event: Any | None = None,
    ) -> DeepResearchResponse | FallbackResponse:
        """Run the full Deep Search pipeline.

        Always calls ExpertAgentRuntime. Never returns a generic LLM response.

        Args:
            question: The user's research question.
            ticker: Resolved ticker symbol (uppercase).
            company_name: Human-readable company name.
            intent: Routing intent from QueryRouter.
            time_window: Time window string.
            research_id: Optional caller-supplied UUID; one is generated if absent.
            emit_event: Optional callback(event_name, payload) for streaming progress.

        Returns:
            DeepResearchResponse or FallbackResponse -- always includes agent_outputs, agent_trace,
            audit_result, and not_investment_advice=True.
        """
        rid = research_id or str(uuid.uuid4())
        try:
            plan = QueryPlan(
                mode="deep",
                intent=intent,
                ticker=ticker,
                company_name=company_name,
                question=question,
                time_window=time_window,
            )

            # Step 1: Build comprehensive evidence bundle
            bundle: EvidenceBundle = self._evidence_svc.build_deep_evidence(plan)

            has_quote = any(item.source_type == "market" for item in bundle.evidence)
            has_news = any(item.source_type == "news" for item in bundle.evidence)
            has_fundamentals = any(item.source_type == "fundamentals" for item in bundle.evidence)

            # Determine failed categories
            failed_categories = []
            source_types = {item.source_type for item in bundle.evidence}
            if "market" not in source_types:
                failed_categories.append("quote")
            if "profile" not in source_types:
                failed_categories.append("profile")
            if "news" not in source_types:
                failed_categories.append("news")
            if "macro" not in source_types:
                failed_categories.append("macro")
            if "fundamentals" not in source_types:
                failed_categories.append("fundamentals")
            if "sec_filing" not in source_types:
                failed_categories.append("filings")
            if "sentiment" not in source_types:
                failed_categories.append("sentiment")
            if "insider" not in source_types:
                failed_categories.append("insider")

            if len(bundle.evidence) == 0 or (not has_quote and not has_news and not has_fundamentals):
                logger.warning(
                    "Deep research evidence insufficient: evidence_len=%d, has_quote=%s, has_news=%s, has_fundamentals=%s. Triggering fallback.",
                    len(bundle.evidence), has_quote, has_news, has_fundamentals
                )
                from tradingagents.services.fallback_service import FallbackService
                from tradingagents.utils.formatting import sanitize_response_output

                available_context = {}
                for item in bundle.evidence:
                    if item.source_type == "profile":
                        available_context["profile"] = item.data
                    elif item.source_type == "market":
                        available_context["quote"] = item.data
                    elif item.source_type == "fundamentals":
                        available_context["fundamentals"] = item.data

                return sanitize_response_output(
                    FallbackService().generate_fallback(
                        question=question,
                        ticker=ticker,
                        company_name=company_name,
                        intent=intent,
                        failed_categories=failed_categories,
                        available_context=available_context,
                    )
                )

            # Step 2: Run all 14 specialized agents via ExpertAgentRuntime
            # This is the Deep Search invariant -- never bypass this call.
            raw = self._runtime.run(
                question=question,
                ticker=ticker,
                company_name=company_name,
                intent=intent,
                evidence_bundle=bundle,
                emit_event=emit_event,
            )

            # Step 3: Convert raw runtime output to typed DeepResearchResponse
            from tradingagents.utils.formatting import sanitize_response_output
            return sanitize_response_output(self._build_response(rid, plan, bundle, raw))

        except Exception as exc:
            logger.error("Unexpected error in DeepResearchService.run: %s. Falling back.", exc, exc_info=True)
            from tradingagents.services.fallback_service import FallbackService
            from tradingagents.utils.formatting import sanitize_response_output
            return sanitize_response_output(
                FallbackService().generate_fallback(
                    question=question,
                    ticker=ticker,
                    company_name=company_name,
                    intent=intent,
                    failed_categories=["quote", "profile", "news", "fundamentals", "filings"],
                )
            )

    # ------------------------------------------------------------------
    # Private: response assembly
    # ------------------------------------------------------------------

    def _build_response(
        self,
        research_id: str,
        plan: QueryPlan,
        bundle: EvidenceBundle,
        raw: dict[str, Any],
    ) -> DeepResearchResponse:
        """Convert ExpertAgentRuntime output to a typed DeepResearchResponse."""
        agent_outputs_raw: dict[str, dict] = raw.get("agent_outputs", {})
        trace_raw: list[dict] = raw.get("agent_trace", [])
        final_report: dict = raw.get("final_report", {})
        audit_result: dict = raw.get("audit_result", {})
        warnings = raw.get("warnings", [])

        final_report, warnings, modified = _apply_auditor_gate(final_report, audit_result, warnings, bundle)
        if modified and "research_synthesizer" in agent_outputs_raw:
            agent_outputs_raw = dict(agent_outputs_raw)
            agent_outputs_raw["research_synthesizer"] = {
                **agent_outputs_raw["research_synthesizer"],
                **final_report,
                "warnings": sorted(set(agent_outputs_raw["research_synthesizer"].get("warnings", []) + ["final_report_modified_by_auditor"])),
                "not_investment_advice": True,
            }

        # Convert agent outputs to typed AgentOutput schema (strips internal fields)
        typed_outputs: dict[str, AgentOutput] = {}
        for agent_id, output_dict in agent_outputs_raw.items():
            typed_outputs[agent_id] = _to_agent_output(agent_id, output_dict)

        # Convert trace events to typed AgentTraceEvent schema
        typed_trace: list[AgentTraceEvent] = []
        for evt in trace_raw:
            try:
                typed_trace.append(AgentTraceEvent.model_validate(evt))
            except Exception:
                pass

        # Citations come from the EvidenceBundle (authoritative source)
        citations: list[Citation] = list(bundle.citations)

        # Build data quality from audit result
        data_quality = _build_data_quality(audit_result, warnings)

        # Extract structured content from final report
        executive_summary = final_report.get("executive_summary") or final_report.get("summary", "")
        direct_answer = final_report.get("direct_answer") or executive_summary
        what_happened = final_report.get("what_happened", "")
        price_action = final_report.get("price_action", "")
        news_catalysts = final_report.get("news_catalysts", [])
        fundamentals_context = final_report.get("fundamentals_context", "")
        macro_context = final_report.get("macro_context", "")
        earnings_context = final_report.get("earnings_context", "")
        filings_context = final_report.get("filings_context", "")
        what_to_watch_next: list[str] = final_report.get("what_to_watch_next", [])
        factors_to_research: list[str] = final_report.get("factors_to_research", [])
        key_risks: list[str] = [r for r in (final_report.get("key_risks") or final_report.get("risks") or []) if r]

        # Build key drivers from price_action + news_event agents
        key_drivers = _build_key_drivers(agent_outputs_raw, bundle.ticker)

        # Build scenarios from balanced_thesis agent
        bull_case, base_case, bear_case = _build_scenarios(agent_outputs_raw, bundle.ticker)

        # Follow-up questions
        follow_up_questions = [
            f"What are the top risks for {bundle.ticker}?",
            f"How do recent earnings affect the {bundle.ticker} research picture?",
            f"What do recent SEC filings say about {bundle.ticker}?",
            "What is the macro environment impact?",
            "How does this compare to sector peers?",
        ]

        return DeepResearchResponse(
            research_id=research_id,
            ticker=bundle.ticker,
            company_name=bundle.company_name or plan.company_name or "",
            question=plan.question,
            status="completed",
            executive_summary=executive_summary,
            direct_answer=direct_answer,
            answer=direct_answer,
            what_happened=what_happened,
            price_action=price_action,
            news_catalysts=news_catalysts if isinstance(news_catalysts, list) else [],
            fundamentals_context=fundamentals_context,
            macro_context=macro_context,
            earnings_context=earnings_context,
            filings_context=filings_context,
            key_drivers=key_drivers,
            agent_outputs=typed_outputs,
            agent_trace=typed_trace,
            bull_case=bull_case,
            base_case=base_case,
            bear_case=bear_case,
            risks=key_risks[:5],
            what_to_watch_next=what_to_watch_next[:5],
            citations=citations,
            warnings=warnings,
            data_quality=data_quality,
            follow_up_questions=follow_up_questions,
        )


def _apply_auditor_gate(
    final_report: dict[str, Any],
    audit_result: dict[str, Any],
    warnings: list[str],
    bundle: EvidenceBundle,
) -> tuple[dict[str, Any], list[str], bool]:
    """Enforce Evidence Auditor output before building the user response."""
    safe = audit_result.get("final_answer_safe") is True
    recommended = audit_result.get("recommended_action")
    fabricated = [str(cid) for cid in audit_result.get("fabricated_citation_ids", []) if cid]
    advice_violations = audit_result.get("advice_language_violations") or []
    modified = False
    gated = dict(final_report)
    warning_set = set(warnings)

    if fabricated:
        gated = _remove_fabricated_citations(gated, set(fabricated))
        warning_set.add("final_report_modified_by_auditor:fabricated_citations_removed")
        modified = True

    if gated.get("not_investment_advice") is not True:
        gated["not_investment_advice"] = True
        warning_set.add("final_report_modified_by_auditor:not_investment_advice_forced")
        modified = True

    if advice_violations or recommended == "reject_and_regenerate":
        # Fabricated-citation-only failures can be released after citation removal.
        if advice_violations:
            gated = _safe_auditor_fallback(bundle, audit_result)
            warning_set.add("final_report_modified_by_auditor:unsafe_advice_language_replaced")
            modified = True

    if not safe and not modified:
        warning_set.add("final_report_modified_by_auditor:degraded_release")
        gated["not_investment_advice"] = True
        modified = True

    return gated, sorted(warning_set), modified


def _remove_fabricated_citations(value: Any, fabricated: set[str]) -> Any:
    if isinstance(value, dict):
        result: dict[str, Any] = {}
        for key, child in value.items():
            if key in {"citation_ids", "citations", "citations_used"} and isinstance(child, list):
                result[key] = [
                    item
                    for item in child
                    if not (
                        (isinstance(item, str) and item in fabricated)
                        or (isinstance(item, dict) and str(item.get("id") or item.get("citation_id")) in fabricated)
                    )
                ]
            else:
                result[key] = _remove_fabricated_citations(child, fabricated)
        return result
    if isinstance(value, list):
        return [_remove_fabricated_citations(item, fabricated) for item in value]
    if isinstance(value, str):
        cleaned = value
        for citation_id in fabricated:
            cleaned = re.sub(rf"\s*\[cit:{re.escape(citation_id)}\]", "", cleaned)
        return cleaned
    return value


def _safe_auditor_fallback(bundle: EvidenceBundle, audit_result: dict[str, Any]) -> dict[str, Any]:
    citation_ids = [citation.id for citation in bundle.citations[:5]]
    direct = (
        f"The available evidence for {bundle.ticker} could not support the generated report safely. "
        "This fallback is limited to source-backed observations and data-quality notes."
    )
    return {
        "summary": direct,
        "executive_summary": direct,
        "direct_answer": direct,
        "what_happened": "A safe final report was substituted because the prior draft failed research-safety checks.",
        "why_it_matters": "Research outputs should remain source-cited, neutral, and free of action-oriented advice.",
        "final_research_summary": direct,
        "citations_used": citation_ids,
        "key_findings": [
            "Review the source list and specialist-agent details for the underlying evidence.",
            f"Audit action: {audit_result.get('recommended_action', 'unknown')}.",
        ],
        "risks": ["Evidence quality or safety checks limited the final synthesis."],
        "key_risks": ["Evidence quality or safety checks limited the final synthesis."],
        "what_to_watch_next": ["Verify primary sources", "Re-run Deep Search after data sources refresh"],
        "warnings": ["final_report_modified_by_auditor"],
        "confidence_score": 20,
        "citation_ids": citation_ids,
        "not_investment_advice": True,
    }


# ------------------------------------------------------------------
# Conversion helpers
# ------------------------------------------------------------------

def _to_agent_output(agent_id: str, raw: dict[str, Any]) -> AgentOutput:
    """Convert a raw agent output dict to the typed AgentOutput schema."""
    agent_warnings = raw.get("warnings", [])
    failed = any(str(w).startswith("agent_failed") for w in agent_warnings)
    confidence = raw.get("confidence_score", 0)
    status = raw.get("status")
    if failed:
        public_status = "failed"
    elif status == "llm_fallback":
        public_status = "llm_fallback"
    else:
        public_status = "completed"
    return AgentOutput(
        agent_id=agent_id,
        agent_name=raw.get("agent_name", agent_id),
        status=public_status,
        task=raw.get("task", ""),
        summary=raw.get("summary", ""),
        key_findings=_claim_texts(raw.get("key_findings", [])),
        confidence=max(0, min(100, int(confidence))),
        citations=_citation_ids(raw),
        warnings=agent_warnings,
        reasoning_mode=raw.get("reasoning_mode", "deterministic"),
        llm=_safe_llm_metadata(raw.get("llm", {})),
        guardrails=_safe_guardrail_metadata(raw.get("guardrails", {})),
        not_investment_advice=True,
    )


def _build_data_quality(audit_result: dict[str, Any], bundle_warnings: list[str]) -> DataQuality:
    """Build a DataQuality model from the evidence auditor output."""
    quality_str = audit_result.get("data_quality", "partial")
    quality_map = {
        "excellent": "excellent", "good": "good",
        "partial": "partial", "poor": "poor", "insufficient": "insufficient",
        "high": "good", "low": "poor", "unknown": "partial",
    }
    overall = quality_map.get(quality_str, "partial")
    fabricated = audit_result.get("fabricated_citation_ids", [])
    failed_providers = audit_result.get("failed_providers", [])
    notes: list[str] = []
    if audit_result.get("final_answer_safe"):
        notes.append("Report passed the Evidence Auditor quality check.")
    if fabricated:
        notes.append(f"{len(fabricated)} citation reference(s) could not be verified.")
    if audit_result.get("advice_language_violations"):
        notes.append("Advisory language check performed.")

    # Frontend-expected fields
    providers_used = audit_result.get("providers_used", [])
    total_citations = audit_result.get("total_citations", 0)
    verified_citations = audit_result.get("verified_citations", 0)
    coverage = min(1.0, verified_citations / max(1, total_citations)) if total_citations else 0.5
    fab_risk = "high" if len(fabricated) > 2 else "medium" if fabricated else "low"

    return DataQuality(
        overall=overall,
        missing_sources=failed_providers[:5],
        provider_warnings=[w for w in bundle_warnings if "unavailable" in w or "failed" in w][:5],
        auditor_notes=notes,
        providers_used=providers_used[:10],
        warnings=[w for w in bundle_warnings[:5]],
        citation_coverage=round(coverage, 2),
        fabrication_risk=fab_risk,
    )


def _build_key_drivers(agent_outputs: dict[str, dict], ticker: str) -> list[MovementDriver]:
    """Build MovementDriver list from price_action and news_event agent outputs."""
    drivers: list[MovementDriver] = []
    price_result = agent_outputs.get("price_action", {})
    price_summary = (
        price_result.get("price_movement_summary")
        or price_result.get("movement_explanation")
        or price_result.get("summary")
    )
    if price_summary:
        cids = _citation_ids(price_result)[:2]
        drivers.append(MovementDriver(
            label="Price Action",
            summary=price_summary[:200],
            driver=price_summary[:200],
            direction="neutral",
            magnitude="moderate",
            evidence=_claim_texts(price_result.get("key_findings", []))[:2],
            citations=cids,
            citation_ids=cids,
        ))
    news_result = agent_outputs.get("news_event", {})
    news_items = news_result.get("material_news") or news_result.get("material_events") or []
    for item in news_items[:2]:
        title = item.get("title", "")
        if title:
            item_cids = item.get("citation_ids", [])[:2]
            drivers.append(MovementDriver(
                label="News Event",
                summary=title[:200],
                driver=title[:200],
                direction="neutral",
                magnitude="moderate",
                evidence=[(item.get("snippet") or item.get("rationale") or "")[:120]] if (item.get("snippet") or item.get("rationale")) else [],
                citations=item_cids,
                citation_ids=item_cids,
            ))
    return drivers


def _build_scenarios(
    agent_outputs: dict[str, dict], ticker: str
) -> tuple[Scenario | None, Scenario | None, Scenario | None]:
    """Extract bull/base/bear Scenario objects from balanced_thesis output."""
    balanced = agent_outputs.get("balanced_thesis", {})
    bull_view = balanced.get("bull_view") or balanced.get("bull_case") or {}
    bear_view = balanced.get("bear_view") or balanced.get("bear_case") or {}
    scenario_fw = balanced.get("scenario_framework") or {}
    base_view = balanced.get("base_case") or {}

    def _scenario_factors(view: dict, key: str = "supporting_claims") -> list[str]:
        return _claim_texts(view.get(key) or view.get("supporting_evidence") or [])[:3]

    bull_summary = bull_view.get("thesis_summary") or f"Constructive research factors for {ticker}."
    bull_factors = _scenario_factors(bull_view)
    bull_cids = (bull_view.get("citation_ids") or [])[:3]
    bull_case = Scenario(
        label="Constructive Case",
        summary=bull_summary,
        thesis=bull_summary,
        key_factors=bull_factors,
        drivers=bull_factors,
        citations=bull_cids,
        citation_ids=bull_cids,
    ) if bull_view else None

    bear_summary = bear_view.get("thesis_summary") or f"Cautious research factors for {ticker}."
    bear_factors = _scenario_factors(bear_view)
    bear_cids = (bear_view.get("citation_ids") or [])[:3]
    bear_case = Scenario(
        label="Cautious Case",
        summary=bear_summary,
        thesis=bear_summary,
        key_factors=bear_factors,
        drivers=bear_factors,
        citations=bear_cids,
        citation_ids=bear_cids,
    ) if bear_view else None

    base_summary = base_view.get("thesis_summary") or scenario_fw.get("base_case") or "Mixed evidence requires source verification."
    base_cids = (base_view.get("citation_ids") or [])[:3]
    base_case = Scenario(
        label="Base Case",
        summary=base_summary,
        thesis=base_summary,
        key_factors=[],
        drivers=[],
        citations=base_cids,
        citation_ids=base_cids,
    ) if scenario_fw or base_view else None

    return bull_case, base_case, bear_case


def _claim_texts(items: Any) -> list[str]:
    """Return displayable strings from legacy strings or strict EvidenceClaim dicts."""
    if not isinstance(items, list):
        return []
    result: list[str] = []
    for item in items:
        if isinstance(item, str):
            result.append(item)
        elif isinstance(item, dict):
            text = item.get("claim") or item.get("summary") or item.get("description") or item.get("title")
            if text:
                result.append(str(text))
    return result


def _citation_ids(raw: dict[str, Any]) -> list[str]:
    ids = raw.get("citation_ids") or raw.get("citations") or raw.get("citations_used") or []
    if not isinstance(ids, list):
        return []
    result: list[str] = []
    for item in ids:
        if isinstance(item, str):
            result.append(item)
        elif isinstance(item, dict):
            citation_id = item.get("id") or item.get("citation_id")
            if citation_id:
                result.append(str(citation_id))
    return list(dict.fromkeys(result))


def _safe_llm_metadata(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {"used": False}
    return {
        "used": bool(raw.get("used")),
        "provider": raw.get("provider") if isinstance(raw.get("provider"), str) else None,
        "model": raw.get("model") if isinstance(raw.get("model"), str) else None,
        "prompt_version": raw.get("prompt_version") if isinstance(raw.get("prompt_version"), str) else None,
        "fallback_reason": raw.get("fallback_reason") if isinstance(raw.get("fallback_reason"), str) else None,
    }


def _safe_guardrail_metadata(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {"passed": True, "violations": []}
    violations = raw.get("violations", [])
    return {
        "passed": bool(raw.get("passed", True)),
        "violations": [str(v) for v in violations[:5]] if isinstance(violations, list) else [],
    }
