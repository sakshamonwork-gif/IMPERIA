"""Fundamentals Agent.

Reads financial metrics from the evidence bundle and produces a
fundamentals summary covering profitability, growth, and balance sheet.
Always deterministic.
"""

from __future__ import annotations

from typing import Any

from tradingagents.utils.formatting import fmt_large_value, fmt_pct, fmt_price, fmt_margin, fmt_ratio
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

    statements: dict[str, Any] = fund.get("statements") or {}
    data_quality: dict[str, Any] = fund.get("data_quality") or {}

    findings: list[str] = []
    positives: list[str] = []
    negatives: list[str] = []
    warnings: list[str] = list(fund.get("warnings", []))

    # Parse and analyze statements
    income_annual = statements.get("income_statement", {}).get("annual", [])
    income_quarterly = statements.get("income_statement", {}).get("quarterly", [])

    annual_trends: list[str] = []
    if income_annual:
        sorted_annual = sorted(
            [r for r in income_annual if r.get("fiscal_year") is not None],
            key=lambda x: x["fiscal_year"]
        )
        for r in sorted_annual:
            fy = r["fiscal_year"]
            rev_val = r.get("revenue")
            ni_val = r.get("net_income")
            gp_val = r.get("gross_profit")
            eps_val = r.get("eps")
            
            # Margins
            gm_str = "--"
            if rev_val and gp_val is not None:
                gm_str = fmt_margin(gp_val / rev_val)
            
            trend_line = f"FY{fy}: Rev={fmt_large_value(rev_val)}, Net={fmt_large_value(ni_val)}, Gross Margin={gm_str}, EPS={fmt_price(eps_val)}"
            annual_trends.append(trend_line)

        # YoY Growth
        if len(sorted_annual) >= 2:
            latest = sorted_annual[-1]
            prev = sorted_annual[-2]
            l_rev = latest.get("revenue")
            p_rev = prev.get("revenue")
            if l_rev is not None and p_rev:
                yoy_rev_pct = (l_rev - p_rev) / p_rev
                findings.append(f"YoY Revenue Growth (FY{latest['fiscal_year']}): {fmt_pct(yoy_rev_pct * 100, signed=True)}")
                if yoy_rev_pct > 0.1:
                    positives.append(f"Strong YoY revenue growth of {fmt_pct(yoy_rev_pct * 100, signed=True)}.")
                elif yoy_rev_pct < 0:
                    negatives.append(f"Revenue declined by {fmt_pct(yoy_rev_pct * 100, signed=True)} YoY.")

    quarterly_trends: list[str] = []
    if income_quarterly:
        sorted_quarterly = sorted(
            [r for r in income_quarterly if r.get("fiscal_year") is not None and r.get("fiscal_quarter") is not None],
            key=lambda x: (x["fiscal_year"], x["fiscal_quarter"])
        )
        for r in sorted_quarterly[-4:]:
            fy = r["fiscal_year"]
            fq = r["fiscal_quarter"]
            rev_val = r.get("revenue")
            ni_val = r.get("net_income")
            quarterly_trends.append(f"{fq} {fy}: Rev={fmt_large_value(rev_val)}, Net={fmt_large_value(ni_val)}")

    # Add data quality details
    overall_quality = data_quality.get("overall", "insufficient")
    missing_fields = data_quality.get("missing_fields") or []
    if overall_quality in ["poor", "insufficient"]:
        warnings.append(f"data_quality_{overall_quality}")
        if missing_fields:
            negatives.append(f"Missing core financial metrics: {', '.join(missing_fields)}")

    # Traditional metrics
    if pe is not None:
        findings.append(f"Trailing P/E: {fmt_ratio(pe)}")
        if isinstance(pe, (int, float)):
            if pe > 50:
                negatives.append(f"High trailing P/E ({fmt_ratio(pe)}) implies elevated growth expectations.")
            elif pe < 15:
                positives.append(f"Low trailing P/E ({fmt_ratio(pe)}) may indicate value relative to peers.")
    if forward_pe is not None:
        findings.append(f"Forward P/E: {fmt_ratio(forward_pe)}")
    if market_cap is not None:
        findings.append(f"Market cap: {fmt_large_value(market_cap)}")
    if profit_margin is not None:
        findings.append(f"Profit margin: {fmt_margin(profit_margin)}")
        if isinstance(profit_margin, (int, float)):
            if profit_margin > 0.2:
                positives.append(f"Strong profit margin ({fmt_margin(profit_margin)}) indicates pricing power.")
            elif profit_margin < 0:
                negatives.append(f"Negative profit margin ({fmt_margin(profit_margin)}) indicates unprofitability.")
    if revenue_growth is not None:
        findings.append(f"Revenue growth: {fmt_pct(revenue_growth * 100 if abs(revenue_growth) <= 1.0 else revenue_growth, signed=True)}")
        if isinstance(revenue_growth, (int, float)):
            actual_growth = revenue_growth * 100 if abs(revenue_growth) <= 1.0 else revenue_growth
            if actual_growth > 10:
                positives.append(f"Revenue growing at {fmt_pct(actual_growth, signed=False)} annually.")
    if eps is not None:
        findings.append(f"EPS: {fmt_price(eps)}")
    if debt_to_equity is not None:
        findings.append(f"Debt/Equity: {fmt_ratio(debt_to_equity)}")
        if isinstance(debt_to_equity, (int, float)) and debt_to_equity > 2:
            negatives.append(f"Debt/Equity ratio ({fmt_ratio(debt_to_equity)}) is elevated.")

    has_data = any(v is not None for v in [pe, market_cap, revenue, profit_margin])
    if not has_data:
        warnings.append("fundamentals_data_unavailable")

    # Add historical trends to findings
    if annual_trends:
        findings.append("Historical Annual Trends:")
        findings.extend(annual_trends[-3:])  # last 3 years
    if quarterly_trends:
        findings.append("Historical Quarterly Trends:")
        findings.extend(quarterly_trends)

    summary = (
        f"P/E={fmt_ratio(pe)}, Market Cap={fmt_large_value(market_cap)}, Revenue={fmt_large_value(revenue)}, Margin={fmt_margin(profit_margin)}."
        if has_data
        else "Fundamental financial metrics were not available in the evidence bundle."
    )

    return output(
        agent_name="Fundamentals Analyst",
        bundle=bundle,
        task="fundamentals_analysis",
        summary=summary,
        key_findings=findings[:12],  # expanded a bit to allow trends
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
        annual_trends=annual_trends,
        quarterly_trends=quarterly_trends,
    )
