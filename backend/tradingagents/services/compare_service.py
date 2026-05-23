"""CompareService -- side-by-side ticker comparison.

POST /api/compare

Returns structured comparison rows across business, valuation, growth,
margin, risk, and sentiment dimensions. Research-only. No buy/sell/hold.
"""

from __future__ import annotations

import logging
from typing import Any

from tradingagents.utils.formatting import (
    fmt_large_value,
    fmt_margin,
    fmt_pct,
    fmt_ratio,
)

logger = logging.getLogger(__name__)

# ─── Dimension helpers ────────────────────────────────────────────────────────
# Thin wrappers for backward compatibility with the compare row builder.
# All formatting logic now lives in tradingagents.utils.formatting.


def _fmt_currency(v: float | None) -> str:
    if v is None:
        return "N/A"
    return fmt_large_value(v)


def _fmt_pct(v: float | None) -> str:
    if v is None:
        return "N/A"
    return fmt_pct(v, signed=True)


def _fmt_x(v: float | None, decimals: int = 1) -> str:
    if v is None:
        return "N/A"
    return fmt_ratio(v, suffix="x")


def _fmt_ratio(v: float | None, decimals: int = 1) -> str:
    if v is None:
        return "N/A"
    return fmt_ratio(v, suffix="")


def _safe_pct(v: float | None) -> str:
    if v is None:
        return "N/A"
    return fmt_margin(v)


def _get_metric(fund: dict[str, Any], key: str, fallback_keys: list[str] | None = None) -> Any:
    latest_metrics = fund.get("latest_metrics") or {}
    if key in latest_metrics:
        val = latest_metrics[key]
        if isinstance(val, dict) and "value" in val:
            return val["value"]
        return val
    if fallback_keys:
        for fk in fallback_keys:
            if fk in latest_metrics:
                val = latest_metrics[fk]
                if isinstance(val, dict) and "value" in val:
                    return val["value"]
                return val
    if key in fund:
        return fund[key]
    if fallback_keys:
        for fk in fallback_keys:
            if fk in fund:
                return fund[fk]
    return None


