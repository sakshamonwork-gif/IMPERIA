"""EvidenceService -- collects provider data into an EvidenceBundle.

Fast evidence: quote + profile + news (< 3s target, no agent runtime).
Deep evidence: all providers (comprehensive, no agent runtime).

Neither path touches the ExpertAgentRuntime. Evidence collection always
precedes agent execution; this invariant is enforced by the architecture.
"""

from __future__ import annotations

import logging
from typing import Any

from tradingagents.core.query.query_plan import QueryPlan
from tradingagents.providers.router import get_router
from tradingagents.schemas.research import Citation, EvidenceBundle, EvidenceItem
from tradingagents.utils.citations import deduplicate_citations, make_citation

logger = logging.getLogger(__name__)


class EvidenceService:
    """Assembles EvidenceBundle from providers without running the agent runtime."""

    def build_fast_evidence(self, plan: QueryPlan) -> EvidenceBundle:
        """Collect lightweight evidence: quote + profile + news.

        Must NOT run the agent runtime. Returns immediately with whatever
        evidence providers could supply -- failures become warnings.
        """
        ticker = plan.ticker.upper()
        evidence: list[EvidenceItem] = []
        citations: list[Citation] = []
        warnings: list[str] = []

        self._collect_quote(ticker, evidence, citations, warnings)
        self._collect_profile(ticker, evidence, citations, warnings)
        self._collect_news(ticker, evidence, citations, warnings, limit=5, company_name=plan.company_name, question=plan.question)

        return EvidenceBundle(
            ticker=ticker,
            company_name=plan.company_name or "",
            question=plan.question,
            intent=plan.intent,
            time_window=plan.time_window,
            evidence=evidence,
            citations=deduplicate_citations(citations),
            warnings=warnings,
        )

    def build_deep_evidence(self, plan: QueryPlan) -> EvidenceBundle:
        """Collect comprehensive evidence from all providers.

        Must NOT run the agent runtime. Returns immediately with all
        evidence collected -- failures become warnings in the bundle.
        """
        ticker = plan.ticker.upper()
        evidence: list[EvidenceItem] = []
        citations: list[Citation] = []
        warnings: list[str] = []

        self._collect_quote(ticker, evidence, citations, warnings)
        self._collect_profile(ticker, evidence, citations, warnings)
        self._collect_news(ticker, evidence, citations, warnings, limit=20, company_name=plan.company_name, question=plan.question)
        self._collect_macro(evidence, citations, warnings, sector=_sector_from_evidence(evidence))
        self._collect_fundamentals(ticker, evidence, citations, warnings)
        self._collect_filings(ticker, evidence, citations, warnings)
        self._collect_sentiment(ticker, evidence, citations, warnings)
        self._collect_insider_activity(ticker, evidence, citations, warnings)

        return EvidenceBundle(
            ticker=ticker,
            company_name=plan.company_name or "",
            question=plan.question,
            intent=plan.intent,
            time_window=plan.time_window,
            evidence=evidence,
            citations=deduplicate_citations(citations),
            warnings=warnings,
        )

    # ------------------------------------------------------------------
    # Private collection helpers
    # ------------------------------------------------------------------

    def _collect_quote(
        self,
        ticker: str,
        evidence: list[EvidenceItem],
        citations: list[Citation],
        warnings: list[str],
    ) -> None:
        try:
            quote = get_router().get_quote(ticker)
            cit = make_citation(
                "market",
                quote.get("source", "market"),
                ticker=ticker,
                title=f"{ticker} Current Quote",
            )
            citations.append(cit)
            price = quote.get("price")
            change_pct = quote.get("change_pct")
            summary = f"Price: {price}"
            if change_pct is not None:
                summary += f", Change: {change_pct:+.2f}%" if isinstance(change_pct, (int, float)) else f", Change: {change_pct}"
            evidence.append(
                EvidenceItem(
                    id=f"ev_quote_{ticker.lower()}",
                    source_type="market",
                    provider=quote.get("source", "market"),
                    ticker=ticker,
                    title=f"{ticker} Current Quote",
                    summary=summary,
                    data=quote,
                    citation_id=cit.id,
                    warnings=quote.get("warnings", []),
                )
            )
        except Exception as exc:
            logger.debug("quote collection failed for %s: %s", ticker, exc)
            warnings.append(f"quote_collection_failed: {type(exc).__name__}")

    def _collect_profile(
        self,
        ticker: str,
        evidence: list[EvidenceItem],
        citations: list[Citation],
        warnings: list[str],
    ) -> None:
        try:
            profile = get_router().get_profile(ticker)
            cit = make_citation(
                "profile",
                profile.get("source", "market"),
                ticker=ticker,
                title=f"{ticker} Company Profile",
            )
            citations.append(cit)
            evidence.append(
                EvidenceItem(
                    id=f"ev_profile_{ticker.lower()}",
                    source_type="profile",
                    provider=profile.get("source", "market"),
                    ticker=ticker,
                    title=f"{ticker} Company Profile",
                    summary=profile.get("summary") or f"{profile.get('name') or ticker} -- {profile.get('sector') or 'Unknown sector'}",
                    data=profile,
                    citation_id=cit.id,
                    warnings=profile.get("warnings", []),
                )
            )
        except Exception as exc:
            logger.debug("profile collection failed for %s: %s", ticker, exc)
            warnings.append(f"profile_collection_failed: {type(exc).__name__}")

    def _collect_news(
        self,
        ticker: str,
        evidence: list[EvidenceItem],
        citations: list[Citation],
        warnings: list[str],
        *,
        limit: int,
        company_name: str = "",
        question: str = "",
    ) -> None:
        try:
            items = get_router().get_news(ticker, limit=limit, company_name=company_name, question=question)
            for i, item in enumerate(items):
                raw_pub = item.get("published_at")
                pub_str = str(raw_pub) if raw_pub else None
                cit = make_citation(
                    "news",
                    item.get("source", "news"),
                    ticker=ticker,
                    title=item.get("title"),
                    url=item.get("url"),
                    published_at=pub_str,
                )
                citations.append(cit)
                evidence.append(
                    EvidenceItem(
                        id=f"ev_news_{ticker.lower()}_{i:02d}",
                        source_type="news",
                        provider=item.get("source", "news"),
                        ticker=ticker,
                        title=item.get("title", ""),
                        summary=item.get("summary") or item.get("snippet") or "",
                        data=item,
                        url=item.get("url"),
                        published_at=pub_str,
                        citation_id=cit.id,
                    )
                )
        except Exception as exc:
            logger.debug("news collection failed for %s: %s", ticker, exc)
            warnings.append(f"news_collection_failed: {type(exc).__name__}")

    def _collect_macro(
        self,
        evidence: list[EvidenceItem],
        citations: list[Citation],
        warnings: list[str],
        *,
        sector: str | None = None,
    ) -> None:
        try:
            macro = get_router().get_macro_context(sector=sector)
            provider = macro.get("source", "FRED")
            cit = make_citation("macro", provider, title="FRED Macro Indicators")
            citations.append(cit)
            fed_rate = macro.get("fed_funds_rate")
            cpi = macro.get("cpi_yoy")
            summary = f"Fed Funds: {fed_rate}%, CPI: {cpi}%"
            evidence.append(
                EvidenceItem(
                    id="ev_macro_fred",
                    source_type="macro",
                    provider=provider,
                    title="FRED Macro Indicators",
                    summary=summary,
                    data=macro,
                    citation_id=cit.id,
                    warnings=macro.get("warnings", []),
                )
            )
        except Exception as exc:
            logger.debug("macro collection failed: %s", exc)
            warnings.append(f"macro_collection_failed: {type(exc).__name__}")

    def _collect_fundamentals(
        self,
        ticker: str,
        evidence: list[EvidenceItem],
        citations: list[Citation],
        warnings: list[str],
    ) -> None:
        try:
            fund = get_router().get_fundamentals(ticker)
            cit = make_citation(
                "fundamentals",
                fund.get("source", "yfinance"),
                ticker=ticker,
                title=f"{ticker} Fundamentals",
            )
            citations.append(cit)
            pe = fund.get("pe_ratio")
            market_cap = fund.get("market_cap")
            summary = f"P/E: {pe}, Market Cap: {market_cap}"
            evidence.append(
                EvidenceItem(
                    id=f"ev_fundamentals_{ticker.lower()}",
                    source_type="fundamentals",
                    provider=fund.get("source", "yfinance"),
                    ticker=ticker,
                    title=f"{ticker} Fundamentals",
                    summary=summary,
                    data=fund,
                    citation_id=cit.id,
                    warnings=fund.get("warnings", []),
                )
            )
        except Exception as exc:
            logger.debug("fundamentals collection failed for %s: %s", ticker, exc)
            warnings.append(f"fundamentals_collection_failed: {type(exc).__name__}")

    def _collect_filings(
        self,
        ticker: str,
        evidence: list[EvidenceItem],
        citations: list[Citation],
        warnings: list[str],
    ) -> None:
        try:
            from tradingagents.providers.filings import get_recent_filings

            filings = get_recent_filings(ticker, limit=3)
            for i, filing in enumerate(filings):
                cit = make_citation(
                    "sec_filing",
                    filing.get("source", "SEC EDGAR"),
                    ticker=ticker,
                    title=filing.get("description"),
                    url=filing.get("url"),
                )
                citations.append(cit)
                evidence.append(
                    EvidenceItem(
                        id=f"ev_filing_{ticker.lower()}_{i:02d}",
                        source_type="sec_filing",
                        provider=filing.get("source", "SEC EDGAR"),
                        ticker=ticker,
                        title=filing.get("description", f"{ticker} SEC Filing"),
                        summary=f"{filing.get('form_type')} filed {filing.get('filed_at')}",
                        data=filing,
                        url=filing.get("url"),
                        citation_id=cit.id,
                        warnings=filing.get("warnings", []),
                    )
                )
        except Exception as exc:
            logger.debug("filings collection failed for %s: %s", ticker, exc)
            warnings.append(f"filings_collection_failed: {type(exc).__name__}")

    def _collect_sentiment(
        self,
        ticker: str,
        evidence: list[EvidenceItem],
        citations: list[Citation],
        warnings: list[str],
    ) -> None:
        try:
            from tradingagents.providers.sentiment import get_sentiment

            sent = get_sentiment(ticker)
            cit = make_citation(
                "sentiment",
                sent.get("source", "sentiment"),
                ticker=ticker,
                title=f"{ticker} Sentiment",
            )
            citations.append(cit)
            label = sent.get("sentiment_label", "unknown")
            evidence.append(
                EvidenceItem(
                    id=f"ev_sentiment_{ticker.lower()}",
                    source_type="sentiment",
                    provider=sent.get("source", "sentiment"),
                    ticker=ticker,
                    title=f"{ticker} Sentiment",
                    summary=f"Sentiment: {label}",
                    data=sent,
                    citation_id=cit.id,
                    warnings=sent.get("warnings", []),
                )
            )
        except Exception as exc:
            logger.debug("sentiment collection failed for %s: %s", ticker, exc)
            warnings.append(f"sentiment_collection_failed: {type(exc).__name__}")

    def _collect_insider_activity(
        self,
        ticker: str,
        evidence: list[EvidenceItem],
        citations: list[Citation],
        warnings: list[str],
    ) -> None:
        try:
            from tradingagents.providers.insider_institutional import get_insider_activity

            insider = get_insider_activity(ticker)
            cit = make_citation(
                "insider",
                insider.get("source", "SEC Form 4"),
                ticker=ticker,
                title=f"{ticker} Insider Activity",
            )
            citations.append(cit)
            txns = insider.get("transactions", [])
            evidence.append(
                EvidenceItem(
                    id=f"ev_insider_{ticker.lower()}",
                    source_type="insider",
                    provider=insider.get("source", "SEC Form 4"),
                    ticker=ticker,
                    title=f"{ticker} Insider Activity",
                    summary=f"{len(txns)} recent insider transaction(s)",
                    data=insider,
                    citation_id=cit.id,
                    warnings=insider.get("warnings", []),
                )
            )
        except Exception as exc:
            logger.debug("insider activity collection failed for %s: %s", ticker, exc)
            warnings.append(f"insider_collection_failed: {type(exc).__name__}")


def _sector_from_evidence(evidence: list[EvidenceItem]) -> str | None:
    for item in evidence:
        if item.source_type == "profile":
            sector = item.data.get("sector") or item.data.get("Sector")
            if isinstance(sector, str) and sector.strip():
                return sector
    return None
