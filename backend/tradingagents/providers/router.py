"""ProviderRouter -- central fallback dispatcher for all data providers.

Services call the router; the router calls vendor adapters in priority order,
falling back gracefully when a provider is unconfigured or fails.

Fallback chains:
  quote:       Twelve Data -> FMP -> yfinance -> Finnhub -> Alpha Vantage -> unavailable
  profile:     FMP -> yfinance -> demo
  news:        Marketaux -> FMP News -> Tavily -> NewsAPI -> NewsData -> TheNewsAPI -> yfinance news -> unavailable
  fundamentals: FMP -> yfinance -> demo
  macro:       FRED (expanded) -> ETF/index proxies -> unavailable

All methods return the same dict shapes as the underlying providers.
Never raises -- failures become warnings in the returned dict.

Research-only. All data is for informational purposes only.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)


class ProviderRouter:
    """Central provider dispatch with fallback chains."""

    # ── Quote ───────────────────────────────────────────────────────────────────

    def get_quote(self, ticker: str) -> dict[str, Any]:
        """Return a quote dict using best available provider.

        Chain: Twelve Data -> FMP -> yfinance -> Finnhub -> Alpha Vantage -> unavailable
        """
        symbol = ticker.upper().strip()

        # 1. Twelve Data
        try:
            from tradingagents.providers.twelve_data import get_twelve_data_quote
            result = get_twelve_data_quote(symbol)
            if result and result.get("price"):
                logger.debug("quote via twelve_data ticker=%s", symbol)
                return result
        except Exception as exc:
            logger.debug("twelve_data_quote failed ticker=%s error=%s", symbol, exc)

        # 2. FMP
        try:
            from tradingagents.providers.fmp import get_fmp_quote
            result = get_fmp_quote(symbol)
            if result and result.get("price"):
                logger.debug("quote via fmp ticker=%s", symbol)
                return result
        except Exception as exc:
            logger.debug("fmp_quote failed ticker=%s error=%s", symbol, exc)

        # 3. yfinance (free source)
        try:
            from tradingagents.providers.market_data import get_quote
            result = get_quote(symbol)
            if result and result.get("price"):
                logger.debug("quote via yfinance ticker=%s", symbol)
                return result
        except Exception as exc:
            logger.debug("yfinance_quote failed ticker=%s error=%s", symbol, exc)

        # 4. Finnhub
        try:
            from tradingagents.providers.market.fallbacks import get_finnhub_quote
            result = get_finnhub_quote(symbol)
            if result and result.get("price"):
                logger.debug("quote via finnhub ticker=%s", symbol)
                return result
        except Exception as exc:
            logger.debug("finnhub_quote failed ticker=%s error=%s", symbol, exc)

        # 5. Alpha Vantage
        try:
            from tradingagents.providers.market.fallbacks import get_alpha_vantage_quote
            result = get_alpha_vantage_quote(symbol)
            if result and result.get("price"):
                logger.debug("quote via alpha_vantage ticker=%s", symbol)
                return result
        except Exception as exc:
            logger.debug("alpha_vantage_quote failed ticker=%s error=%s", symbol, exc)

        # 6. Graceful empty
        logger.warning("all quote providers failed ticker=%s", symbol)
        return {
            "ticker": symbol,
            "price": None,
            "source": "unavailable",
            "warnings": [f"quote_all_providers_failed: {symbol}"],
        }

    # ── Profile ─────────────────────────────────────────────────────────────────

    def get_profile(self, ticker: str) -> dict[str, Any]:
        """Return a company profile using best available provider.

        Chain: FMP -> yfinance -> demo
        """
        symbol = ticker.upper().strip()

        # 1. FMP
        try:
            from tradingagents.providers.fmp import get_fmp_profile
            result = get_fmp_profile(symbol)
            if result and result.get("name"):
                logger.debug("profile via fmp ticker=%s", symbol)
                return result
        except Exception as exc:
            logger.debug("fmp_profile failed ticker=%s error=%s", symbol, exc)

        # 2. yfinance
        try:
            from tradingagents.providers.market_data import get_profile
            result = get_profile(symbol)
            if result and result.get("name"):
                logger.debug("profile via yfinance ticker=%s", symbol)
                return result
        except Exception as exc:
            logger.debug("yfinance_profile failed ticker=%s error=%s", symbol, exc)

        # 3. Graceful empty
        logger.warning("all profile providers failed ticker=%s", symbol)
        return {
            "ticker": symbol,
            "name": symbol,
            "source": "unavailable",
            "warnings": [f"profile_all_providers_failed: {symbol}"],
        }

    # ── News ────────────────────────────────────────────────────────────────────

    def get_news(
        self,
        ticker: str,
        *,
        limit: int = 10,
        company_name: str = "",
        question: str = "",
    ) -> list[dict[str, Any]]:
        """Return news articles using best available provider(s).

        Chain: Marketaux -> FMP News -> Tavily -> NewsAPI -> NewsData -> TheNewsAPI -> yfinance news -> unavailable
        Articles from multiple providers are merged and deduplicated by URL.
        """
        symbol = ticker.upper().strip()
        seen_urls: set[str] = set()
        articles: list[dict[str, Any]] = []

        def _finalize() -> list[dict[str, Any]]:
            from tradingagents.utils.relevance import rank_relevant_news
            return rank_relevant_news(
                articles,
                symbol,
                company_name=company_name,
                question=question,
                limit=limit,
            )

        def _add(items: list[dict[str, Any]]) -> None:
            for item in items:
                url = item.get("url") or ""
                if url and url in seen_urls:
                    continue
                if url:
                    seen_urls.add(url)
                articles.append(item)

        # 1. Marketaux
        try:
            from tradingagents.providers.marketaux import get_marketaux_news
            _add(get_marketaux_news(symbol, limit=limit))
        except Exception as exc:
            logger.debug("marketaux failed ticker=%s error=%s", symbol, exc)

        if len(articles) >= limit:
            return _finalize()

        # 2. FMP stock news
        try:
            from tradingagents.providers.fmp import get_fmp_news
            _add(get_fmp_news(symbol, limit=limit))
        except Exception as exc:
            logger.debug("fmp_news failed ticker=%s error=%s", symbol, exc)

        if len(articles) >= limit:
            return _finalize()

        # 3. Tavily search
        try:
            from tradingagents.providers.tavily import get_tavily_news
            _add(get_tavily_news(symbol, company_name=company_name, question=question, limit=limit))
        except Exception as exc:
            logger.debug("tavily_news failed ticker=%s error=%s", symbol, exc)

        if len(articles) >= limit:
            return _finalize()

        # 4. NewsAPI
        try:
            from tradingagents.providers.newsapi import get_newsapi_articles
            _add(get_newsapi_articles(symbol, limit=limit))
        except Exception as exc:
            logger.debug("newsapi failed ticker=%s error=%s", symbol, exc)

        if len(articles) >= limit:
            return _finalize()

        # 5. NewsData
        try:
            from tradingagents.providers.newsdata import get_newsdata_articles
            _add(get_newsdata_articles(symbol, limit=limit))
        except Exception as exc:
            logger.debug("newsdata failed ticker=%s error=%s", symbol, exc)

        if len(articles) >= limit:
            return _finalize()

        # 6. TheNewsAPI
        try:
            from tradingagents.providers.thenewsapi import get_thenewsapi_articles
            _add(get_thenewsapi_articles(symbol, limit=limit))
        except Exception as exc:
            logger.debug("thenewsapi failed ticker=%s error=%s", symbol, exc)

        if len(articles) >= limit:
            return _finalize()

        # 7. yfinance news (free source)
        try:
            from tradingagents.providers.news import get_news
            yf_data = get_news(symbol, limit=limit)
            _add(yf_data.get("news", yf_data) if isinstance(yf_data, dict) else yf_data)
        except Exception as exc:
            logger.debug("yfinance_news failed ticker=%s error=%s", symbol, exc)

        return _finalize()

    # ── Fundamentals ────────────────────────────────────────────────────────────

    def get_fundamentals(self, ticker: str) -> dict[str, Any]:
        """Return fundamentals using best available provider.

        Chain: FMP -> EODHD -> yfinance -> demo
        """
        symbol = ticker.upper().strip()

        # 1. FMP
        try:
            from tradingagents.providers.fmp import get_fmp_fundamentals
            result = get_fmp_fundamentals(symbol)
            if result and result.get("pe_ratio") is not None:
                logger.debug("fundamentals via fmp ticker=%s", symbol)
                return result
        except Exception as exc:
            logger.debug("fmp_fundamentals failed ticker=%s error=%s", symbol, exc)

        # 2. EODHD
        try:
            from tradingagents.providers.eodhd import get_eodhd_fundamentals
            result = get_eodhd_fundamentals(symbol)
            if result and (result.get("pe_ratio") is not None or result.get("market_cap")):
                logger.debug("fundamentals via eodhd ticker=%s", symbol)
                return result
        except Exception as exc:
            logger.debug("eodhd_fundamentals failed ticker=%s error=%s", symbol, exc)

        # 3. yfinance
        try:
            from tradingagents.providers.fundamentals import get_fundamentals
            result = get_fundamentals(symbol)
            if result:
                logger.debug("fundamentals via yfinance ticker=%s", symbol)
                return result
        except Exception as exc:
            logger.debug("yfinance_fundamentals failed ticker=%s error=%s", symbol, exc)

        # 4. Graceful empty
        logger.warning("all fundamentals providers failed ticker=%s", symbol)
        return {
            "ticker": symbol,
            "source": "unavailable",
            "warnings": [f"fundamentals_all_providers_failed: {symbol}"],
        }

    # ── Macro ───────────────────────────────────────────────────────────────────

    def get_macro_context(self, *, sector: str | None = None) -> dict[str, Any]:
        """Return macro indicators via FRED or ETF/index proxies."""
        try:
            from tradingagents.providers.macro import get_macro_context
            return get_macro_context(sector=sector)
        except Exception as exc:
            logger.debug("macro_context failed error=%s", exc)
            return {
                "source": "unavailable",
                "warnings": [f"macro_all_providers_failed: {type(exc).__name__}"],
            }

    # ── Web search ──────────────────────────────────────────────────────────────

    def search_web(self, query: str, *, max_results: int = 5) -> list[dict[str, Any]]:
        """Return web search results via Tavily or [] when unconfigured."""
        try:
            from tradingagents.providers.tavily import search_tavily
            return search_tavily(query, max_results=max_results)
        except Exception as exc:
            logger.debug("tavily_search failed error=%s", exc)
            return []

    # ── Provider status ─────────────────────────────────────────────────────────

    def provider_status(self) -> list[dict[str, str | bool]]:
        """Return configuration status for all registered providers.

        Never exposes key values, lengths, or partial keys.
        Only returns provider name, configured status, and purpose.
        """
        from tradingagents.infra.config import (
            has_fmp, has_twelve_data, has_eodhd, has_deepseek,
            has_newsapi, has_newsdata, has_thenewsapi, has_tavily, has_marketaux,
            has_finnhub, has_fred, has_alpha_vantage,
            has_anthropic, has_openai,
        )
        return [
            {"name": "yfinance", "configured": True, "purpose": "quotes, profiles, fundamentals, news (free, no key)"},
            {"name": "Financial Modeling Prep", "configured": has_fmp(), "purpose": "quotes, profiles, fundamentals, news"},
            {"name": "Twelve Data", "configured": has_twelve_data(), "purpose": "real-time quotes"},
            {"name": "EODHD", "configured": has_eodhd(), "purpose": "quotes, fundamentals"},
            {"name": "Finnhub", "configured": has_finnhub(), "purpose": "quote fallback"},
            {"name": "Alpha Vantage", "configured": has_alpha_vantage(), "purpose": "quote fallback"},
            {"name": "FRED", "configured": has_fred(), "purpose": "macro indicators"},
            {"name": "Marketaux", "configured": has_marketaux(), "purpose": "finance-specific entity news"},
            {"name": "NewsAPI", "configured": has_newsapi(), "purpose": "news articles"},
            {"name": "NewsData", "configured": has_newsdata(), "purpose": "news articles"},
            {"name": "TheNewsAPI", "configured": has_thenewsapi(), "purpose": "news articles"},
            {"name": "Tavily", "configured": has_tavily(), "purpose": "web search, news enrichment"},
            {"name": "DeepSeek", "configured": has_deepseek(), "purpose": "LLM prose refinement"},
            {"name": "Anthropic", "configured": has_anthropic(), "purpose": "LLM prose refinement"},
            {"name": "OpenAI", "configured": has_openai(), "purpose": "LLM prose refinement"},
        ]


# Module-level singleton
_router: ProviderRouter | None = None


def get_router() -> ProviderRouter:
    """Return the module-level ProviderRouter singleton."""
    global _router
    if _router is None:
        _router = ProviderRouter()
    return _router