class CompareService:
    """Returns structured side-by-side comparison for multiple tickers."""

    def compare(self, tickers: list[str], question: str = "") -> dict[str, Any]:
        """Compare tickers across key dimensions.

        Args:
            tickers: Ticker symbols (uppercased, max 5).
            question: Optional research question for context.

        Returns:
            Dict with tickers, summary, comparisons rows, citations,
            warnings, and not_investment_advice=True.
        """
        tickers = [t.upper() for t in tickers[:5]]
        ticker_data: dict[str, dict[str, Any]] = {}
        all_warnings: list[str] = []
        all_citations: list[dict[str, Any]] = []

        # Collect per-ticker data
        for ticker in tickers:
            entry: dict[str, Any] = {}
            try:
                from tradingagents.providers.market_data import get_quote, get_profile
                from tradingagents.providers.fundamentals import get_fundamentals
                from tradingagents.providers.news import get_news

                quote = get_quote(ticker)
                profile = get_profile(ticker)
                fund = get_fundamentals(ticker)
                news_data = get_news(ticker, limit=3)

                entry["name"] = profile.get("name") or ticker
                entry["sector"] = profile.get("sector") or "N/A"
                entry["industry"] = profile.get("industry") or "N/A"
                entry["price"] = quote.get("price")
                entry["change_pct"] = quote.get("change_pct")

                # Valuation
                entry["market_cap"] = _get_metric(fund, "market_cap", ["marketCap"])
                entry["pe_ratio"] = _get_metric(fund, "pe_ratio", ["trailingPE"])
                entry["pb_ratio"] = _get_metric(fund, "pb_ratio", ["priceToBook"])
                entry["ev_ebitda"] = _get_metric(fund, "ev_ebitda", ["enterpriseToEbitda"])
                entry["ps_ratio"] = _get_metric(fund, "ps_ratio", ["priceToSalesTrailing12Months"])
                entry["peg_ratio"] = _get_metric(fund, "peg_ratio", ["pegRatio"])

                # Growth / profitability
                entry["revenue_growth"] = _get_metric(fund, "revenue_growth", ["revenueGrowth"])
                entry["earnings_growth"] = _get_metric(fund, "earnings_growth", ["earningsGrowth"])
                entry["gross_margin"] = _get_metric(fund, "gross_margin", ["grossMargins"])
                entry["operating_margin"] = _get_metric(fund, "operating_margin", ["operatingMargins"])
                entry["profit_margin"] = _get_metric(fund, "profit_margin", ["profitMargins"])
                entry["roe"] = _get_metric(fund, "roe", ["returnOnEquity"])
                entry["roa"] = _get_metric(fund, "roa", ["returnOnAssets"])

                # Balance sheet
                entry["debt_to_equity"] = _get_metric(fund, "debt_to_equity", ["debtToEquity"])
                entry["current_ratio"] = _get_metric(fund, "current_ratio", ["currentRatio"])
                entry["eps"] = _get_metric(fund, "eps", ["trailingEps"])
                entry["beta"] = _get_metric(fund, "beta")

                # News headline for context
                news_items = news_data.get("news", [])
                entry["latest_headline"] = news_items[0].get("headline", "") if news_items else ""

                # Citations
                all_citations.append({
                    "id": f"cit_{ticker}_market",
                    "citation_id": f"cit_{ticker}_market",
                    "source_type": "market",
                    "provider": "yfinance",
                    "label": f"{ticker} market data",
                })
                all_citations.append({
                    "id": f"cit_{ticker}_fundamentals",
                    "citation_id": f"cit_{ticker}_fundamentals",
                    "source_type": "fundamentals",
                    "provider": "yfinance",
                    "label": f"{ticker} fundamentals",
                })

                # Warnings
                for w_src in (quote, fund):
                    all_warnings.extend(w_src.get("warnings", []))

            except Exception as exc:
                logger.debug("compare_failed ticker=%s error=%s", ticker, exc)
                all_warnings.append(f"{ticker}: data unavailable ({type(exc).__name__})")
                entry["error"] = type(exc).__name__

            ticker_data[ticker] = entry

        # Build comparison rows
        rows: list[dict[str, Any]] = []

        # Overview
        rows.append({
            "dimension": "Company",
            "values": {t: ticker_data[t].get("name", t) for t in tickers},
        })
        rows.append({
            "dimension": "Sector",
            "values": {t: ticker_data[t].get("sector", "N/A") for t in tickers},
        })
        rows.append({
            "dimension": "Price",
            "values": {
                t: (f"${ticker_data[t]['price']:.2f}" if ticker_data[t].get("price") else "N/A")
                for t in tickers
            },
        })

        # Valuation
        rows.append({
            "dimension": "Market cap",
            "values": {t: _fmt_currency(ticker_data[t].get("market_cap")) for t in tickers},
        })
        rows.append({
            "dimension": "P/E ratio",
            "values": {t: _fmt_ratio(ticker_data[t].get("pe_ratio")) for t in tickers},
        })
        rows.append({
            "dimension": "P/B ratio",
            "values": {t: _fmt_ratio(ticker_data[t].get("pb_ratio")) for t in tickers},
        })
        rows.append({
            "dimension": "EV/EBITDA",
            "values": {t: _fmt_ratio(ticker_data[t].get("ev_ebitda")) for t in tickers},
        })
        rows.append({
            "dimension": "P/S ratio",
            "values": {t: _fmt_ratio(ticker_data[t].get("ps_ratio")) for t in tickers},
        })

        # Growth
        rows.append({
            "dimension": "Revenue growth (YoY)",
            "values": {t: _fmt_pct(_pct_normalize(ticker_data[t].get("revenue_growth"))) for t in tickers},
        })
        rows.append({
            "dimension": "Earnings growth (YoY)",
            "values": {t: _fmt_pct(_pct_normalize(ticker_data[t].get("earnings_growth"))) for t in tickers},
        })
        rows.append({
            "dimension": "EPS",
            "values": {
                t: (f"${ticker_data[t]['eps']:.2f}" if ticker_data[t].get("eps") else "N/A")
                for t in tickers
            },
        })

        # Margins
        rows.append({
            "dimension": "Gross margin",
            "values": {t: _safe_pct(ticker_data[t].get("gross_margin")) for t in tickers},
        })
        rows.append({
            "dimension": "Operating margin",
            "values": {t: _safe_pct(ticker_data[t].get("operating_margin")) for t in tickers},
        })
        rows.append({
            "dimension": "Net margin",
            "values": {t: _safe_pct(ticker_data[t].get("profit_margin")) for t in tickers},
        })

        # Capital efficiency
        rows.append({
            "dimension": "ROE",
            "values": {t: _safe_pct(ticker_data[t].get("roe")) for t in tickers},
        })
        rows.append({
            "dimension": "ROA",
            "values": {t: _safe_pct(ticker_data[t].get("roa")) for t in tickers},
        })

        # Risk
        rows.append({
            "dimension": "Beta (volatility)",
            "values": {t: _fmt_ratio(ticker_data[t].get("beta")) for t in tickers},
        })
        rows.append({
            "dimension": "Debt/Equity",
            "values": {t: _fmt_ratio(ticker_data[t].get("debt_to_equity")) for t in tickers},
        })
        rows.append({
            "dimension": "Current ratio",
            "values": {t: _fmt_ratio(ticker_data[t].get("current_ratio")) for t in tickers},
        })

        # Context
        rows.append({
            "dimension": "Latest news",
            "values": {
                t: (ticker_data[t].get("latest_headline") or "N/A")[:120]
                for t in tickers
            },
        })

        # Summary -- neutral research language
        names_str = " and ".join(
            ticker_data[t].get("name", t) for t in tickers
        )
        q_note = f' Focus: {question}' if question else ""
        summary = (
            f"Research comparison of {names_str}."
            f"{q_note} "
            "Data covers valuation multiples, growth metrics, margins, and balance sheet ratios. "
            "All figures are for research purposes only and should be verified against primary sources. "
            "This comparison does not constitute investment advice or a recommendation to buy or sell any security."
        )

        return {
            "tickers": tickers,
            "question": question,
            "summary": summary,
            "comparisons": rows,
            "citations": all_citations,
            "warnings": all_warnings,
            "not_investment_advice": True,
        }


def _pct_normalize(v: float | None) -> float | None:
    """Normalize growth values: yfinance returns 0.15 for 15%; pass through."""
    if v is None:
        return None
    # yfinance convention: values like 0.15 mean 15%
    if abs(v) <= 5:
        return v * 100
    # Already percentage-scale
    return v
