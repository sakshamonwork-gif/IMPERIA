"""Adapters from legacy deterministic agent dicts to strict agent schemas."""

from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError

from tradingagents.core.agents.specs import AGENT_SPECS
from tradingagents.schemas.agents import (
    BalancedThesisAgentOutput,
    BaseSpecialistAgentOutput,
    EarningsAgentOutput,
    EvidenceAuditorAgentOutput,
    EvidenceClaim,
    FilingsAgentOutput,
    FundamentalsAgentOutput,
    InsiderInstitutionalAgentOutput,
    MarketContextAgentOutput,
    MaterialFiling,
    MaterialNewsEvent,
    NewsAgentOutput,
    PriceActionAgentOutput,
    ResearchFactorsAgentOutput,
    ResearchSynthesizerAgentOutput,
    RiskAgentOutput,
    RiskItem,
    SentimentAgentOutput,
    ThesisScenario,
    ValuationAgentOutput,
)


_CIT_RE = re.compile(r"\[cit:([^\]]+)\]")


def adapt_agent_output(agent_id: str, raw: dict[str, Any], bundle_dict: dict[str, Any]) -> BaseSpecialistAgentOutput:
    adapter = _ADAPTERS.get(agent_id)
    if adapter is None:
        return _safe_model(AGENT_SPECS[agent_id].output_schema, _base_payload(agent_id, raw, bundle_dict))
    return adapter(raw, bundle_dict)


def to_price_action_output(raw: dict[str, Any], bundle_dict: dict[str, Any]) -> PriceActionAgentOutput:
    quote = bundle_dict.get("quote") or {}
    volume = _float_or_none(quote.get("volume"))
    avg_volume = _float_or_none(quote.get("avg_volume"))
    relative_volume = _float_or_none(raw.get("relative_volume"))
    if relative_volume is None and volume is not None and avg_volume:
        relative_volume = volume / avg_volume
    change_pct = _float_or_none(quote.get("change_pct"))
    direction = "unknown"
    if change_pct is not None:
        direction = "up" if change_pct > 0 else "down" if change_pct < 0 else "flat"
    payload = {
        **_base_payload("price_action", raw, bundle_dict),
        "price": _float_or_none(quote.get("price")),
        "change_pct": change_pct,
        "volume": volume,
        "avg_volume": avg_volume,
        "relative_volume": relative_volume,
        "unusual_movement_flag": bool(raw.get("unusual_movement_flag")),
        "movement_direction": direction,
        "movement_explanation": _str(raw.get("price_movement_summary") or raw.get("summary")),
    }
    return _safe_model(PriceActionAgentOutput, payload)


def to_news_output(raw: dict[str, Any], bundle_dict: dict[str, Any]) -> NewsAgentOutput:
    citation_ids = _citation_ids(raw)
    material_events: list[MaterialNewsEvent] = []
    for item in _list_of_dicts(raw.get("material_news")):
        title = _str(item.get("title"))
        item_citations = _dedupe(_extract_citations_from_text(title) + _extract_citations_from_text(_str(item.get("snippet"))) + citation_ids[:1])
        material_events.append(
            MaterialNewsEvent(
                title=title,
                catalyst_type=_catalyst_type(title),
                direction=_news_direction(title),
                materiality_score=0.75 if title else 0.0,
                rationale=_str(item.get("snippet"))[:240] or "Keyword-based deterministic materiality candidate.",
                citation_ids=item_citations,
            )
        )
    payload = {
        **_base_payload("news_event", raw, bundle_dict),
        "news_item_count": int(raw.get("news_item_count") or len(bundle_dict.get("news") or [])),
        "material_events": material_events,
    }
    return _safe_model(NewsAgentOutput, payload)


def to_market_context_output(raw: dict[str, Any], bundle_dict: dict[str, Any]) -> MarketContextAgentOutput:
    indicators = raw.get("macro_indicators") or {}
    payload = {
        **_base_payload("market_context", raw, bundle_dict),
        "fed_funds_rate": _float_or_none(indicators.get("fed_funds_rate")),
        "cpi_yoy": _float_or_none(indicators.get("cpi_yoy")),
        "gdp_growth": _float_or_none(indicators.get("gdp_growth")),
        "unemployment_rate": _float_or_none(indicators.get("unemployment_rate")),
        "ten_year_yield": _float_or_none(indicators.get("ten_year_yield")),
        "market_context": _str(raw.get("summary")),
    }
    return _safe_model(MarketContextAgentOutput, payload)


