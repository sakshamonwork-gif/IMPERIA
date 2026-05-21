"""Valuation Agent.

Reads fundamental metrics and market quote to assess relative valuation.
Always deterministic -- no LLM calls.
"""

from __future__ import annotations

from typing import Any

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
    price = quote.get("price")
    has_data = any(v is not None for v in [pe, forward_pe, price_to_sales, price_to_book])
    findings: list[str] = []
    positives: list[str] = []
    negatives: list[str] = []
    if pe is not None:
        findings.append(f"Trailing P/E: {pe}x")
        if isinstance(pe, (int, float)):
            if pe > 40:
                negatives.append(f"Trailing P/E ({pe}x) is elevated relative to historical market averages (~20x).")
            elif pe < 12:
                positives.append(f"Trailing P/E ({pe}x) appears low relative to market averages.")
    if forward_pe is not None:
        findings.append(f"Forward P/E: {forward_pe}x")
        if isinstance(pe, (int, float)) and isinstance(forward_pe, (int, float)) and forward_pe < pe:
            positives.append(f"Forward P/E ({forward_pe}x) below trailing ({pe}x) implies improving earnings.")
    if price_to_sales is not None:
        findings.append(f"Price/Sales: {price_to_sales}x")
        if isinstance(price_to_sales, (int, float)) and price_to_sales > 10:
            negatives.append(f"Price/Sales ratio ({price_to_sales}x) implies high growth expectations.")
    if price_to_book is not None:
        findings.append(f"Price/Book: {price_to_book}x")
    if ev_ebitda is not None:
        findings.append(f"EV/EBITDA: {ev_ebitda}x")
    if price is not None:
        findings.append(f"Current price: {price}")
    warnings: list[str] = list(fund.get("warnings", []))
    if not has_data:
        warnings.append("valuation_data_unavailable")
    summary = (
        f"P/E={pe}x, Forward P/E={forward_pe}x, P/S={price_to_sales}x, P/B={price_to_book}x."
        if has_data
        else "Valuation metrics were not available in the evidence bundle."
    )
    return output(
        agent_name="Valuation Analyst",
        bundle=bundle,
        task="valuation_analysis",
        summary=summary,
        key_findings=findings[:6],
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
    )
