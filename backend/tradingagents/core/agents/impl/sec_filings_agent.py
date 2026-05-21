"""SEC Filings Agent (Filings Agent).

Reads SEC filing data from the evidence bundle and surfaces
material regulatory disclosures. Always deterministic.
"""

from __future__ import annotations

from typing import Any

from ..shared import citation_ids, output

# Filing form types that typically carry material information
_MATERIAL_FORMS = {"8-K", "10-K", "10-Q", "S-1", "S-3", "DEF 14A", "SC 13D", "SC 13G", "4"}


def run(bundle: dict[str, Any], upstream: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    filings: list[dict[str, Any]] = bundle.get("filings") or []
    filing_cit_ids = citation_ids(bundle, "filings")
    if isinstance(filings, dict):
        # Handle case where filings is a dict with a list inside
        filings = filings.get("filings") or filings.get("items") or []
    has_data = bool(filings)
    findings: list[str] = []
    positives: list[str] = []
    negatives: list[str] = []
    material_filings: list[dict[str, Any]] = []
    warnings: list[str] = []
    for filing in filings[:5]:
        form_type = filing.get("form_type") or filing.get("type") or ""
        filed_at = filing.get("filed_at") or filing.get("filed_date") or ""
        description = filing.get("description") or filing.get("title") or form_type
        is_material = form_type in _MATERIAL_FORMS
        findings.append(f"{form_type} filed {filed_at}: {description[:80]}")
        if is_material:
            material_filings.append({"form_type": form_type, "filed_at": filed_at, "description": description[:120]})
        if form_type == "8-K":
            positives.append(f"8-K filed {filed_at} -- material event disclosure.")
        if form_type in {"SC 13D", "SC 13G"}:
            positives.append(f"Ownership filing ({form_type}) indicates institutional interest.")
    if not has_data:
        warnings.append("sec_filings_data_unavailable")
    total = len(filings)
    material_count = len(material_filings)
    summary = (
        f"{total} SEC filings found; {material_count} material form types."
        if has_data
        else "SEC filing data was not available in the evidence bundle."
    )
    return output(
        agent_name="SEC Filings Analyst",
        bundle=bundle,
        task="sec_filings_analysis",
        summary=summary,
        key_findings=findings[:5],
        positive=positives[:3],
        negative=negatives[:3],
        uncertainties=["SEC EDGAR filing coverage may be incomplete for recent submissions."] if has_data else ["No SEC filing data available."],
        citations=filing_cit_ids[:5],
        warnings=warnings,
        confidence=60 if has_data else 10,
        filing_count=total,
        material_filing_count=material_count,
        material_filings=material_filings[:3],
    )
