"""Insider & Institutional Activity Agent.

Reads Form 4 and institutional holder data from the evidence bundle
to surface insider transaction patterns. Always deterministic.
"""

from __future__ import annotations

from typing import Any

from ..shared import citation_ids, output


def run(bundle: dict[str, Any], upstream: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    insider_data: dict[str, Any] = bundle.get("form4") or bundle.get("insider") or {}
    insider_cit_ids = citation_ids(bundle, "insider")
    transactions: list[dict[str, Any]] = insider_data.get("transactions") or []
    buys = 0
    sells = 0
    findings: list[str] = []
    positives: list[str] = []
    negatives: list[str] = []
    warnings: list[str] = list(insider_data.get("warnings", []))
    for txn in transactions[:6]:
        txn_type = (txn.get("transaction_type") or txn.get("type") or "").upper()
        person = txn.get("person") or txn.get("insider_name") or "Insider"
        shares = txn.get("shares") or txn.get("quantity")
        date = txn.get("date") or txn.get("transaction_date") or ""
        if "BUY" in txn_type or "P" == txn_type:
            buys += 1
            note = f"Purchase: {person} bought {shares} shares on {date}"
            findings.append(note)
            positives.append(note)
        elif "SELL" in txn_type or "S" == txn_type:
            sells += 1
            note = f"Sale: {person} sold {shares} shares on {date}"
            findings.append(note)
            negatives.append(note)
        else:
            findings.append(f"{txn_type or 'Transaction'}: {person} -- {shares} shares on {date}")
    has_data = bool(transactions)
    if not has_data:
        warnings.append("insider_data_unavailable")
    total = len(transactions)
    summary = (
        f"{total} insider transactions found ({buys} buys, {sells} sells)."
        if has_data
        else "Insider transaction data was not available in the evidence bundle."
    )
    return output(
        agent_name="Insider & Institutional Activity Analyst",
        bundle=bundle,
        task="insider_institutional_analysis",
        summary=summary,
        key_findings=findings[:5],
        positive=positives[:3],
        negative=negatives[:3],
        uncertainties=["Form 4 filings may be delayed by up to 2 business days."] if has_data else ["No insider data available."],
        citations=insider_cit_ids,
        warnings=warnings,
        confidence=60 if has_data else 10,
        transaction_count=total,
        buy_count=buys,
        sell_count=sells,
    )
