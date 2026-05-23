"""Selected-agent runtime for Fast Answer.

Fast Answer uses a small intent-specific subset of specialist agents, then the
same final synthesizer and deterministic auditor used by Deep Search. It never
calls the full ExpertAgentRuntime.run pipeline.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from tradingagents.core.agents.registry import AGENT_FUNCTIONS
from tradingagents.core.agents.specs import AGENT_SPECS
from tradingagents.core.research import expert_agent_runtime as runtime_helpers
from tradingagents.schemas.research import EvidenceBundle

logger = logging.getLogger(__name__)


@dataclass
class FastAgentResearch:
    selected_agents: list[str] = field(default_factory=list)
    agent_outputs: dict[str, dict[str, Any]] = field(default_factory=dict)
    final_report: dict[str, Any] = field(default_factory=dict)
    audit_result: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


_PRICE_INTENTS = {"price_movement", "why_moving", "price_action", "latest_news"}
_FUNDAMENTAL_INTENTS = {"fundamentals_snapshot", "company_overview", "valuation"}
_RISK_INTENTS = {"risk_review", "risks_snapshot"}
_EARNINGS_INTENTS = {"earnings", "earnings_date", "earnings_snapshot", "pre_earnings"}
_MACRO_INTENTS = {"macro_impact", "macro_summary", "market_summary", "macro_exposure", "geopolitical_impact"}
_FILINGS_INTENTS = {"filings", "filing_deep_dive"}
_COMPARISON_INTENTS = {"comparison", "compare_quick"}


def run_fast_selected_agents(
    *,
    question: str,
    intent: str,
    evidence_bundle: EvidenceBundle,
) -> FastAgentResearch:
    """Run only the selected Fast Answer agents plus final synthesis and audit."""
    bundle_dict = runtime_helpers._bundle_to_dict(evidence_bundle, question)
    selected_agents = _selected_agents_for_intent(intent)
    outputs: dict[str, dict[str, Any]] = {}
    raw_outputs: dict[str, dict[str, Any]] = {}
    warnings: list[str] = list(bundle_dict.get("warnings", []))

    for agent_id in selected_agents + ["research_synthesizer", "evidence_auditor"]:
        try:
            deterministic_upstream = outputs if agent_id == "evidence_auditor" else raw_outputs
            deterministic = AGENT_FUNCTIONS[agent_id](bundle_dict, deterministic_upstream)
            raw_outputs[agent_id] = deterministic
            spec = AGENT_SPECS[agent_id]
            result = runtime_helpers._apply_agent_reasoning(
                agent_id=agent_id,
                deterministic=deterministic,
                bundle_dict=bundle_dict,
                base_bundle=evidence_bundle,
                upstream=outputs,
                spec=spec,
            )
            if agent_id == "research_synthesizer":
                result = runtime_helpers._quality_gate_research_synthesizer(
                    result=result,
                    bundle_dict=bundle_dict,
                    upstream=outputs,
                    base_bundle=evidence_bundle,
                    spec=spec,
                )
            _strip_trace_fields(result)
            outputs[agent_id] = result
            warnings.extend(str(w) for w in result.get("warnings", []) if w)
        except Exception as exc:
            logger.debug("fast_selected_agent_failed agent=%s error=%s", agent_id, type(exc).__name__)
            warnings.append(f"fast_agent_failed:{agent_id}:{type(exc).__name__}")

    return FastAgentResearch(
        selected_agents=selected_agents,
        agent_outputs=outputs,
        final_report=outputs.get("research_synthesizer", {}),
        audit_result=outputs.get("evidence_auditor", {}),
        warnings=sorted({w for w in warnings if w}),
    )


def _selected_agents_for_intent(intent: str) -> list[str]:
    normalized = (intent or "general").strip().lower()
    if normalized in _PRICE_INTENTS:
        return ["price_action", "news_event", "market_context", "research_factors", "risk", "balanced_thesis"]
    if normalized in _FUNDAMENTAL_INTENTS:
        return ["fundamentals", "valuation", "research_factors", "risk", "balanced_thesis"]
    if normalized in _RISK_INTENTS:
        return ["fundamentals", "sec_filings", "market_context", "risk", "balanced_thesis"]
    if normalized in _EARNINGS_INTENTS:
        return ["earnings", "fundamentals", "news_event", "research_factors", "risk", "balanced_thesis"]
    if normalized in _MACRO_INTENTS:
        return ["market_context", "news_event", "fundamentals", "research_factors", "risk", "balanced_thesis"]
    if normalized in _FILINGS_INTENTS:
        return ["sec_filings", "research_factors", "risk", "balanced_thesis"]
    if normalized in _COMPARISON_INTENTS:
        return ["price_action", "fundamentals", "valuation", "research_factors", "risk", "balanced_thesis"]
    return ["price_action", "news_event", "fundamentals", "research_factors", "risk", "balanced_thesis"]


def _strip_trace_fields(result: dict[str, Any]) -> None:
    for key in (
        "_trace_refinement_attempted",
        "_trace_llm_provider",
        "_trace_llm_model",
        "_trace_fallback_reason",
        "_trace_validation_error_type",
    ):
        result.pop(key, None)


__all__ = ["FastAgentResearch", "run_fast_selected_agents"]
