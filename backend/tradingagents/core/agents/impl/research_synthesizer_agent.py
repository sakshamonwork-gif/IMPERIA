"""Research Synthesizer Agent (Final Report Agent).

Aggregates all upstream agent outputs into a final research summary.
This is the primary target for optional LLM refinement (synthesis_only mode).
Always deterministic without LLM.
"""

from __future__ import annotations

from typing import Any

from ..shared import citation_ids, output

_DISCLAIMER = (
    "This is not investment advice. IMPERIA provides research summaries "
    "for informational purposes only. Verify all data against primary sources."
)


def _ensure_disclaimer(text: str) -> str:
    if _DISCLAIMER[:30] not in text:
        return text + f" {_DISCLAIMER}"
    return text


def run(bundle: dict[str, Any], upstream: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    upstream = upstream or {}
    all_cit_ids = citation_ids(bundle)
    findings: list[str] = []
    positives: list[str] = []
    negatives: list[str] = []
    warnings: list[str] = list(bundle.get("warnings", []))
    # Aggregate top outputs from each upstream agent (excluding the auditor)
    for agent_id, result in upstream.items():
        if agent_id == "evidence_auditor":
            continue
        findings.extend(result.get("key_findings", [])[:3])
        positives.extend(result.get("positive_signals", [])[:2])
        negatives.extend(result.get("negative_signals", [])[:2])
        warnings.extend(result.get("warnings", [])[:2])
    ticker = bundle.get("ticker", "")

    # --- Task 6: Anti-hallucination causal discipline ---
    news_result = upstream.get("news_event", {})
    material_news = news_result.get("material_news") or news_result.get("material_events") or []
    has_verified_catalysts = any(
        isinstance(item, dict) and item.get("title")
        for item in material_news
    )

    _NO_CATALYST_STATEMENT = (
        "This run did not establish a specific company news catalyst; "
        "asset variance cannot be definitively tied to isolated tracking events."
    )

    executive = _ensure_disclaimer(
        f"{ticker} research summary: IMPERIA gathered market data, news, filings, fundamentals, "
        f"earnings, sentiment, and context. "
        f"Strongest available findings: {'; '.join(findings[:3]) or 'data coverage is limited'}."
    )
    final = _ensure_disclaimer(
        f"Based on the provided evidence, {ticker} has been analyzed across price action, "
        "recent news, fundamentals, filings, earnings, market context, and risk factors. "
        "This output is source-cited where citations are available and intentionally avoids "
        "action-oriented recommendations."
    )
    balanced = upstream.get("balanced_thesis", {})
    factors = upstream.get("research_factors", {})
    risk_result = upstream.get("risk", {})
    price_result = upstream.get("price_action", {})
    fundamentals_result = upstream.get("fundamentals", {})
    macro_result = upstream.get("market_context", {})
    earnings_result = upstream.get("earnings", {})
    filings_result = upstream.get("sec_filings", {})

    # --- Direct answer: guard against unsupported causal claims ---
    if has_verified_catalysts:
        direct_answer = _ensure_disclaimer(
            f"{ticker} research answer: the available evidence suggests "
            f"{'; '.join(findings[:2]) if findings else 'specific drivers are not clear from the available sources'}."
        )
    else:
        direct_answer = _ensure_disclaimer(
            f"{ticker} research answer: the available evidence does not identify a clear "
            "company-specific news driver. "
            f"{_NO_CATALYST_STATEMENT} "
            f"Context findings: {'; '.join(findings[:2]) if findings else 'data coverage is limited'}."
        )

    # --- What happened: guard against unsupported causal claims ---
    if has_verified_catalysts:
        what_happened = "; ".join(findings[:5]) or "Available data was too sparse to isolate a driver."
    else:
        what_happened = (
            f"{_NO_CATALYST_STATEMENT} "
            f"Context: {'; '.join(findings[:3]) or 'Available data was too sparse to isolate a driver.'}."
        )

    # --- News catalysts: suppress if no verified catalysts ---
    if has_verified_catalysts:
        news_catalysts = [
            {
                "label": item.get("title", "News catalyst"),
                "summary": item.get("snippet") or item.get("rationale") or item.get("title", ""),
                "evidence": [item.get("snippet") or item.get("rationale") or ""],
                "citations": item.get("citation_ids", []),
            }
            for item in material_news[:5]
            if isinstance(item, dict)
        ]
    else:
        news_catalysts = []

    return output(
        agent_name="Research Synthesizer Agent",
        bundle=bundle,
        task="research_synthesis",
        summary=direct_answer,
        key_findings=findings[:7],
        positive=positives[:7],
        negative=negatives[:7],
        uncertainties=list({w for w in warnings if w})[:5],
        citations=all_cit_ids,
        warnings=sorted({w for w in warnings if w}),
        confidence=68 if all_cit_ids else 25,
        executive_summary=direct_answer,
        direct_answer=direct_answer,
        what_happened=what_happened,
        price_action=price_result.get("summary", ""),
        why_it_matters="These signals help frame what changed, why it may matter, and which sources should be verified.",
        news_catalysts=news_catalysts,
        fundamentals_context=fundamentals_result.get("summary", ""),
        macro_context=macro_result.get("summary", ""),
        earnings_context=earnings_result.get("summary", ""),
        filings_context=filings_result.get("summary", ""),
        bullish_factors=positives[:7],
        bearish_factors=negatives[:7],
        balanced_thesis=balanced.get("balanced_takeaway") or "Balanced thesis unavailable or not selected for this intent.",
        bull_view=balanced.get("bull_view"),
        bear_view=balanced.get("bear_view"),
        key_risks=[
            item.get("description")
            for item in risk_result.get("top_3_risks", [])
            if isinstance(item, dict)
        ],
        risks=[
            item.get("description")
            for item in risk_result.get("top_3_risks", [])
            if isinstance(item, dict)
        ],
        what_to_watch_next=[
            "Next earnings",
            "Recent SEC filings",
            "News catalysts",
            "Market/sector context",
            "Data-quality warnings",
        ],
        factors_to_research=factors.get(
            "what_to_verify_next",
            ["Verify the cited sources and missing-data warnings."],
        ),
        final_research_summary=final,
        contributing_agents=[a for a in upstream if a != "evidence_auditor"],
        disclaimer=_DISCLAIMER,
    )

