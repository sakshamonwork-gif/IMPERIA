"""Evidence packet builders for specialized agent reasoning.

Packets are deliberately smaller than the full evidence bundle. Each builder
includes only source categories that the corresponding agent is allowed to use.
"""

from __future__ import annotations

from typing import Any


def build_price_action_packet(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    return _packet(
        bundle_dict,
        allowed_source_types=("market", "chart", "quote"),
        evidence_items=[_market_item(bundle_dict)],
        deterministic_candidates=[_candidate("quote", bundle_dict.get("quote") or {})],
    )


def build_news_packet(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    news_items = _news_items(bundle_dict)
    return _packet(
        bundle_dict,
        allowed_source_types=("news", "web"),
        evidence_items=news_items,
        deterministic_candidates=[_candidate("headline", {"title": item.get("title", "")}) for item in news_items[:5]],
    )


def build_market_context_packet(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    return _packet(
        bundle_dict,
        allowed_source_types=("macro", "market", "news"),
        evidence_items=[_macro_item(bundle_dict), _market_item(bundle_dict), *_news_items(bundle_dict, limit=3)],
        deterministic_candidates=[_candidate("macro", bundle_dict.get("macro") or {})],
    )


def build_sentiment_packet(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    return _packet(
        bundle_dict,
        allowed_source_types=("sentiment", "news", "market"),
        evidence_items=[_sentiment_item(bundle_dict), _market_item(bundle_dict), *_news_items(bundle_dict, limit=5)],
        deterministic_candidates=[_candidate("sentiment", bundle_dict.get("sentiment") or {})],
    )


def build_fundamentals_packet(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    metrics = bundle_dict.get("metrics") or {}
    return _packet(
        bundle_dict,
        allowed_source_types=("fundamentals", "profile"),
        evidence_items=[_fundamentals_item(bundle_dict), _profile_item(bundle_dict)],
        deterministic_candidates=[_candidate("fundamentals", metrics.get("fundamentals") or {})],
    )


def build_earnings_packet(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    return _packet(
        bundle_dict,
        allowed_source_types=("earnings", "fundamentals", "news"),
        evidence_items=[_earnings_item(bundle_dict), _fundamentals_item(bundle_dict), *_news_items(bundle_dict, limit=3)],
        deterministic_candidates=[_candidate("earnings", bundle_dict.get("earnings") or {})],
    )


def build_filings_packet(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    filings = [_filing_item(item) for item in _as_list(bundle_dict.get("filings")) if isinstance(item, dict)]
    return _packet(
        bundle_dict,
        allowed_source_types=("filings", "sec"),
        evidence_items=filings,
        deterministic_candidates=[_candidate("filing", item) for item in filings[:5]],
    )


def build_valuation_packet(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    return _packet(
        bundle_dict,
        allowed_source_types=("fundamentals", "market", "profile"),
        evidence_items=[_fundamentals_item(bundle_dict), _market_item(bundle_dict), _profile_item(bundle_dict)],
        deterministic_candidates=[_candidate("valuation", (bundle_dict.get("metrics") or {}).get("fundamentals") or {})],
    )


def build_insider_institutional_packet(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    return _packet(
        bundle_dict,
        allowed_source_types=("insider", "institutional", "filings"),
        evidence_items=[_insider_item(bundle_dict), *_filing_items(bundle_dict, limit=3)],
        deterministic_candidates=[_candidate("insider", bundle_dict.get("form4") or {})],
    )


def build_research_factors_packet(bundle_dict: dict[str, Any], upstream: dict[str, Any]) -> dict[str, Any]:
    return _packet(
        bundle_dict,
        allowed_source_types=("fundamentals", "market", "macro", "news"),
        evidence_items=[_fundamentals_item(bundle_dict), _market_item(bundle_dict), _macro_item(bundle_dict), *_news_items(bundle_dict, limit=3)],
        deterministic_candidates=[],
        upstream=upstream,
    )


def build_risk_packet(bundle_dict: dict[str, Any], upstream: dict[str, Any]) -> dict[str, Any]:
    return _packet(
        bundle_dict,
        allowed_source_types=("news", "macro", "fundamentals", "filings", "earnings", "market"),
        evidence_items=[
            *_news_items(bundle_dict, limit=5),
            _macro_item(bundle_dict),
            _fundamentals_item(bundle_dict),
            *_filing_items(bundle_dict, limit=3),
            _earnings_item(bundle_dict),
            _market_item(bundle_dict),
        ],
        deterministic_candidates=[],
        upstream=upstream,
    )


def build_balanced_thesis_packet(bundle_dict: dict[str, Any], upstream: dict[str, Any]) -> dict[str, Any]:
    return _packet(
        bundle_dict,
        allowed_source_types=("agent_outputs",),
        evidence_items=[],
        deterministic_candidates=[],
        upstream=upstream,
    )


def build_research_synthesizer_packet(bundle_dict: dict[str, Any], upstream: dict[str, Any]) -> dict[str, Any]:
    return _packet(
        bundle_dict,
        allowed_source_types=("agent_outputs", "citations"),
        evidence_items=[],
        deterministic_candidates=[],
        upstream=upstream,
    )


def build_evidence_auditor_packet(bundle_dict: dict[str, Any], upstream: dict[str, Any]) -> dict[str, Any]:
    packet = _packet(
        bundle_dict,
        allowed_source_types=("citations", "agent_outputs"),
        evidence_items=[],
        deterministic_candidates=[],
        upstream=upstream,
    )
    packet["citation_registry"] = _citations_for(bundle_dict, ("citations", "agent_outputs", "news", "market", "macro", "fundamentals", "sec_filing", "earnings", "sentiment", "insider"))
    packet["final_report"] = upstream.get("research_synthesizer", {})
    return packet


def _packet(
    bundle_dict: dict[str, Any],
    *,
    allowed_source_types: tuple[str, ...],
    evidence_items: list[dict[str, Any]],
    deterministic_candidates: list[dict[str, Any]],
    upstream: dict[str, Any] | None = None,
) -> dict[str, Any]:
    filtered_items = [item for item in evidence_items if item]
    citations = _citations_for(bundle_dict, allowed_source_types)
    return {
        "ticker": bundle_dict.get("ticker", ""),
        "company_name": bundle_dict.get("company_name", ""),
        "question": bundle_dict.get("query", ""),
        "query": bundle_dict.get("query", ""),
        "allowed_citation_ids": [c["id"] for c in citations if c.get("id")],
        "evidence_items": filtered_items,
        "deterministic_summary": _summarize_items(filtered_items),
        "deterministic_candidates": deterministic_candidates,
        "upstream_summaries": _upstream_summaries(upstream or {}),
        "warnings": _str_list(bundle_dict.get("warnings")),
    }


def _market_item(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    quote = bundle_dict.get("quote") or {}
    return {
        "source_type": "market",
        "title": "Market quote",
        "citation_ids": _citation_ids_for_source(bundle_dict, ("market",)),
        "data": _select(quote, ("price", "change_pct", "volume", "avg_volume", "fifty_two_week_low", "fifty_two_week_high", "52w_low", "52w_high")),
        "warnings": _str_list(quote.get("warnings")),
    }


def _news_items(bundle_dict: dict[str, Any], limit: int | None = None) -> list[dict[str, Any]]:
    citations = _citation_ids_for_source(bundle_dict, ("news",))
    items = []
    for idx, item in enumerate(_as_list(bundle_dict.get("news"))[: limit or None]):
        if not isinstance(item, dict):
            continue
        items.append(
            {
                "source_type": "news",
                "title": _str(item.get("title")),
                "snippet": _str(item.get("summary") or item.get("snippet"))[:500],
                "publisher": _str(item.get("source") or item.get("publisher")),
                "url": item.get("url"),
                "timestamp": _str(item.get("published_at") or item.get("publishedAt") or item.get("date")),
                "citation_id": item.get("citation_id") or (citations[idx] if idx < len(citations) else None),
            }
        )
    return items


def _macro_item(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    macro = bundle_dict.get("macro") or {}
    return {
        "source_type": "macro",
        "title": "Macro indicators",
        "citation_ids": _citation_ids_for_source(bundle_dict, ("macro",)),
        "data": _select(
            macro,
            (
                "fed_funds_rate",
                "cpi_yoy",
                "gdp_growth",
                "gdp_growth_qoq",
                "unemployment_rate",
                "ten_year_yield",
                "treasury_10yr",
                "proxies",
                "broad_market_change_pct",
                "broad_market_direction",
                "sector_etf",
                "sector_change_pct",
                "sector_direction",
            ),
        ),
        "warnings": _str_list(macro.get("warnings")),
    }


def _sentiment_item(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    sentiment = bundle_dict.get("sentiment") or {}
    return {
        "source_type": "sentiment",
        "title": "Sentiment signals",
        "citation_ids": _citation_ids_for_source(bundle_dict, ("sentiment",)),
        "data": _select(sentiment, ("sentiment_label", "label", "sentiment_score", "score", "signals")),
        "warnings": _str_list(sentiment.get("warnings")),
    }


def _fundamentals_item(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    metrics = bundle_dict.get("metrics") or {}
    fundamentals = metrics.get("fundamentals") or {}
    return {
        "source_type": "fundamentals",
        "title": "Fundamentals",
        "citation_ids": _citation_ids_for_source(bundle_dict, ("fundamentals",)),
        "data": _select(
            fundamentals,
            (
                "pe_ratio",
                "trailingPE",
                "forward_pe",
                "forwardPE",
                "market_cap",
                "marketCap",
                "revenue",
                "totalRevenue",
                "profit_margin",
                "profitMargins",
                "revenue_growth",
                "revenueGrowth",
                "eps",
                "trailingEps",
                "debt_to_equity",
                "debtToEquity",
            ),
        ),
        "warnings": _str_list(fundamentals.get("warnings")),
    }


def _profile_item(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    profile = (bundle_dict.get("metrics") or {}).get("profile") or {}
    return {
        "source_type": "profile",
        "title": "Company profile",
        "citation_ids": _citation_ids_for_source(bundle_dict, ("profile",)),
        "data": _select(profile, ("name", "sector", "industry", "summary")),
        "warnings": _str_list(profile.get("warnings")),
    }


def _earnings_item(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    earnings = bundle_dict.get("earnings") or {}
    return {
        "source_type": "earnings",
        "title": "Earnings",
        "citation_ids": _citation_ids_for_source(bundle_dict, ("earnings",)),
        "data": _select(earnings, ("history", "earnings_history", "next_earnings_date", "next_report_date")),
        "warnings": _str_list(earnings.get("warnings")),
    }


def _filing_items(bundle_dict: dict[str, Any], limit: int | None = None) -> list[dict[str, Any]]:
    return [_filing_item(item) for item in _as_list(bundle_dict.get("filings"))[: limit or None] if isinstance(item, dict)]


def _filing_item(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "source_type": "filings",
        "form_type": _str(item.get("form_type") or item.get("type")),
        "description": _str(item.get("description") or item.get("title"))[:300],
        "filed_at": _str(item.get("filed_at") or item.get("filed_date")),
        "url": item.get("url"),
        "citation_id": item.get("citation_id"),
    }


def _insider_item(bundle_dict: dict[str, Any]) -> dict[str, Any]:
    insider = bundle_dict.get("form4") or bundle_dict.get("insider") or {}
    return {
        "source_type": "insider",
        "title": "Insider activity",
        "citation_ids": _citation_ids_for_source(bundle_dict, ("insider",)),
        "data": _select(insider, ("transactions", "warnings")),
        "warnings": _str_list(insider.get("warnings")),
    }


def _candidate(kind: str, data: dict[str, Any]) -> dict[str, Any]:
    return {"kind": kind, "data": data}


def _citations_for(bundle_dict: dict[str, Any], allowed_source_types: tuple[str, ...]) -> list[dict[str, Any]]:
    allowed = _normalize_source_types(allowed_source_types)
    result = []
    for citation in _as_list(bundle_dict.get("citations")):
        if not isinstance(citation, dict):
            continue
        source_type = _normalize_source_type(_str(citation.get("source_type")))
        if source_type in allowed or "citations" in allowed:
            result.append(
                {
                    "id": citation.get("id") or citation.get("citation_id"),
                    "source_type": citation.get("source_type"),
                    "provider": citation.get("provider"),
                    "title": citation.get("title"),
                    "url": citation.get("url"),
                }
            )
    return result


def _citation_ids_for_source(bundle_dict: dict[str, Any], source_types: tuple[str, ...]) -> list[str]:
    return [c["id"] for c in _citations_for(bundle_dict, source_types) if c.get("id")]


def _normalize_source_types(values: tuple[str, ...]) -> set[str]:
    return {_normalize_source_type(value) for value in values}


def _normalize_source_type(value: str) -> str:
    aliases = {
        "quote": "market",
        "chart": "market",
        "web": "news",
        "filings": "sec_filing",
        "sec": "sec_filing",
        "institutional": "insider",
        "agent_outputs": "agent_outputs",
        "citations": "citations",
    }
    return aliases.get(value, value)


def _upstream_summaries(upstream: dict[str, Any]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for agent_id, output in upstream.items():
        if not isinstance(output, dict):
            continue
        result[agent_id] = {
            "summary": output.get("summary", ""),
            "key_findings": output.get("key_findings", [])[:5] if isinstance(output.get("key_findings"), list) else [],
            "confidence_score": output.get("confidence_score") or output.get("confidence"),
            "citation_ids": output.get("citation_ids") or output.get("citations") or [],
            "warnings": output.get("warnings") or [],
        }
    return result


def _summarize_items(items: list[dict[str, Any]]) -> str:
    source_types = [item.get("source_type", "unknown") for item in items if item]
    return f"{len(items)} evidence item(s): {', '.join(source_types[:6])}." if items else "No scoped evidence items available."


def _select(data: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    return {key: data.get(key) for key in keys if key in data and data.get(key) is not None}


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _str_list(value: Any) -> list[str]:
    return [item for item in _as_list(value) if isinstance(item, str)]


def _str(value: Any) -> str:
    return value if isinstance(value, str) else "" if value is None else str(value)


__all__ = [
    "build_balanced_thesis_packet",
    "build_earnings_packet",
    "build_evidence_auditor_packet",
    "build_filings_packet",
    "build_fundamentals_packet",
    "build_insider_institutional_packet",
    "build_market_context_packet",
    "build_news_packet",
    "build_price_action_packet",
    "build_research_factors_packet",
    "build_research_synthesizer_packet",
    "build_risk_packet",
    "build_sentiment_packet",
    "build_valuation_packet",
]
