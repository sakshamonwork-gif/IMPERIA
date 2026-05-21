"""Macro & Market Context Agent.

Reads macro indicators from the evidence bundle and frames the broader
market environment. Always deterministic.
"""

from __future__ import annotations

from typing import Any

from ..shared import citation_ids, output


def run(bundle: dict[str, Any], upstream: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    macro: dict[str, Any] = bundle.get("macro") or {}
    macro_cit_ids = citation_ids(bundle, "macro")
    fed_rate = macro.get("fed_funds_rate")
    cpi = macro.get("cpi_yoy")
    gdp = macro.get("gdp_growth_qoq") or macro.get("gdp_growth")
    unemployment = macro.get("unemployment_rate")
    ten_yr = macro.get("ten_year_yield") or macro.get("treasury_10yr")
    has_data = any(v is not None for v in [fed_rate, cpi, gdp, unemployment])
    findings: list[str] = []
    positives: list[str] = []
    negatives: list[str] = []
    warnings: list[str] = list(macro.get("warnings", []))
    if fed_rate is not None:
        findings.append(f"Fed Funds Rate: {fed_rate}%")
        if fed_rate > 5:
            negatives.append(f"Elevated Fed Funds Rate ({fed_rate}%) increases borrowing costs.")
        elif fed_rate < 2:
            positives.append(f"Low Fed Funds Rate ({fed_rate}%) is supportive of equity valuations.")
    if cpi is not None:
        findings.append(f"CPI YoY: {cpi}%")
        if cpi > 4:
            negatives.append(f"Elevated CPI ({cpi}%) may sustain restrictive monetary policy.")
        elif cpi < 2.5:
            positives.append(f"Low CPI ({cpi}%) may allow for monetary easing.")
    if gdp is not None:
        findings.append(f"GDP Growth: {gdp}%")
        if gdp < 0:
            negatives.append(f"Negative GDP growth ({gdp}%) signals economic contraction risk.")
        elif gdp > 2:
            positives.append(f"GDP growth ({gdp}%) supports corporate earnings backdrop.")
    if ten_yr is not None:
        findings.append(f"10-Year Treasury Yield: {ten_yr}%")
    if unemployment is not None:
        findings.append(f"Unemployment Rate: {unemployment}%")
    if not has_data:
        warnings.append("macro_data_unavailable")
    summary = (
        f"Macro context: Fed={fed_rate}%, CPI={cpi}%, GDP={gdp}%."
        if has_data
        else "Macro indicator data was not available in the evidence bundle."
    )
    return output(
        agent_name="Macro & Market Context Analyst",
        bundle=bundle,
        task="market_context_analysis",
        summary=summary,
        key_findings=findings[:5],
        positive=positives[:3],
        negative=negatives[:3],
        uncertainties=["Macro data may be lagged; check publication dates."] if has_data else ["No macro data available."],
        citations=macro_cit_ids,
        warnings=warnings,
        confidence=65 if has_data else 10,
        macro_indicators={
            "fed_funds_rate": fed_rate,
            "cpi_yoy": cpi,
            "gdp_growth": gdp,
            "unemployment_rate": unemployment,
            "ten_year_yield": ten_yr,
        },
    )
