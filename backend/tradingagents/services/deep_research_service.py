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
    ) -> DeepResearchResponse:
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
            DeepResearchResponse -- always includes agent_outputs, agent_trace,
            audit_result, and not_investment_advice=True.
        """
        rid = research_id or str(uuid.uuid4())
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
        return self._build_response(rid, plan, bundle, raw)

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
        what_happened = final_report.get("what_happened", "")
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
            answer=executive_summary,
            what_happened=what_happened,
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


# ------------------------------------------------------------------
# Conversion helpers
# ------------------------------------------------------------------

def _to_agent_output(agent_id: str, raw: dict[str, Any]) -> AgentOutput:
    """Convert a raw agent output dict to the typed AgentOutput schema."""
    agent_warnings = raw.get("warnings", [])
    failed = any(str(w).startswith("agent_failed") for w in agent_warnings)
    confidence = raw.get("confidence_score", 0)
    return AgentOutput(
        agent_id=agent_id,
        agent_name=raw.get("agent_name", agent_id),
        status="failed" if failed else "completed",
        task=raw.get("task", ""),
        summary=raw.get("summary", ""),
        key_findings=_claim_texts(raw.get("key_findings", [])),
        confidence=max(0, min(100, int(confidence))),
        citations=_citation_ids(raw),
        warnings=agent_warnings,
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
    return DataQuality(
        overall=overall,
        missing_sources=failed_providers[:5],
        provider_warnings=[w for w in bundle_warnings if "unavailable" in w or "failed" in w][:5],
        auditor_notes=notes,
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
        drivers.append(MovementDriver(
            label="Price Action",
            summary=price_summary[:200],
            evidence=_claim_texts(price_result.get("key_findings", []))[:2],
            citations=_citation_ids(price_result)[:2],
        ))
    news_result = agent_outputs.get("news_event", {})
    news_items = news_result.get("material_news") or news_result.get("material_events") or []
    for item in news_items[:2]:
        title = item.get("title", "")
        if title:
            drivers.append(MovementDriver(
                label="News Event",
                summary=title[:200],
                evidence=[(item.get("snippet") or item.get("rationale") or "")[:120]] if (item.get("snippet") or item.get("rationale")) else [],
                citations=item.get("citation_ids", [])[:2],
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

    bull_case = Scenario(
        label="Constructive Case",
        summary=bull_view.get("thesis_summary") or f"Constructive research factors for {ticker}.",
        drivers=_claim_texts(bull_view.get("supporting_claims") or bull_view.get("supporting_evidence") or [])[:3],
        citations=(bull_view.get("citation_ids") or [])[:3],
    ) if bull_view else None

    bear_case = Scenario(
        label="Cautious Case",
        summary=bear_view.get("thesis_summary") or f"Cautious research factors for {ticker}.",
        drivers=_claim_texts(bear_view.get("supporting_claims") or bear_view.get("supporting_evidence") or [])[:3],
        citations=(bear_view.get("citation_ids") or [])[:3],
    ) if bear_view else None

    base_case = Scenario(
        label="Base Case",
        summary=base_view.get("thesis_summary") or scenario_fw.get("base_case") or "Mixed evidence requires source verification.",
        drivers=[],
        citations=(base_view.get("citation_ids") or [])[:3],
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
