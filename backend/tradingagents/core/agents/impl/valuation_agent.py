"""Valuation Agent.

Reads fundamental metrics and market quote to assess relative valuation.
Always deterministic -- no LLM calls.
"""

from __future__ import annotations

from typing import Any

from tradingagents.utils.formatting import fmt_pct, fmt_ratio, fmt_margin, fmt_large_value, fmt_price
from ..shared import citation_ids, output


def run(bundle: dict[str, Any], upstream: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    metrics: dict[str, Any] = bundle.get("metrics") or {}
    fund: dict[str, Any] = metrics.get("fundamentals") or metrics or {}
    quote: dict[str, Any] = bundle.get("quote") or {}
    fund_cit_ids = citation_ids(bundle, "fundamentals")
    market_cit_ids = citation_ids(bundle, "market_data")
    all_cit_ids = list(dict.fromkeys(fund_cit_ids + market_cit_ids))

    pe = fund.get("pe_ratio") or fund.get("trailingPE") or fund.get("pe")
    forward_pe = fund.get("forward_pe") or fund.get("forwardPE")
    price_to_sales = fund.get("price_to_sales") or fund.get("priceToSalesTrailing12Months") or fund.get("ps_ratio")
    price_to_book = fund.get("price_to_book") or fund.get("priceToBook") or fund.get("pb_ratio")
    ev_ebitda = fund.get("ev_to_ebitda") or fund.get("enterpriseToEbitda") or fund.get("ev_ebitda")
    enterprise_value = fund.get("enterprise_value") or fund.get("enterpriseValue")
    peg_ratio = fund.get("peg_ratio") or fund.get("pegRatio")
    roe = fund.get("roe")
    roa = fund.get("roa")
    div_yield = fund.get("dividend_yield") or fund.get("dividendYield")
    
    price = quote.get("price")
    has_data = any(v is not None for v in [pe, forward_pe, price_to_sales, price_to_book])

    findings: list[str] = []
    positives: list[str] = []
    negatives: list[str] = []

    if pe is not None:
        findings.append(f"Trailing P/E: {fmt_ratio(pe)}")
        if isinstance(pe, (int, float)):
            if pe > 40:
                negatives.append(f"Trailing P/E ({fmt_ratio(pe)}) is elevated relative to historical market averages (~20x).")
            elif pe < 12:
                positives.append(f"Trailing P/E ({fmt_ratio(pe)}) appears low relative to market averages.")

    if forward_pe is not None:
        findings.append(f"Forward P/E: {fmt_ratio(forward_pe)}")
        if isinstance(pe, (int, float)) and isinstance(forward_pe, (int, float)) and forward_pe < pe:
            positives.append(f"Forward P/E ({fmt_ratio(forward_pe)}) below trailing ({fmt_ratio(pe)}) implies improving earnings.")

    if price_to_sales is not None:
        findings.append(f"Price/Sales: {fmt_ratio(price_to_sales)}")
        if isinstance(price_to_sales, (int, float)) and price_to_sales > 10:
            negatives.append(f"Price/Sales ratio ({fmt_ratio(price_to_sales)}) implies high growth expectations.")

    if price_to_book is not None:
        findings.append(f"Price/Book: {fmt_ratio(price_to_book)}")

    if ev_ebitda is not None:
        findings.append(f"EV/EBITDA: {fmt_ratio(ev_ebitda)}")

    if peg_ratio is not None:
        findings.append(f"PEG Ratio: {fmt_ratio(peg_ratio)}")
        if isinstance(peg_ratio, (int, float)):
            if 0 < peg_ratio < 1.0:
                positives.append(f"PEG ratio ({fmt_ratio(peg_ratio)}) is below 1.0, suggesting the stock may be undervalued relative to growth.")
            elif peg_ratio > 2.0:
                negatives.append(f"PEG ratio ({fmt_ratio(peg_ratio)}) is elevated, suggesting growth is priced at a premium.")

    if roe is not None:
        findings.append(f"ROE: {fmt_margin(roe)}")
        if isinstance(roe, (int, float)) and roe > 0.15:
            positives.append(f"Strong Return on Equity (ROE) of {fmt_margin(roe)} indicates efficient capital allocation.")

    if roa is not None:
        findings.append(f"ROA: {fmt_margin(roa)}")
        if isinstance(roa, (int, float)) and roa > 0.08:
            positives.append(f"Efficient Return on Assets (ROA) of {fmt_margin(roa)}.")

    if div_yield is not None:
        yield_val = div_yield * 100 if abs(div_yield) <= 1.0 else div_yield
        findings.append(f"Dividend Yield: {fmt_pct(yield_val, signed=False)}")

    if price is not None:
        findings.append(f"Current price: {fmt_price(price)}")

    warnings: list[str] = list(fund.get("warnings", []))
    if not has_data:
        warnings.append("valuation_data_unavailable")

    summary = (
        f"P/E={fmt_ratio(pe)}, Forward P/E={fmt_ratio(forward_pe)}, P/S={fmt_ratio(price_to_sales)}, P/B={fmt_ratio(price_to_book)}."
        if has_data
        else "Valuation metrics were not available in the evidence bundle."
    )

    return output(
        agent_name="Valuation Analyst",
        bundle=bundle,
        task="valuation_analysis",
        summary=summary,
        key_findings=findings[:8],
        positive=positives[:3],
        negative=negatives[:3],
        uncertainties=["Valuation multiples are relative; peer comparison data may be unavailable."] if has_data else ["No valuation data available."],
        citations=all_cit_ids[:5],
        warnings=warnings,
        confidence=65 if has_data else 10,
        pe_ratio=pe,
        forward_pe=forward_pe,
        price_to_sales=price_to_sales,
        price_to_book=price_to_book,
        ev_to_ebitda=ev_ebitda,
        peg_ratio=peg_ratio,
        roe=roe,
        roa=roa,
        dividend_yield=div_yield,
    )