def to_sentiment_output(raw: dict[str, Any], bundle_dict: dict[str, Any]) -> SentimentAgentOutput:
    payload = {
        **_base_payload("sentiment", raw, bundle_dict),
        "sentiment_label": _str(raw.get("sentiment_label") or "unknown"),
        "sentiment_score": _bounded_float(raw.get("sentiment_score"), -1, 1),
        "signal_count": int(raw.get("signal_count") or 0),
        "sentiment_explanation": _str(raw.get("summary")),
    }
    return _safe_model(SentimentAgentOutput, payload)


def to_fundamentals_output(raw: dict[str, Any], bundle_dict: dict[str, Any]) -> FundamentalsAgentOutput:
    payload = {
        **_base_payload("fundamentals", raw, bundle_dict),
        "pe_ratio": _float_or_none(raw.get("pe_ratio")),
        "forward_pe": _float_or_none(raw.get("forward_pe")),
        "market_cap": _float_or_none(raw.get("market_cap")),
        "revenue": _float_or_none(raw.get("revenue")),
        "profit_margin": _float_or_none(raw.get("profit_margin")),
        "revenue_growth": _float_or_none(raw.get("revenue_growth")),
        "eps": _float_or_none(raw.get("eps")),
        "debt_to_equity": _float_or_none(raw.get("debt_to_equity")),
    }
    return _safe_model(FundamentalsAgentOutput, payload)


def to_earnings_output(raw: dict[str, Any], bundle_dict: dict[str, Any]) -> EarningsAgentOutput:
    beats = int(raw.get("beats") or 0)
    misses = int(raw.get("misses") or 0)
    trend = "unknown"
    if beats > misses and beats:
        trend = "positive"
    elif misses > beats and misses:
        trend = "negative"
    elif beats or misses:
        trend = "mixed"
    payload = {
        **_base_payload("earnings", raw, bundle_dict),
        "beats": beats,
        "misses": misses,
        "next_earnings_date": raw.get("next_earnings_date"),
        "earnings_history_count": int(raw.get("earnings_history_count") or 0),
        "earnings_trend": trend,
    }
    return _safe_model(EarningsAgentOutput, payload)


def to_filings_output(raw: dict[str, Any], bundle_dict: dict[str, Any]) -> FilingsAgentOutput:
    citation_ids = _citation_ids(raw)
    material_filings = [
        MaterialFiling(
            form_type=_str(item.get("form_type")),
            filed_at=_str(item.get("filed_at")),
            description=_str(item.get("description")),
            materiality="medium",
            citation_ids=citation_ids[:1],
        )
        for item in _list_of_dicts(raw.get("material_filings"))
    ]
    payload = {
        **_base_payload("sec_filings", raw, bundle_dict),
        "filing_count": int(raw.get("filing_count") or 0),
        "material_filing_count": int(raw.get("material_filing_count") or len(material_filings)),
        "material_filings": material_filings,
    }
    return _safe_model(FilingsAgentOutput, payload)


def to_valuation_output(raw: dict[str, Any], bundle_dict: dict[str, Any]) -> ValuationAgentOutput:
    payload = {
        **_base_payload("valuation", raw, bundle_dict),
        "pe_ratio": _float_or_none(raw.get("pe_ratio")),
        "forward_pe": _float_or_none(raw.get("forward_pe")),
        "price_to_sales": _float_or_none(raw.get("price_to_sales")),
        "price_to_book": _float_or_none(raw.get("price_to_book")),
        "ev_to_ebitda": _float_or_none(raw.get("ev_to_ebitda")),
        "valuation_context": _str(raw.get("summary")),
    }
    return _safe_model(ValuationAgentOutput, payload)


def to_insider_institutional_output(raw: dict[str, Any], bundle_dict: dict[str, Any]) -> InsiderInstitutionalAgentOutput:
    payload = {
        **_base_payload("insider_institutional", raw, bundle_dict),
        "transaction_count": int(raw.get("transaction_count") or 0),
        "buy_count": int(raw.get("buy_count") or 0),
        "sell_count": int(raw.get("sell_count") or 0),
        "institutional_summary": _str(raw.get("institutional_summary") or raw.get("summary")),
    }
    return _safe_model(InsiderInstitutionalAgentOutput, payload)


