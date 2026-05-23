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


class NewsList(list):
    """A list of news articles with attached diagnostics metadata."""
    def __init__(self, iterable=None, diagnostics=None):
        super().__init__(iterable or [])
        self.diagnostics = diagnostics or []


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

        Chain: Marketaux -> FMP News -> NewsAPI -> NewsData -> TheNewsAPI -> yfinance news -> Tavily
        Articles from multiple providers are merged and deduplicated by URL.
        """
        symbol = ticker.upper().strip()
        seen_urls: set[str] = set()
        articles: list[dict[str, Any]] = []
        diagnostics = []

        def _finalize() -> NewsList:
            from tradingagents.utils.relevance import rank_relevant_news
            res = rank_relevant_news(
                articles,
                symbol,
                company_name=company_name,
                question=question,
                limit=limit,
            )
            return NewsList(res, diagnostics=diagnostics)

        from tradingagents.infra.config import (
            has_marketaux, has_fmp, has_newsapi, has_newsdata, has_thenewsapi, has_tavily
        )
        from tradingagents.utils.relevance import score_news_relevance

        # 1-6. Standard providers in priority order
        providers_chain = [
            (
                "marketaux",
                has_marketaux,
                lambda: __import__("tradingagents.providers.marketaux", fromlist=["get_marketaux_news"]).get_marketaux_news(symbol, limit=limit)
            ),
            (
                "fmp",
                has_fmp,
                lambda: __import__("tradingagents.providers.fmp", fromlist=["get_fmp_news"]).get_fmp_news(symbol, limit=limit)
            ),
            (
                "newsapi",
                has_newsapi,
                lambda: __import__("tradingagents.providers.newsapi", fromlist=["get_newsapi_articles"]).get_newsapi_articles(symbol, limit=limit)
            ),
            (
                "newsdata",
                has_newsdata,
                lambda: __import__("tradingagents.providers.newsdata", fromlist=["get_newsdata_articles"]).get_newsdata_articles(symbol, limit=limit)
            ),
            (
                "thenewsapi",
                has_thenewsapi,
                lambda: __import__("tradingagents.providers.thenewsapi", fromlist=["get_thenewsapi_articles"]).get_thenewsapi_articles(symbol, limit=limit)
            ),
            (
                "yfinance",
                lambda: True,  # Always available
                lambda: __import__("tradingagents.providers.news", fromlist=["get_news"]).get_news(symbol, limit=limit)
            ),
        ]

        for provider_id, check_config, fetch_fn in providers_chain:
            # If we already have enough relevant articles, we can stop the fallback chain
            if len(articles) >= limit:
                break

            configured = check_config()
            diag = {
                "provider": provider_id,
                "configured": configured,
                "provider_attempted": False,
                "result_count": 0,
                "accepted_count_after_relevance": 0,
                "rejected_count": 0,
                "failure_reason": None,
            }
            diagnostics.append(diag)

            if not configured:
                continue

            diag["provider_attempted"] = True
            try:
                raw_items = fetch_fn()
                if isinstance(raw_items, dict):
                    raw_items = raw_items.get("news", []) or []
                elif not isinstance(raw_items, list):
                    raw_items = []

                diag["result_count"] = len(raw_items)

                for item in raw_items:
                    if not isinstance(item, dict):
                        continue
                    url = item.get("url") or ""
                    if url and url in seen_urls:
                        diag["rejected_count"] += 1
                        continue

                    # Score relevance
                    score, reasons = score_news_relevance(item, symbol, company_name, question)
                    if score > 0:
                        enriched = dict(item)
                        enriched["relevance_score"] = score
                        enriched["relevance_reason"] = reasons
                        articles.append(enriched)
                        if url:
                            seen_urls.add(url)
                        diag["accepted_count_after_relevance"] += 1
                    else:
                        diag["rejected_count"] += 1

            except Exception as exc:
                diag["failure_reason"] = f"{type(exc).__name__}: {str(exc)}"
                logger.debug("%s news failed ticker=%s error=%s", provider_id, symbol, exc)

        # 7. Tavily (final fallback/enrichment)
        tavily_configured = has_tavily()
        tavily_diag = {
            "provider": "tavily",
            "configured": tavily_configured,
            "provider_attempted": False,
            "result_count": 0,
            "accepted_count_after_relevance": 0,
            "rejected_count": 0,
            "failure_reason": None,
        }
        diagnostics.append(tavily_diag)

        # Decide whether we should call Tavily
        # Tavily should be final fallback/enrichment, called mainly when:
        # - dedicated providers and yfinance return no relevant article catalysts
        # - or we still need more articles to reach the limit
        # - or the query needs broader web/macro/geopolitical context (question is non-empty)
        should_call_tavily = tavily_configured and (
            len(articles) < limit
            or bool(question)
            or len(articles) == 0
        )

        if should_call_tavily:
            tavily_diag["provider_attempted"] = True
            try:
                from tradingagents.providers.tavily import get_tavily_news
                raw_items = get_tavily_news(symbol, company_name=company_name, question=question, limit=limit)
                tavily_diag["result_count"] = len(raw_items)

                for item in raw_items:
                    if not isinstance(item, dict):
                        continue
                    url = item.get("url") or ""
                    if url and url in seen_urls:
                        tavily_diag["rejected_count"] += 1
                        continue

                    # Score relevance
                    score, reasons = score_news_relevance(item, symbol, company_name, question)
                    if score > 0:
                        enriched = dict(item)
                        enriched["relevance_score"] = score
                        enriched["relevance_reason"] = reasons
                        articles.append(enriched)
                        if url:
                            seen_urls.add(url)
                        tavily_diag["accepted_count_after_relevance"] += 1
                    else:
                        tavily_diag["rejected_count"] += 1

            except Exception as exc:
                tavily_diag["failure_reason"] = f"{type(exc).__name__}: {str(exc)}"
                logger.debug("tavily news failed ticker=%s error=%s", symbol, exc)

        return _finalize()

    # ── Fundamentals ────────────────────────────────────────────────────────────

    def get_fundamentals(self, ticker: str) -> dict[str, Any]:
        """Return fundamentals using unified FinancialStatementService snapshot."""
        symbol = ticker.upper().strip()
        from tradingagents.services.financial_statement_service import FinancialStatementService
        service = FinancialStatementService()
        try:
            result = service.get_financial_snapshot(symbol)
            # Flatten latest_metrics for backward compatibility
            if "latest_metrics" in result:
                for k, val in result["latest_metrics"].items():
                    if isinstance(val, dict) and "value" in val:
                        result[k] = val["value"]
            result["source"] = "multi-provider"
            logger.debug("fundamentals via FinancialStatementService snapshot ticker=%s", symbol)
            return result
        except Exception as exc:
            logger.debug("FinancialStatementService get_financial_snapshot failed in router for %s: %s", symbol, exc)
            return {
                "ticker": symbol,
                "company_name": f"{symbol} Corporation",
                "currency": "USD",
                "statements": {},
                "latest_metrics": {},
                "warnings": [f"snapshot_failed: {str(exc)}"],
                "data_quality": {"overall": "insufficient", "providers_used": [], "missing_fields": [], "warnings": [], "audit_notes": []},
                "not_investment_advice": True,
                "source": "failed",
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
        try:
            import yfinance
            yf_installed = True
        except ImportError:
            yf_installed = False

        return [
            {"name": "yfinance", "configured": yf_installed, "purpose": "quotes, profiles, fundamentals, news (free, no key)"},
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
