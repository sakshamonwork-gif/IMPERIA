"""Fundamentals Agent.

Reads financial metrics from the evidence bundle and produces a
fundamentals summary covering profitability, growth, and balance sheet.
Always deterministic.
"""

from __future__ import annotations

from typing import Any

from ..shared import citation_ids, output


def run(bundle: dict[str, Any], upstream: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    # Fundamentals may be nested under metrics.fundamentals or directly in metrics
    metrics: dict[str, Any] = bundle.get("metrics") or {}
    fund: dict[str, Any] = metrics.get("fundamentals") or metrics or {}
    fund_cit_ids = citation_ids(bundle, "fundamentals")
    pe = fund.get("pe_ratio") or fund.get("trailingPE") or fund.get("pe")
    forward_pe = fund.get("forward_pe") or fund.get("forwardPE")
    market_cap = fund.get("market_cap") or fund.get("marketCap")
    revenue = fund.get("revenue") or fund.get("totalRevenue")
    profit_margin = fund.get("profit_margin") or fund.get("profitMargins")
    revenue_growth = fund.get("revenue_growth") or fund.get("revenueGrowth")
    eps = fund.get("eps") or fund.get("trailingEps")
    debt_to_equity = fund.get("debt_to_equity") or fund.get("debtToEquity")
    has_data = any(v is not None for v in [pe, market_cap, revenue, profit_margin])
    findings: list[str] = []
    positives: list[str] = []
    negatives: list[str] = []
    warnings: list[str] = list(fund.get("warnings", []))
    if pe is not None:
        findings.append(f"Trailing P/E: {pe}")
        if isinstance(pe, (int, float)):
            if pe > 50:
                negatives.append(f"High trailing P/E ({pe}x) implies elevated growth expectations.")
            elif pe < 15:
                positives.append(f"Low trailing P/E ({pe}x) may indicate value relative to peers.")
    if forward_pe is not None:
        findings.append(f"Forward P/E: {forward_pe}")
    if market_cap is not None:
        findings.append(f"Market cap: {market_cap}")
    if profit_margin is not None:
        findings.append(f"Profit margin: {profit_margin}")
        if isinstance(profit_margin, (int, float)):
            if profit_margin > 0.2:
                positives.append(f"Strong profit margin ({profit_margin:.0%}) indicates pricing power.")
            elif profit_margin < 0:
                negatives.append(f"Negative profit margin ({profit_margin:.0%}) indicates unprofitability.")
    if revenue_growth is not None:
        findings.append(f"Revenue growth: {revenue_growth}")
        if isinstance(revenue_growth, (int, float)) and revenue_growth > 0.1:
            positives.append(f"Revenue growing at {revenue_growth:.0%} annually.")
    if eps is not None:
        findings.append(f"EPS: {eps}")
    if debt_to_equity is not None:
        findings.append(f"Debt/Equity: {debt_to_equity}")
        if isinstance(debt_to_equity, (int, float)) and debt_to_equity > 2:
            negatives.append(f"Debt/Equity ratio ({debt_to_equity:.2f}) is elevated.")
    if not has_data:
        warnings.append("fundamentals_data_unavailable")
    summary = (
        f"P/E={pe}, Market Cap={market_cap}, Revenue={revenue}, Margin={profit_margin}."
        if has_data
        else "Fundamental financial metrics were not available in the evidence bundle."
    )
    return output(
        agent_name="Fundamentals Analyst",
        bundle=bundle,
        task="fundamentals_analysis",
        summary=summary,
        key_findings=findings[:6],
        positive=positives[:3],
        negative=negatives[:3],
        uncertainties=["Financial metrics may differ by data source; verify against official filings."] if has_data else ["No fundamentals data available."],
        citations=fund_cit_ids,
        warnings=warnings,
        confidence=70 if has_data else 10,
        pe_ratio=pe,
        forward_pe=forward_pe,
        market_cap=market_cap,
        revenue=revenue,
        profit_margin=profit_margin,
        revenue_growth=revenue_growth,
        eps=eps,
        debt_to_equity=debt_to_equity,
    )
