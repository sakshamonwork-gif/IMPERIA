"""Tests for citation utilities."""

from __future__ import annotations

import pytest

from tradingagents.schemas.research import Citation, EvidenceBundle, EvidenceItem
from tradingagents.utils.citations import (
    attach_citation_to_evidence,
    deduplicate_citations,
    make_citation,
    validate_citation_ids,
)


class TestMakeCitation:
    def test_returns_citation_instance(self):
        c = make_citation("news", "yfinance")
        assert isinstance(c, Citation)

    def test_has_required_fields(self):
        c = make_citation("news", "yfinance", title="Apple Q3 Earnings", ticker="AAPL")
        assert c.source_type == "news"
        assert c.provider == "yfinance"
        assert c.title == "Apple Q3 Earnings"
        assert c.ticker == "AAPL"

    def test_id_starts_with_c_prefix(self):
        c = make_citation("market", "finnhub")
        assert c.id.startswith("c_")

    def test_id_is_stable_for_same_inputs(self):
        c1 = make_citation("news", "yfinance", url="https://example.com/a", title="Title")
        c2 = make_citation("news", "yfinance", url="https://example.com/a", title="Title")
        assert c1.id == c2.id

    def test_id_differs_for_different_url(self):
        c1 = make_citation("news", "yfinance", url="https://example.com/a")
        c2 = make_citation("news", "yfinance", url="https://example.com/b")
        assert c1.id != c2.id

    def test_id_differs_for_different_source_type(self):
        c1 = make_citation("news", "yfinance", title="X")
        c2 = make_citation("market", "yfinance", title="X")
        assert c1.id != c2.id

    def test_optional_fields_default_none(self):
        c = make_citation("macro", "FRED")
        assert c.title is None
        assert c.url is None
        assert c.ticker is None
        assert c.snippet is None
        assert c.published_at is None

    def test_accessed_at_is_set(self):
        c = make_citation("news", "reuters")
        assert c.accessed_at is not None

    def test_with_all_optional_fields(self):
        c = make_citation(
            "news",
            "reuters",
            title="Apple Earnings Beat",
            url="https://reuters.com/1",
            ticker="AAPL",
            snippet="Apple reported quarterly earnings...",
            published_at="2025-04-30T10:00:00Z",
        )
        assert c.snippet == "Apple reported quarterly earnings..."
        assert c.published_at is not None  # Pydantic coerces to datetime


class TestDeduplicateCitations:
    def test_removes_duplicate_ids(self):
        c1 = make_citation("news", "yfinance", url="https://a.com", title="A")
        c2 = make_citation("news", "yfinance", url="https://a.com", title="A")
        assert c1.id == c2.id
        result = deduplicate_citations([c1, c2])
        assert len(result) == 1

    def test_preserves_unique_citations(self):
        c1 = make_citation("news", "yfinance", url="https://a.com")
        c2 = make_citation("news", "yfinance", url="https://b.com")
        c3 = make_citation("market", "finnhub", title="Quote")
        result = deduplicate_citations([c1, c2, c3])
        assert len(result) == 3

    def test_preserves_order(self):
        c1 = make_citation("news", "p1", url="https://first.com")
        c2 = make_citation("news", "p2", url="https://second.com")
        c3 = make_citation("news", "p3", url="https://third.com")
        result = deduplicate_citations([c1, c2, c3])
        assert result[0].id == c1.id
        assert result[1].id == c2.id
        assert result[2].id == c3.id

    def test_empty_list_returns_empty(self):
        assert deduplicate_citations([]) == []

    def test_single_citation_returned(self):
        c = make_citation("macro", "FRED")
        result = deduplicate_citations([c])
        assert len(result) == 1

    def test_keeps_first_occurrence_on_duplicate(self):
        c1 = make_citation("news", "yfinance", url="https://a.com", title="First")
        c2 = make_citation("news", "yfinance", url="https://a.com", title="First")
        result = deduplicate_citations([c1, c2])
        assert result[0].id == c1.id


class TestAttachCitationToEvidence:
    def test_sets_citation_id(self):
        item = EvidenceItem(
            id="ev_001",
            source_type="news",
            provider="yfinance",
            ticker="AAPL",
            title="Some news",
            summary="Summary here.",
        )
        updated = attach_citation_to_evidence(item, "c_abc123456789")
        assert updated.citation_id == "c_abc123456789"

    def test_original_item_unchanged(self):
        item = EvidenceItem(
            id="ev_001",
            source_type="market",
            provider="yfinance",
            ticker="MSFT",
            title="MSFT Quote",
            summary="Price: 445",
        )
        _ = attach_citation_to_evidence(item, "c_xyz")
        assert item.citation_id is None

    def test_other_fields_preserved(self):
        item = EvidenceItem(
            id="ev_002",
            source_type="fundamentals",
            provider="yfinance",
            ticker="NVDA",
            title="NVDA Fundamentals",
            summary="P/E: 40",
        )
        updated = attach_citation_to_evidence(item, "c_test01")
        assert updated.id == "ev_002"
        assert updated.ticker == "NVDA"
        assert updated.title == "NVDA Fundamentals"


class TestValidateCitationIds:
    def _make_bundle(self, evidence_citation_id, actual_citation_id):
        cit = make_citation("news", "yfinance", url="https://example.com")
        cit_to_use = cit.model_copy(update={"id": actual_citation_id})
        item = EvidenceItem(
            id="ev_001",
            source_type="news",
            provider="yfinance",
            ticker="AAPL",
            title="News",
            summary="Summary",
            citation_id=evidence_citation_id,
        )
        return EvidenceBundle(
            ticker="AAPL",
            question="Why is AAPL moving?",
            evidence=[item],
            citations=[cit_to_use],
        )

    def test_no_problems_when_ids_match(self):
        bundle = self._make_bundle("c_matching_id", "c_matching_id")
        problems = validate_citation_ids(bundle)
        assert problems == []

    def test_detects_orphaned_citation_ref(self):
        bundle = self._make_bundle("c_nonexistent_id", "c_actual_real_id")
        problems = validate_citation_ids(bundle)
        assert len(problems) == 1
        assert "nonexistent" in problems[0]

    def test_empty_evidence_no_problems(self):
        bundle = EvidenceBundle(
            ticker="AAPL",
            question="Why is AAPL moving?",
            evidence=[],
            citations=[],
        )
        assert validate_citation_ids(bundle) == []

    def test_evidence_without_citation_id_is_ok(self):
        item = EvidenceItem(
            id="ev_001",
            source_type="news",
            provider="yfinance",
            ticker="AAPL",
            title="News",
            summary="Summary",
        )
        bundle = EvidenceBundle(
            ticker="AAPL",
            question="Why?",
            evidence=[item],
            citations=[],
        )
        assert validate_citation_ids(bundle) == []

    def test_multiple_items_multiple_problems(self):
        items = [
            EvidenceItem(
                id=f"ev_00{i}",
                source_type="news",
                provider="yfinance",
                ticker="AAPL",
                title=f"News {i}",
                summary="Summary",
                citation_id=f"c_missing_{i}",
            )
            for i in range(3)
        ]
        bundle = EvidenceBundle(
            ticker="AAPL",
            question="Why?",
            evidence=items,
            citations=[],
        )
        problems = validate_citation_ids(bundle)
        assert len(problems) == 3
