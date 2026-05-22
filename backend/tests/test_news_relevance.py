"""Tests for ticker-specific news relevance filtering."""

from __future__ import annotations

from tradingagents.utils.relevance import is_relevant_news, rank_relevant_news


def test_nvda_article_is_accepted():
    item = {
        "title": "NVDA shares move after Nvidia announces new AI chips",
        "summary": "Investors are watching Nvidia data-center demand.",
        "source": "Reuters",
    }

    assert is_relevant_news(item, "NVDA", "NVIDIA Corporation", "Why is NVDA moving today?")


def test_spacex_ipo_article_is_rejected_for_nvda():
    item = {
        "title": "SpaceX IPO speculation heats up",
        "summary": "Private space company investors are watching the listing market.",
        "source": "MarketWatch",
    }

    assert not is_relevant_news(item, "NVDA", "NVIDIA Corporation", "Why is NVDA moving today?")


def test_etf_article_is_rejected_unless_query_asks_about_etf_or_sector():
    item = {
        "title": "AI ETF sees fresh inflows",
        "summary": "The fund lists NVDA among many holdings.",
        "tickers_mentioned": ["NVDA", "AMD"],
        "source": "Yahoo Finance",
    }

    assert not is_relevant_news(item, "NVDA", "NVIDIA Corporation", "Why is NVDA moving today?")
    assert is_relevant_news(item, "NVDA", "NVIDIA Corporation", "How is the AI ETF and sector affecting NVDA?")


def test_generic_ai_chip_article_requires_nvda_or_company_mention():
    accepted = {
        "title": "AI chip demand remains strong",
        "summary": "Nvidia is one company investors are tracking in the accelerator market.",
        "source": "CNBC",
    }
    rejected = {
        "title": "AI chip demand remains strong",
        "summary": "Semiconductor investors are watching broad accelerator demand.",
        "source": "CNBC",
    }

    assert is_relevant_news(accepted, "NVDA", "NVIDIA Corporation", "Why is NVDA moving today?")
    assert not is_relevant_news(rejected, "NVDA", "NVIDIA Corporation", "Why is NVDA moving today?")


def test_rank_relevant_news_sorts_by_score_and_annotates_reason():
    items = [
        {"title": "SpaceX IPO speculation heats up", "summary": "", "url": "https://example.com/spacex"},
        {"title": "Nvidia announces data-center update", "summary": "NVDA shares moved.", "url": "https://example.com/nvda"},
    ]

    result = rank_relevant_news(items, "NVDA", "NVIDIA Corporation", "NVDA data-center update", limit=5)

    assert len(result) == 1
    assert result[0]["relevance_score"] > 0
    assert "relevance_reason" in result[0]
