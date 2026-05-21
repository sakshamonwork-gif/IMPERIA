"""CompareService -- side-by-side ticker comparison.

POST /api/compare

Returns structured comparison rows across business, valuation, growth,
margin, risk, and sentiment dimensions. Research-only. No buy/sell/hold.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# ─── Dimension helpers ────────────────────────────────────────────────────────

def _fmt_currency(v: float | None) -> str:
    if v is None:
        return "N/A"
    if v >= 1e12:
        return f"${v/1e12:.2f}T"
    if v >= 1e9:
        return f"${v/1e9:.2f}B"
    if v >= 1e6:
        return f"${v/1e6:.2f}M"
    return f"${v:,.0f}"


def _fmt_pct(v: float | None) -> str:
    if v is None:
        return "N/A"
    sign = "+" if v >= 0 else ""
    return f"{sign}{v:.1f}%"


def _fmt_x(v: float | None, decimals: int = 1) -> str:
    if v is None:
        return "N/A"
    return f"{v:.{decimals}f}x"


def _fmt_ratio(v: float | None, decimals: int = 1) -> str:
    if v is None:
        return "N/A"
    return f"{v:.{decimals}f}"


def _safe_pct(v: float | None) -> str:
    if v is None:
        return "N/A"
    return f"{v * 100:.1f}%"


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
                entry["market_cap"] = fund.get("market_cap") or fund.get("marketCap")
                entry["pe_ratio"] = fund.get("pe_ratio") or fund.get("trailingPE")
                entry["pb_ratio"] = fund.get("pb_ratio") or fund.get("priceToBook")
                entry["ev_ebitda"] = fund.get("ev_ebitda") or fund.get("enterpriseToEbitda")
                entry["ps_ratio"] = fund.get("ps_ratio") or fund.get("priceToSalesTrailing12Months")
                entry["peg_ratio"] = fund.get("peg_ratio") or fund.get("pegRatio")

                # Growth / profitability
                entry["revenue_growth"] = (
                    fund.get("revenue_growth") or fund.get("revenueGrowth")
                )
                entry["earnings_growth"] = (
                    fund.get("earnings_growth") or fund.get("earningsGrowth")
                )
                entry["gross_margin"] = (
                    fund.get("gross_margin") or fund.get("grossMargins")
                )
                entry["operating_margin"] = (
                    fund.get("operating_margin") or fund.get("operatingMargins")
                )
                entry["profit_margin"] = (
                    fund.get("profit_margin") or fund.get("profitMargins")
                )
                entry["roe"] = fund.get("roe") or fund.get("returnOnEquity")
                entry["roa"] = fund.get("roa") or fund.get("returnOnAssets")

                # Balance sheet
                entry["debt_to_equity"] = (
                    fund.get("debt_to_equity") or fund.get("debtToEquity")
                )
                entry["current_ratio"] = (
                    fund.get("current_ratio") or fund.get("currentRatio")
                )
                entry["eps"] = fund.get("eps") or fund.get("trailingEps")
                entry["beta"] = fund.get("beta")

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
