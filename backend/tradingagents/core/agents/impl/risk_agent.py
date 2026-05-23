"""Risk Agent.

Reads all upstream agent outputs and the evidence bundle to identify
and rank the top material research risks. Always deterministic.
"""

from __future__ import annotations

from typing import Any

from tradingagents.utils.formatting import fmt_large_value, fmt_ratio
from ..shared import citation_ids, output


def run(bundle: dict[str, Any], upstream: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    upstream = upstream or {}
    all_cit_ids = citation_ids(bundle)
    risks: list[dict[str, Any]] = []
    warnings_seen: set[str] = set()

    # Aggregate negative signals from all upstream agents into risk candidates
    for agent_id, result in upstream.items():
        for neg in result.get("negative_signals", []):
            if neg and neg not in warnings_seen:
                warnings_seen.add(neg)
                risks.append({"source_agent": result.get("agent_name", agent_id), "description": neg, "severity": "medium"})

    # Evaluate balance sheet leverage, liquidity, cash flow health, and data quality from fundamentals snapshot
    metrics = bundle.get("metrics") or {}
    fund = metrics.get("fundamentals") or metrics or {}
    
    debt_to_equity = fund.get("debt_to_equity") or fund.get("debtToEquity")
    current_ratio = fund.get("current_ratio") or fund.get("currentRatio")
    statements = fund.get("statements") or {}
    data_quality = fund.get("data_quality") or {}

    # 1. Leverage Risk
    if debt_to_equity is not None:
        val = debt_to_equity / 100.0 if debt_to_equity > 10.0 else debt_to_equity
        if val > 2.0:
            severity = "high" if val > 4.0 else "medium"
            desc = f"High leverage: Debt-to-Equity ratio is {fmt_ratio(debt_to_equity)}."
            if desc not in warnings_seen:
                warnings_seen.add(desc)
                risks.append({"source_agent": "fundamentals_analysis", "description": desc, "severity": severity})

    # 2. Liquidity Risk
    if current_ratio is not None:
        if current_ratio < 1.0:
            severity = "high" if current_ratio < 0.7 else "medium"
            desc = f"Low liquidity: Current ratio is {fmt_ratio(current_ratio)}, indicating short-term obligations exceed current assets."
            if desc not in warnings_seen:
                warnings_seen.add(desc)
                risks.append({"source_agent": "fundamentals_analysis", "description": desc, "severity": severity})
        elif current_ratio < 1.5:
            desc = f"Moderate liquidity: Current ratio is {fmt_ratio(current_ratio)}, which is below the preferred benchmark of 1.5."
            if desc not in warnings_seen:
                warnings_seen.add(desc)
                risks.append({"source_agent": "fundamentals_analysis", "description": desc, "severity": "low"})

    # 3. Cash Flow Risk
    cf_annual = statements.get("cash_flow", {}).get("annual", [])
    if cf_annual:
        sorted_cf = sorted(
            [r for r in cf_annual if r.get("fiscal_year") is not None],
            key=lambda x: x["fiscal_year"]
        )
        if sorted_cf:
            latest_cf = sorted_cf[-1]
            latest_fcf = latest_cf.get("free_cash_flow")
            fy = latest_cf.get("fiscal_year")
            if latest_fcf is not None and latest_fcf < 0:
                desc = f"Negative Free Cash Flow: FCF in FY{fy} was {fmt_large_value(latest_fcf)}."
                if desc not in warnings_seen:
                    warnings_seen.add(desc)
                    risks.append({"source_agent": "fundamentals_analysis", "description": desc, "severity": "high"})
            
            # Trend
            fcf_vals = [r.get("free_cash_flow") for r in sorted_cf if r.get("free_cash_flow") is not None]
            if len(fcf_vals) >= 3 and fcf_vals[-1] < fcf_vals[-2] < fcf_vals[-3]:
                desc = f"Declining Free Cash Flow trend: Annual FCF has decreased consecutively for 2 years."
                if desc not in warnings_seen:
                    warnings_seen.add(desc)
                    risks.append({"source_agent": "fundamentals_analysis", "description": desc, "severity": "medium"})

    # 4. Data Quality Gaps
    overall_quality = data_quality.get("overall", "insufficient")
    missing_fields = data_quality.get("missing_fields") or []
    if overall_quality in ["poor", "insufficient"]:
        desc = f"Financial statement data gaps: overall data quality is {overall_quality}."
        if missing_fields:
            desc += f" Missing metrics: {', '.join(missing_fields)}."
        if desc not in warnings_seen:
            warnings_seen.add(desc)
            risks.append({"source_agent": "evidence_layer", "description": desc, "severity": "high" if overall_quality == "insufficient" else "medium"})

    # Add general data quality warnings
    bundle_warnings = bundle.get("warnings", [])
    for w in bundle_warnings[:3]:
        desc = f"Data gap warning: {w}"
        if desc not in warnings_seen:
            warnings_seen.add(desc)
            risks.append({"source_agent": "evidence_layer", "description": desc, "severity": "low"})

    # Macro risk from market_context upstream
    macro_result = upstream.get("market_context", {})
    macro_negatives = macro_result.get("negative_signals", [])
    for neg in macro_negatives[:2]:
        if neg not in warnings_seen:
            warnings_seen.add(neg)
            risks.append({"source_agent": "market_context", "description": neg, "severity": "high"})

    # Promote to high severity if valuation or earnings warnings present
    for r in risks:
        desc_lower = r["description"].lower()
        if "p/e" in desc_lower or "valuation" in desc_lower or "earnings" in desc_lower:
            r["severity"] = "high"

    # Sort: high > medium > low
    severity_order = {"high": 0, "medium": 1, "low": 2}
    risks_sorted = sorted(risks, key=lambda r: severity_order.get(r.get("severity", "low"), 2))
    top_3 = risks_sorted[:3]
    if not top_3:
        top_3 = [
            {"source_agent": "default", "description": "Insufficient evidence to enumerate specific risks.", "severity": "low"},
        ]

    findings = [f"[{r['severity'].upper()}] {r['description']}" for r in top_3]
    negatives = [r["description"] for r in top_3]
    summary = f"Top {len(top_3)} risk factor(s) identified from evidence. Highest: {top_3[0]['description'][:80]}."

    return output(
        agent_name="Risk Analyst",
        bundle=bundle,
        task="risk_analysis",
        summary=summary,
        key_findings=findings,
        positive=[],
        negative=negatives,
        uncertainties=["Risk rankings are based on available evidence only; undisclosed risks may exist."],
        citations=all_cit_ids[:3],
        warnings=[],
        confidence=60 if risks else 20,
        top_3_risks=top_3,
        total_risks_identified=len(risks),
    )