def to_research_factors_output(raw: dict[str, Any], bundle_dict: dict[str, Any]) -> ResearchFactorsAgentOutput:
    payload = {
        **_base_payload("research_factors", raw, bundle_dict),
        "low_confidence_agents": _str_list(raw.get("low_confidence_agents")),
        "warning_agents": _str_list(raw.get("warning_agents")),
        "uncovered_areas": _str_list(raw.get("uncovered_areas")),
        "what_to_verify_next": _str_list(raw.get("what_to_verify_next")),
    }
    return _safe_model(ResearchFactorsAgentOutput, payload)


def to_risk_output(raw: dict[str, Any], bundle_dict: dict[str, Any]) -> RiskAgentOutput:
    citation_ids = _citation_ids(raw)
    top_risks: list[RiskItem] = []
    for item in _list_of_dicts(raw.get("top_3_risks") or raw.get("top_risks")):
        desc = _str(item.get("description") or item.get("risk"))
        item_citations = _dedupe(_extract_citations_from_text(desc) + citation_ids[:1])
        top_risks.append(
            RiskItem(
                risk=desc,
                category=_risk_category(_str(item.get("source_agent"))),
                severity=_severity(_str(item.get("severity"))),
                rationale=desc,
                citation_ids=item_citations,
            )
        )
    payload = {
        **_base_payload("risk", raw, bundle_dict),
        "top_risks": top_risks,
        "total_risks_identified": int(raw.get("total_risks_identified") or len(top_risks)),
    }
    return _safe_model(RiskAgentOutput, payload)


def to_balanced_thesis_output(raw: dict[str, Any], bundle_dict: dict[str, Any]) -> BalancedThesisAgentOutput:
    citation_ids = _citation_ids(raw)
    bull_view = raw.get("bull_view") or {}
    bear_view = raw.get("bear_view") or {}
    framework = raw.get("scenario_framework") or {}
    payload = {
        **_base_payload("balanced_thesis", raw, bundle_dict),
        "bull_case": _to_thesis_scenario(bull_view, "bullish", citation_ids),
        "base_case": ThesisScenario(
            thesis_summary=_str(framework.get("base_case")),
            supporting_claims=[],
            key_assumptions=[],
            risks_or_breakpoints=[],
            citation_ids=citation_ids[:1],
        ),
        "bear_case": _to_thesis_scenario(bear_view, "bearish", citation_ids),
        "balanced_takeaway": _str(raw.get("balanced_takeaway") or raw.get("summary")),
    }
    return _safe_model(BalancedThesisAgentOutput, payload)


def to_research_synthesizer_output(raw: dict[str, Any], bundle_dict: dict[str, Any]) -> ResearchSynthesizerAgentOutput:
    payload = {
        **_base_payload("research_synthesizer", raw, bundle_dict),
        "executive_summary": _str(raw.get("executive_summary") or raw.get("summary")),
        "what_happened": _str(raw.get("what_happened")),
        "why_it_matters": _str(raw.get("why_it_matters")),
        "bull_case": _str((raw.get("bull_view") or {}).get("thesis_summary") or raw.get("balanced_thesis")),
        "base_case": _str(raw.get("balanced_thesis")),
        "bear_case": _str((raw.get("bear_view") or {}).get("thesis_summary")),
        "final_research_summary": _str(raw.get("final_research_summary") or raw.get("summary")),
        "citations_used": _citation_ids(raw),
        "key_drivers": _str_list(raw.get("key_findings")),
        "risks": _str_list(raw.get("key_risks")),
        "follow_up_questions": _str_list(raw.get("factors_to_research")),
    }
    return _safe_model(ResearchSynthesizerAgentOutput, payload)


def to_evidence_auditor_output(raw: dict[str, Any], bundle_dict: dict[str, Any]) -> EvidenceAuditorAgentOutput:
    payload = {
        **_base_payload("evidence_auditor", raw, bundle_dict),
        "fabricated_citation_ids": _str_list(raw.get("fabricated_citation_ids")),
        "advice_language_violations": _str_list(raw.get("advice_language_violations")),
        "final_answer_safe": bool(raw.get("final_answer_safe")),
        "recommended_action": raw.get("recommended_action") or "reject_and_regenerate",
        "data_quality": _auditor_quality(raw.get("data_quality")),
        "citation_coverage": _bounded_float(raw.get("citation_coverage"), 0, 1) or 0.0,
        "failed_providers": _str_list(raw.get("failed_providers")),
    }
    return _safe_model(EvidenceAuditorAgentOutput, payload)


