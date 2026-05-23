"""SEC EDGAR provider adapter.

Resolves ticker to CIK, fetches company facts, and normalizes XBRL facts to
canonical financial fields.
"""

from __future__ import annotations

import logging
import os
import re
from typing import Any

from tradingagents.infra.cache.sqlite import get_default_cache
from tradingagents.infra.http import safe_get_json
from tradingagents.providers.filings import resolve_cik as _filings_resolve_cik

logger = logging.getLogger(__name__)

_SEC_COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"


def resolve_ticker_to_cik(ticker: str) -> str | None:
    """Resolve ticker to a zero-padded 10-digit CIK."""
    return _filings_resolve_cik(ticker)


def _sec_user_agent() -> str:
    return os.getenv("SEC_USER_AGENT", "IMPERIA personal research app contact@example.com")


def get_companyfacts(cik: str) -> dict[str, Any] | None:
    """Fetch companyfacts from SEC EDGAR. Caches results for 24h, failures for 10m."""
    from tradingagents.providers.demo.provider import is_demo_mode

    if is_demo_mode():
        return _get_demo_companyfacts(cik)

    cache = get_default_cache()
    # Check failure cache
    if cache.get("provider_failures", f"sec_companyfacts_{cik}"):
        logger.debug("SEC companyfacts fetch skipped due to cached failure for CIK %s", cik)
        return None

    # Check data cache
    cached = cache.get("sec_companyfacts", cik)
    if cached:
        return cached

    url = _SEC_COMPANYFACTS_URL.format(cik=cik)
    headers = {
        "User-Agent": _sec_user_agent(),
        "Accept-Encoding": "gzip, deflate",
        "Host": "data.sec.gov"
    }

    try:
        data = safe_get_json(url, headers=headers, source="sec_companyfacts", attempts=2)
        if data and isinstance(data, dict):
            # Cache success for 24 hours
            cache.set("sec_companyfacts", cik, data, ttl_seconds=24 * 3600)
            return data
        else:
            # Cache failure for 10 minutes
            cache.set("provider_failures", f"sec_companyfacts_{cik}", True, ttl_seconds=600)
            return None
    except Exception as exc:
        logger.warning("Failed to fetch SEC companyfacts for CIK %s: %s", cik, exc)
        cache.set("provider_failures", f"sec_companyfacts_{cik}", True, ttl_seconds=600)
        return None


def get_recent_filings(ticker: str, limit: int = 5) -> list[dict[str, Any]]:
    """Get recent filings (wraps existing filings provider)."""
    from tradingagents.providers.filings import get_recent_filings as _filings_get
    return _filings_get(ticker, limit=limit)


# Canonical Tag Mapping Priorities
CANONICAL_TAGS = {
    "revenue": [
        "Revenues",
        "SalesRevenueNet",
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
    ],
    "gross_profit": ["GrossProfit"],
    "operating_income": ["OperatingIncomeLoss"],
    "net_income": ["NetIncomeLoss", "ProfitLoss"],
    "eps": ["EarningsPerShareDiluted", "EarningsPerShareBasic"],
    "assets": ["Assets"],
    "current_assets": ["AssetsCurrent"],
    "liabilities": ["Liabilities"],
    "current_liabilities": ["LiabilitiesCurrent"],
    "cash_and_equivalents": [
        "CashAndCashEquivalentsAtCarryingValue",
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
    ],
    "total_debt": [
        "LongTermDebt",
        "LongTermDebtCurrent",
        "ShortTermBorrowings",
        "DebtCurrent",
        "LongTermDebtAndFinanceLeaseObligationsCurrent",
        "LongTermDebtAndFinanceLeaseObligationsNoncurrent",
    ],
    "shareholders_equity": [
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
    ],
    "operating_cash_flow": ["NetCashProvidedByUsedInOperatingActivities"],
    "capital_expenditure": ["PaymentsToAcquirePropertyPlantAndEquipment"],
}


