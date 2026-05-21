"""Tests for per-agent evidence packet builders."""

from __future__ import annotations

from tradingagents.core.agents.evidence_packets import (
    build_evidence_auditor_packet,
    build_news_packet,
    build_price_action_packet,
    build_research_synthesizer_packet,
    build_risk_packet,
)


def _bundle() -> dict:
    return {
        "ticker": "NVDA",
        "company_name": "NVIDIA Corporation",
        "query": "Why is NVDA moving today?",
        "quote": {"price": 120.0, "change_pct": 3.2, "volume": 100, "avg_volume": 50},
        "news": [
            {
                "title": "Nvidia announces new product",
                "summary": "Short article summary.",
                "content": "FULL ARTICLE TEXT SHOULD NOT APPEAR",
                "source": "Demo News",
                "url": "https://example.com/news",
                "published_at": "2026-05-21T10:00:00Z",
            }
        ],
        "metrics": {
            "fundamentals": {"pe_ratio": 45, "revenue_growth": 0.2},
            "profile": {"name": "NVIDIA", "sector": "Technology"},
        },
        "macro": {"fed_funds_rate": 5.0, "cpi_yoy": 3.1},
        "earnings": {"next_earnings_date": "2026-06-01"},
        "filings": [{"form_type": "10-Q", "description": "Quarterly report", "filed_at": "2026-04-01"}],
        "sentiment": {"sentiment_label": "positive"},
        "form4": {"transactions": []},
        "citations": [
            {"id": "c_market", "source_type": "market", "provider": "demo"},
            {"id": "c_news", "source_type": "news", "provider": "demo", "title": "News", "url": "https://example.com/news"},
            {"id": "c_macro", "source_type": "macro", "provider": "demo"},
            {"id": "c_fund", "source_type": "fundamentals", "provider": "demo"},
            {"id": "c_filing", "source_type": "sec_filing", "provider": "demo"},
            {"id": "c_earnings", "source_type": "earnings", "provider": "demo"},
        ],
        "warnings": ["provider_partial"],
    }


def test_price_action_packet_contains_only_market_quote_evidence():
    packet = build_price_action_packet(_bundle())
    assert packet["ticker"] == "NVDA"
    assert packet["allowed_citation_ids"] == ["c_market"]
    assert {item["source_type"] for item in packet["evidence_items"]} == {"market"}
    assert "news" not in str(packet["evidence_items"]).lower()


def test_news_packet_contains_sanitized_news_without_full_article_text():
    packet = build_news_packet(_bundle())
    assert packet["allowed_citation_ids"] == ["c_news"]
    assert packet["evidence_items"][0]["source_type"] == "news"
    assert packet["evidence_items"][0]["title"] == "Nvidia announces new product"
    assert "FULL ARTICLE TEXT SHOULD NOT APPEAR" not in str(packet)
    assert "content" not in packet["evidence_items"][0]


def test_risk_packet_may_include_multiple_evidence_categories():
    packet = build_risk_packet(_bundle(), upstream={})
    source_types = {item["source_type"] for item in packet["evidence_items"]}
    assert {"news", "macro", "fundamentals", "filings", "earnings", "market"}.issubset(source_types)
    assert set(packet["allowed_citation_ids"]) >= {"c_news", "c_macro", "c_fund", "c_filing", "c_earnings", "c_market"}


def test_synthesizer_packet_consumes_upstream_validated_outputs():
    upstream = {
        "price_action": {
            "summary": "Price moved higher.",
            "key_findings": [{"claim": "Price rose", "citation_ids": ["c_market"]}],
            "confidence_score": 70,
            "citation_ids": ["c_market"],
            "warnings": [],
        }
    }
    packet = build_research_synthesizer_packet(_bundle(), upstream=upstream)
    assert packet["evidence_items"] == []
    assert packet["upstream_summaries"]["price_action"]["summary"] == "Price moved higher."
    assert packet["upstream_summaries"]["price_action"]["citation_ids"] == ["c_market"]


def test_auditor_packet_consumes_final_report_and_citation_registry():
    upstream = {"research_synthesizer": {"summary": "Final report.", "citations_used": ["c_market"]}}
    packet = build_evidence_auditor_packet(_bundle(), upstream=upstream)
    assert packet["final_report"] == upstream["research_synthesizer"]
    registry_ids = {c["id"] for c in packet["citation_registry"]}
    assert "c_market" in registry_ids
    assert "c_news" in registry_ids