def _base_payload(agent_id: str, raw: dict[str, Any], bundle_dict: dict[str, Any]) -> dict[str, Any]:
    spec = AGENT_SPECS[agent_id]
    citation_ids = _citation_ids(raw)
    confidence_score = _confidence(raw.get("confidence_score"))
    return {
        "agent_id": agent_id,
        "agent_name": _str(raw.get("agent_name") or spec.agent_name),
        "task": _str(raw.get("task") or spec.task),
        "status": "failed" if _is_failed(raw) else "completed",
        "summary": _str(raw.get("summary")),
        "key_findings": _claims(raw.get("key_findings"), agent_id, citation_ids, confidence_score),
        "positive_signals": _claims(raw.get("positive_signals") or raw.get("positive"), agent_id, citation_ids, confidence_score),
        "negative_signals": _claims(raw.get("negative_signals") or raw.get("negative"), agent_id, citation_ids, confidence_score),
        "uncertainties": _str_list(raw.get("uncertainties")),
        "confidence_score": confidence_score,
        "citation_ids": citation_ids,
        "warnings": _str_list(raw.get("warnings")),
        "reasoning_mode": "deterministic",
        "not_investment_advice": True,
    }


def _safe_model(schema: type[BaseSpecialistAgentOutput], payload: dict[str, Any]) -> BaseSpecialistAgentOutput:
    try:
        return schema.model_validate(payload)
    except ValidationError as exc:
        warnings = _str_list(payload.get("warnings"))
        warnings.append(f"adapter_validation_recovered:{exc.errors()[0].get('type', 'validation_error')}")
        minimal = {
            "agent_id": _str(payload.get("agent_id")),
            "agent_name": _str(payload.get("agent_name") or payload.get("agent_id")),
            "task": _str(payload.get("task") or payload.get("agent_id")),
            "status": "failed" if payload.get("status") == "failed" else "completed",
            "summary": _str(payload.get("summary")) or "Deterministic output was normalized with limited fields.",
            "key_findings": [],
            "positive_signals": [],
            "negative_signals": [],
            "uncertainties": _str_list(payload.get("uncertainties")),
            "confidence_score": _confidence(payload.get("confidence_score")),
            "citation_ids": _str_list(payload.get("citation_ids")),
            "warnings": warnings,
            "reasoning_mode": "deterministic",
            "not_investment_advice": True,
        }
        if schema is ResearchSynthesizerAgentOutput:
            minimal.update(
                {
                    "executive_summary": minimal["summary"],
                    "what_happened": "",
                    "why_it_matters": "",
                    "bull_case": "",
                    "base_case": "",
                    "bear_case": "",
                    "final_research_summary": minimal["summary"],
                }
            )
        return schema.model_validate(minimal)


def _claims(value: Any, claim_type: str, default_citations: list[str], confidence_score: int) -> list[EvidenceClaim]:
    claims: list[EvidenceClaim] = []
    for item in _as_list(value):
        if isinstance(item, EvidenceClaim):
            claims.append(item)
            continue
        if isinstance(item, dict):
            claim_text = _str(item.get("claim") or item.get("description") or item.get("summary") or item.get("title"))
            item_citations = _dedupe(_str_list(item.get("citation_ids") or item.get("citations")) + _extract_citations_from_text(claim_text))
            materiality = item.get("materiality") if item.get("materiality") in {"high", "medium", "low", "unknown"} else "unknown"
            confidence = _claim_confidence(item.get("confidence"), confidence_score)
        else:
            claim_text = _str(item)
            item_citations = _extract_citations_from_text(claim_text)
            materiality = "unknown"
            confidence = _claim_confidence(None, confidence_score)
        if claim_text:
            claims.append(
                EvidenceClaim(
                    claim=claim_text,
                    claim_type=claim_type,
                    citation_ids=_dedupe(item_citations or default_citations[:1]),
                    confidence=confidence,
                    reasoning="Deterministic evidence extraction.",
                    materiality=materiality,
                )
            )
    return claims


def _to_thesis_scenario(view: dict[str, Any], claim_type: str, citation_ids: list[str]) -> ThesisScenario:
    return ThesisScenario(
        thesis_summary=_str(view.get("thesis_summary")),
        supporting_claims=_claims(view.get("supporting_evidence"), claim_type, citation_ids, 60),
        key_assumptions=_str_list(view.get("key_assumptions")),
        risks_or_breakpoints=_str_list(view.get("what_could_break_thesis") or view.get("what_could_disprove_bear_case")),
        citation_ids=citation_ids[:3],
    )


def _citation_ids(raw: dict[str, Any]) -> list[str]:
    return _dedupe(_str_list(raw.get("citation_ids") or raw.get("citations") or raw.get("citations_used")))