def normalize_companyfacts_to_snapshot_fields(
    cik: str, companyfacts: dict[str, Any]
) -> dict[str, Any]:
    """Normalize SEC XBRL facts into canonical statement arrays and latest metrics."""
    facts = companyfacts.get("facts", {}).get("us-gaap", {})
    entity_name = companyfacts.get("entityName", "")

    # Group extracted facts: (period_type, fy, fp) -> {metric_name: value}
    # where period_type is "annual" or "quarterly"
    # fy is int, fp is str ("FY", "Q1", "Q2", "Q3", "Q4")
    periods_data: dict[tuple[str, int, str], dict[str, Any]] = {}
    periods_meta: dict[tuple[str, int, str], dict[str, Any]] = {}

    def parse_period(entry: dict[str, Any]) -> tuple[str, int, str] | None:
        fy_raw = entry.get("fy")
        fp_raw = entry.get("fp")
        frame_raw = entry.get("frame")

        fy = None
        fp = None

        if fy_raw is not None:
            try:
                fy = int(fy_raw)
            except (ValueError, TypeError):
                pass
        if fp_raw is not None:
            fp = str(fp_raw).upper()

        # Try to resolve from frame if missing
        if (fy is None or fp is None) and frame_raw:
            frame = str(frame_raw).upper()
            m_q = re.match(r"^CY(\d{4})Q(\d)$", frame)
            if m_q:
                fy = int(m_q.group(1))
                fp = f"Q{m_q.group(2)}"
            else:
                m_a = re.match(r"^CY(\d{4})$", frame)
                if m_a:
                    fy = int(m_a.group(1))
                    fp = "FY"

        # Try to resolve from start/end dates
        if (fy is None or fp is None) and entry.get("end"):
            end_str = entry["end"]
            try:
                from datetime import datetime
                end_dt = datetime.strptime(end_str, "%Y-%m-%d")
                fy = end_dt.year
                if entry.get("start"):
                    start_dt = datetime.strptime(entry["start"], "%Y-%m-%d")
                    delta_days = (end_dt - start_dt).days
                    if 330 <= delta_days <= 380:
                        fp = "FY"
                    elif 70 <= delta_days <= 115:
                        q = (start_dt.month - 1) // 3 + 1
                        fp = f"Q{q}"
                else:
                    # Point in time: default to FY or assume from month
                    fp = "FY"
            except Exception:
                pass

        if fy is None or not fp:
            return None

        period_type = "annual" if fp == "FY" else "quarterly"
        return period_type, fy, fp

    def entry_prio_key(entry: dict[str, Any], tag_idx: int) -> tuple[int, int, str]:
        # Sort key to find the best entry: lower is better
        # 1. tag priority index
        # 2. form priority (prefer 10-K or 10-Q)
        form = str(entry.get("form", "")).upper()
        form_prio = 0 if form in {"10-K", "10-Q"} else 1
        # 3. filed date descending (negate string for sorting, or use descending order in sort)
        filed = entry.get("filed", "")
        return (tag_idx, form_prio, filed)

    for metric_name, tag_list in CANONICAL_TAGS.items():
        # Collect candidate entries for this metric grouped by period key
        metric_candidates: dict[tuple[str, int, str], list[tuple[dict[str, Any], int]]] = {}

        for tag_idx, tag in enumerate(tag_list):
            tag_data = facts.get(tag, {})
            units = tag_data.get("units", {})
            # Look for USD, shares, or pure units
            unit_key = "USD"
            if metric_name in {"shares_outstanding"}:
                unit_key = "shares"
            elif metric_name in {"eps"}:
                unit_key = "USD/shares"
                if unit_key not in units:
                    unit_key = "USD"
            elif unit_key not in units:
                # Fallback to whatever is available
                keys = list(units.keys())
                if keys:
                    unit_key = keys[0]

            entries = units.get(unit_key, [])
            for entry in entries:
                key = parse_period(entry)
                if not key:
                    continue
                if key not in metric_candidates:
                    metric_candidates[key] = []
                metric_candidates[key].append((entry, tag_idx))

        # Select the best entry for each period
        for key, candidates in metric_candidates.items():
            # Sort candidates by prio key
            candidates.sort(key=lambda item: entry_prio_key(item[0], item[1]))
            best_entry = candidates[0][0]
            val = best_entry.get("val")

            if val is not None:
                if key not in periods_data:
                    periods_data[key] = {}
                    periods_meta[key] = {
                        "fiscal_year": key[1],
                        "fiscal_quarter": None if key[0] == "annual" else key[2],
                        "period": key[0],
                        "end_date": best_entry.get("end"),
                        "filed_date": best_entry.get("filed"),
                        "form": best_entry.get("form"),
                        "accn": best_entry.get("accn"),
                    }
                periods_data[key][metric_name] = val

    # Build annual & quarterly arrays
    annual_list: list[dict[str, Any]] = []
    quarterly_list: list[dict[str, Any]] = []

    for key, data in periods_data.items():
        meta = periods_meta[key]
        record = {**meta, **data}

        # Calculate Free Cash Flow
        op_cash = record.get("operating_cash_flow")
        capex = record.get("capital_expenditure")
        if op_cash is not None and capex is not None:
            record["free_cash_flow"] = op_cash - capex

        if key[0] == "annual":
            annual_list.append(record)
        else:
            quarterly_list.append(record)

    # Sort chronologically by fiscal year then fiscal quarter
    q_order = {"Q1": 1, "Q2": 2, "Q3": 3, "Q4": 4}
    annual_list.sort(key=lambda r: r["fiscal_year"])
    quarterly_list.sort(key=lambda r: (r["fiscal_year"], q_order.get(r["fiscal_quarter"], 0)))

    # Get latest records to construct latest_metrics
    latest_annual = annual_list[-1] if annual_list else {}
    latest_quarterly = quarterly_list[-1] if quarterly_list else {}

    # Prioritize quarterly for freshness, fall back to annual
    # For balance sheet items, quarterly is usually fresher.
    # For flow items, quarterly is 3-month, annual is 12-month.
    latest_metrics: dict[str, Any] = {}

    for metric_name in CANONICAL_TAGS.keys():
        # Prefer quarterly if present, otherwise annual
        record = latest_quarterly if metric_name in latest_quarterly else latest_annual
        val = record.get(metric_name)
        if val is None:
            record = latest_annual if metric_name in latest_annual else latest_quarterly
            val = record.get(metric_name)

        if val is not None:
            period_type = record["period"]
            fy = record["fiscal_year"]
            fq = record.get("fiscal_quarter")
            end_date = record.get("end_date")
            accn = record.get("accn")
            form = record.get("form")

            citation_id = f"cit_{cik}_sec_{form}_{fy}_{fq or 'FY'}"
            source_url = None
            if accn:
                # Reconstruct filing url
                from tradingagents.providers.filings import _filing_url
                try:
                    source_url = _filing_url(cik, accn)
                except Exception:
                    pass

            latest_metrics[metric_name] = {
                "value": val,
                "period": period_type,
                "fiscal_year": fy,
                "fiscal_quarter": fq,
                "provider": "SEC_EDGAR",
                "source_url": source_url,
                "citation_id": citation_id,
                "confidence": 1.0,
                "freshness": end_date,
                "reported_or_computed": "reported"
            }

    # Add calculated Free Cash Flow to latest_metrics
    op_cash_field = latest_metrics.get("operating_cash_flow")
    capex_field = latest_metrics.get("capital_expenditure")
    if op_cash_field and capex_field:
        # Match the period/year/quarter
        val = op_cash_field["value"] - capex_field["value"]
        latest_metrics["free_cash_flow"] = {
            "value": val,
            "period": op_cash_field["period"],
            "fiscal_year": op_cash_field["fiscal_year"],
            "fiscal_quarter": op_cash_field["fiscal_quarter"],
            "provider": "SEC_EDGAR",
            "source_url": op_cash_field["source_url"],
            "citation_id": op_cash_field["citation_id"],
            "confidence": 1.0,
            "freshness": op_cash_field["freshness"],
            "reported_or_computed": "computed"
        }

    return {
        "ticker": companyfacts.get("ticker", ""),
        "company_name": entity_name,
        "currency": "USD",  # SEC gaap facts are USD mostly
        "statements": {
            "income_statement": {
                "annual": [
                    {k: v for k, v in r.items() if k in {"fiscal_year", "fiscal_quarter", "period", "end_date", "revenue", "gross_profit", "operating_income", "net_income", "eps"}}
                    for r in annual_list
                ],
                "quarterly": [
                    {k: v for k, v in r.items() if k in {"fiscal_year", "fiscal_quarter", "period", "end_date", "revenue", "gross_profit", "operating_income", "net_income", "eps"}}
                    for r in quarterly_list
                ]
            },
            "balance_sheet": {
                "annual": [
                    {k: v for k, v in r.items() if k in {"fiscal_year", "fiscal_quarter", "period", "end_date", "assets", "current_assets", "liabilities", "current_liabilities", "cash_and_equivalents", "total_debt", "shareholders_equity"}}
                    for r in annual_list
                ],
                "quarterly": [
                    {k: v for k, v in r.items() if k in {"fiscal_year", "fiscal_quarter", "period", "end_date", "assets", "current_assets", "liabilities", "current_liabilities", "cash_and_equivalents", "total_debt", "shareholders_equity"}}
                    for r in quarterly_list
                ]
            },
            "cash_flow": {
                "annual": [
                    {k: v for k, v in r.items() if k in {"fiscal_year", "fiscal_quarter", "period", "end_date", "operating_cash_flow", "capital_expenditure", "free_cash_flow"}}
                    for r in annual_list
                ],
                "quarterly": [
                    {k: v for k, v in r.items() if k in {"fiscal_year", "fiscal_quarter", "period", "end_date", "operating_cash_flow", "capital_expenditure", "free_cash_flow"}}
                    for r in quarterly_list
                ]
            }
        },
        "latest_metrics": latest_metrics,
        "warnings": [],
    }


def _get_demo_companyfacts(cik: str) -> dict[str, Any]:
    """Provide realistic mock XBRL facts for demo universe tickers."""
    ticker = "AAPL"
    # Find matching ticker for this CIK
    from tradingagents.providers.filings import _TICKER_CIK_CACHE
    for t, c in _TICKER_CIK_CACHE.items():
        if c == cik:
            ticker = t
            break

    # Mock values based on ticker or default
    rev_base = 380_000_000_000 if ticker == "AAPL" else 200_000_000_000
    gp_base = rev_base * 0.45
    op_base = rev_base * 0.30
    ni_base = rev_base * 0.25
    asset_base = rev_base * 0.90
    liab_base = rev_base * 0.60

    facts_dict: dict[str, Any] = {}
    for tag in [
        "Revenues", "GrossProfit", "OperatingIncomeLoss", "NetIncomeLoss",
        "Assets", "AssetsCurrent", "Liabilities", "LiabilitiesCurrent",
        "CashAndCashEquivalentsAtCarryingValue", "LongTermDebt",
        "StockholdersEquity", "NetCashProvidedByUsedInOperatingActivities",
        "PaymentsToAcquirePropertyPlantAndEquipment"
    ]:
        val_multiplier = 1.0
        if tag == "GrossProfit":
            val_multiplier = 0.45
        elif tag in {"OperatingIncomeLoss"}:
            val_multiplier = 0.30
        elif tag in {"NetIncomeLoss"}:
            val_multiplier = 0.25
        elif tag == "Assets":
            val_multiplier = 0.90
        elif tag == "AssetsCurrent":
            val_multiplier = 0.40
        elif tag == "Liabilities":
            val_multiplier = 0.60
        elif tag == "LiabilitiesCurrent":
            val_multiplier = 0.30
        elif tag == "CashAndCashEquivalentsAtCarryingValue":
            val_multiplier = 0.15
        elif tag == "LongTermDebt":
            val_multiplier = 0.20
        elif tag == "StockholdersEquity":
            val_multiplier = 0.30
        elif tag == "NetCashProvidedByUsedInOperatingActivities":
            val_multiplier = 0.28
        elif tag == "PaymentsToAcquirePropertyPlantAndEquipment":
            val_multiplier = 0.03

        base_val = rev_base * val_multiplier

        usd_entries = []
        for fy in [2022, 2023, 2024]:
            # Annual
            usd_entries.append({
                "fy": fy,
                "fp": "FY",
                "form": "10-K",
                "val": base_val * (1 + (fy - 2022) * 0.06),
                "end": f"{fy}-09-30",
                "filed": f"{fy}-10-28",
                "accn": f"0000000000-{fy % 100:02d}-000001",
            })
            # Quarterly
            for q in [1, 2, 3]:
                usd_entries.append({
                    "fy": fy,
                    "fp": f"Q{q}",
                    "form": "10-Q",
                    "val": (base_val / 4) * (1 + (fy - 2022) * 0.06) * (1 + q * 0.02),
                    "end": f"{fy}-{q*3:02d}-30",
                    "filed": f"{fy}-{q*3:02d}-30",
                    "accn": f"0000000000-{fy % 100:02d}-00000{q+1}",
                })

        facts_dict[tag] = {
            "label": tag,
            "units": {
                "USD": usd_entries
            }
        }

    # Add EPS
    facts_dict["EarningsPerShareDiluted"] = {
        "label": "EarningsPerShareDiluted",
        "units": {
            "USD/shares": [
                {
                    "fy": fy,
                    "fp": "FY",
                    "form": "10-K",
                    "val": 6.16 * (1 + (fy - 2022) * 0.08),
                    "end": f"{fy}-09-30",
                    "filed": f"{fy}-10-28",
                    "accn": f"0000000000-{fy % 100:02d}-000001",
                }
                for fy in [2022, 2023, 2024]
            ]
        }
    }

    return {
        "ticker": ticker,
        "entityName": f"{ticker} Demo Corp",
        "facts": {
            "us-gaap": facts_dict
        }
    }