def _extract_citations_from_text(text: str) -> list[str]:
    return [m.strip() for m in _CIT_RE.findall(text or "") if m.strip()]


def _dedupe(values: list[str]) -> list[str]:
    return list(dict.fromkeys(v for v in values if v))


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _list_of_dicts(value: Any) -> list[dict[str, Any]]:
    return [item for item in _as_list(value) if isinstance(item, dict)]


def _str_list(value: Any) -> list[str]:
    result: list[str] = []
    for item in _as_list(value):
        if isinstance(item, str):
            result.append(item)
        elif item is not None:
            result.append(str(item))
    return result


def _str(value: Any) -> str:
    return value if isinstance(value, str) else "" if value is None else str(value)


def _float_or_none(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _bounded_float(value: Any, low: float, high: float) -> float | None:
    number = _float_or_none(value)
    if number is None:
        return None
    return max(low, min(high, number))


def _confidence(value: Any) -> int:
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return 0


def _claim_confidence(value: Any, fallback_score: int) -> float:
    if isinstance(value, (int, float)):
        if 0 <= float(value) <= 1:
            return float(value)
        return max(0.0, min(1.0, float(value) / 100.0))
    return max(0.0, min(1.0, fallback_score / 100.0))


def _is_failed(raw: dict[str, Any]) -> bool:
    return any(str(w).startswith("agent_failed") for w in _str_list(raw.get("warnings")))


def _catalyst_type(title: str) -> str:
    lower = title.lower()
    if any(word in lower for word in ("earnings", "eps", "revenue", "quarter")):
        return "earnings"
    if "guidance" in lower or "outlook" in lower:
        return "guidance"
    if any(word in lower for word in ("upgrade", "downgrade", "analyst")):
        return "analyst_action"
    if any(word in lower for word in ("lawsuit", "regulatory", "sec", "fda", "investigation")):
        return "legal_regulatory"
    if any(word in lower for word in ("product", "launch")):
        return "product"
    if any(word in lower for word in ("ceo", "cfo", "management")):
        return "management"
    if any(word in lower for word in ("dividend", "buyback", "repurchase")):
        return "capital_return"
    if any(word in lower for word in ("fed", "cpi", "rates", "macro")):
        return "macro"
    return "other"


def _news_direction(title: str) -> str:
    lower = title.lower()
    if any(word in lower for word in ("beat", "upgrade", "approval", "growth", "record")):
        return "positive"
    if any(word in lower for word in ("miss", "downgrade", "lawsuit", "fraud", "layoff", "loss")):
        return "negative"
    return "unknown"


def _risk_category(source_agent: str) -> str:
    lower = source_agent.lower()
    if "valuation" in lower:
        return "valuation"
    if "market" in lower:
        return "market"
    if "macro" in lower:
        return "macro"
    if "filing" in lower or "sec" in lower:
        return "regulatory"
    if "sentiment" in lower:
        return "sentiment"
    if "earnings" in lower or "fundamental" in lower:
        return "financial"
    return "other"


def _severity(value: str) -> str:
    value = value.lower()
    return value if value in {"high", "medium", "low", "unknown"} else "unknown"


def _auditor_quality(value: Any) -> str:
    raw = _str(value).lower()
    if raw in {"excellent", "good", "high"}:
        return "high"
    if raw in {"poor", "insufficient", "low"}:
        return "low"
    if raw == "partial":
        return "partial"
    return "unknown"


_ADAPTERS = {
    "price_action": to_price_action_output,
    "news_event": to_news_output,
    "market_context": to_market_context_output,
    "sentiment": to_sentiment_output,
    "fundamentals": to_fundamentals_output,
    "earnings": to_earnings_output,
    "sec_filings": to_filings_output,
    "valuation": to_valuation_output,
    "insider_institutional": to_insider_institutional_output,
    "research_factors": to_research_factors_output,
    "risk": to_risk_output,
    "balanced_thesis": to_balanced_thesis_output,
    "research_synthesizer": to_research_synthesizer_output,
    "evidence_auditor": to_evidence_auditor_output,
}


__all__ = [
    "adapt_agent_output",
    "to_balanced_thesis_output",
    "to_earnings_output",
    "to_evidence_auditor_output",
    "to_filings_output",
    "to_fundamentals_output",
    "to_insider_institutional_output",
    "to_market_context_output",
    "to_news_output",
    "to_price_action_output",
    "to_research_factors_output",
    "to_research_synthesizer_output",
    "to_risk_output",
    "to_sentiment_output",
    "to_valuation_output",
]
