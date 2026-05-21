"""IMPERIA Live API Smoke Test

Tests all real data providers and core services against live APIs.
Safe output only -- no API keys, no raw secrets, no full raw responses.

Usage:
    cd backend
    uv run python scripts/live_api_smoke_test.py
"""

from __future__ import annotations

import os
import sys
import time
import textwrap
from typing import Any

# Load .env before anything else
from dotenv import load_dotenv
load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PRIMARY_TICKER = "NVDA"
SECONDARY_TICKERS = ["AAPL", "MSFT", "AMD", "META"]

PASS = "PASS"
WARN = "WARN"
FAIL = "FAIL"

results: list[dict[str, Any]] = []


def _record(name: str, status: str, notes: str = "") -> None:
    results.append({"name": name, "status": status, "notes": notes})
    icon = {"PASS": "✅", "WARN": "⚠️ ", "FAIL": "❌"}[status]
    line = f"  {icon} [{status}] {name}"
    if notes:
        line += f" -- {notes[:120]}"
    print(line)


def _safe_summary(data: Any, max_keys: int = 6) -> str:
    """Return a safe, truncated summary of a dict without printing secrets."""
    if data is None:
        return "None"
    if isinstance(data, list):
        return f"list[{len(data)}]"
    if isinstance(data, dict):
        safe_keys = ["ticker", "price", "source", "name", "sector", "warnings",
                     "sentiment_label", "summary", "count", "fed_funds_rate",
                     "status", "not_investment_advice"]
        parts = []
        for k in safe_keys[:max_keys]:
            if k in data:
                v = data[k]
                if isinstance(v, (str, int, float, bool)):
                    parts.append(f"{k}={v!r}")
                elif isinstance(v, list):
                    parts.append(f"{k}=[{len(v)}]")
        return "{" + ", ".join(parts) + "}"
    return str(data)[:80]


# ─── Section 1: Provider Status ───────────────────────────────────────────────

print("\n" + "="*60)
print("SECTION 1: Provider Status")
print("="*60)

try:
    from tradingagents.providers.router import get_router
    router = get_router()
    status_list = router.provider_status()
    configured = [p for p in status_list if p["configured"]]
    unconfigured = [p for p in status_list if not p["configured"]]
    _record("provider_status_endpoint", PASS,
            f"{len(configured)} configured, {len(unconfigured)} unconfigured")
    for p in unconfigured:
        _record(f"provider_missing:{p['name']}", WARN,
                f"not configured -- {p['purpose']}")
except Exception as exc:
    _record("provider_status_endpoint", FAIL, str(exc))


# ─── Section 2: Quote ─────────────────────────────────────────────────────────

print("\n" + "="*60)
print("SECTION 2: Quote")
print("="*60)

try:
    quote = router.get_quote(PRIMARY_TICKER)
    price = quote.get("price")
    source = quote.get("source", "unknown")
    if price and float(price) > 0:
        _record(f"quote:{PRIMARY_TICKER}", PASS,
                f"price=${price:.2f}, source={source}")
    else:
        _record(f"quote:{PRIMARY_TICKER}", WARN,
                f"price missing, source={source}, warnings={quote.get('warnings', [])}")
except Exception as exc:
    _record(f"quote:{PRIMARY_TICKER}", FAIL, str(exc))

for ticker in SECONDARY_TICKERS[:2]:
    try:
        q = router.get_quote(ticker)
        p = q.get("price")
        _record(f"quote:{ticker}", PASS if p else WARN,
                f"price=${p:.2f}" if p else "price missing")
    except Exception as exc:
        _record(f"quote:{ticker}", FAIL, str(exc))


# ─── Section 3: Intraday Chart ────────────────────────────────────────────────

print("\n" + "="*60)
print("SECTION 3: Intraday Chart")
print("="*60)

try:
    from tradingagents.services.stock_service import StockService
    svc = StockService()
    chart = svc.get_chart(PRIMARY_TICKER, window="1d")
    # Chart data lives at chart["chart"]["data"]["rows"]
    chart_inner = chart.get("chart", {}) or {}
    chart_data = chart_inner.get("data", {}) or {}
    points = chart_data.get("rows", []) if isinstance(chart_data, dict) else chart_data
    if isinstance(points, list) and len(points) > 0:
        _record(f"intraday_chart:{PRIMARY_TICKER}", PASS,
                f"{len(points)} data points")
    else:
        _record(f"intraday_chart:{PRIMARY_TICKER}", WARN,
                f"0 data points, warnings={chart.get('warnings', [])}")
except Exception as exc:
    _record(f"intraday_chart:{PRIMARY_TICKER}", WARN, f"{type(exc).__name__}: {exc}")


# ─── Section 4: Historical Chart ──────────────────────────────────────────────

print("\n" + "="*60)
print("SECTION 4: Historical Chart")
print("="*60)

try:
    chart_3m = svc.get_chart(PRIMARY_TICKER, window="3m")
    chart_3m_inner = chart_3m.get("chart", {}) or {}
    chart_3m_data = chart_3m_inner.get("data", {}) or {}
    points_3m = chart_3m_data.get("rows", []) if isinstance(chart_3m_data, dict) else chart_3m_data
    if isinstance(points_3m, list) and len(points_3m) > 0:
        _record(f"historical_chart:{PRIMARY_TICKER}:3m", PASS,
                f"{len(points_3m)} data points")
    else:
        _record(f"historical_chart:{PRIMARY_TICKER}:3m", WARN,
                f"0 data points, warnings={chart_3m.get('warnings', [])}")
except Exception as exc:
    _record(f"historical_chart:{PRIMARY_TICKER}:3m", WARN, f"{type(exc).__name__}: {exc}")


# ─── Section 5: Company Profile ───────────────────────────────────────────────

print("\n" + "="*60)
print("SECTION 5: Company Profile")
print("="*60)

try:
    profile = router.get_profile(PRIMARY_TICKER)
    name = profile.get("name")
    sector = profile.get("sector")
    source = profile.get("source", "unknown")
    if name:
        _record(f"profile:{PRIMARY_TICKER}", PASS,
                f"name={name!r}, sector={sector!r}, source={source}")
    else:
        _record(f"profile:{PRIMARY_TICKER}", WARN, "name missing")
except Exception as exc:
    _record(f"profile:{PRIMARY_TICKER}", FAIL, str(exc))


# ─── Section 6: Fundamentals ──────────────────────────────────────────────────

print("\n" + "="*60)
print("SECTION 6: Fundamentals")
print("="*60)

try:
    fund = router.get_fundamentals(PRIMARY_TICKER)
    pe = fund.get("pe_ratio") or fund.get("trailingPE")
    source = fund.get("source", "unknown")
    if fund and not fund.get("error"):
        _record(f"fundamentals:{PRIMARY_TICKER}", PASS,
                f"pe={pe}, source={source}")
    else:
        _record(f"fundamentals:{PRIMARY_TICKER}", WARN,
                f"data sparse, source={source}")
except Exception as exc:
    _record(f"fundamentals:{PRIMARY_TICKER}", FAIL, str(exc))


# ─── Section 7: News ──────────────────────────────────────────────────────────

print("\n" + "="*60)
print("SECTION 7: News")
print("="*60)

try:
    news = router.get_news(PRIMARY_TICKER, limit=5)
    if isinstance(news, list) and len(news) > 0:
        sources = list({a.get("provider", a.get("source", "unknown")) for a in news})
        _record(f"news:{PRIMARY_TICKER}", PASS,
                f"{len(news)} articles from {sources}")
        # Verify no secret values in news items
        for article in news:
            raw = str(article)
            if "API_KEY" in raw or "apikey" in raw.lower():
                _record("news_secret_check", WARN, "API key string in news article")
                break
        else:
            _record("news_secret_check", PASS, "no API keys in news output")
    else:
        _record(f"news:{PRIMARY_TICKER}", WARN, "0 articles returned")
except Exception as exc:
    _record(f"news:{PRIMARY_TICKER}", FAIL, str(exc))


# ─── Section 8: Macro / FRED ──────────────────────────────────────────────────

print("\n" + "="*60)
print("SECTION 8: Macro / FRED")
print("="*60)

try:
    macro = router.get_macro_context()
    source = macro.get("source", "unknown")
    fed_rate = macro.get("fed_funds_rate")
    warnings = macro.get("warnings", [])
    if warnings:
        _record("macro_fred", WARN, f"source={source}, warnings={warnings[:2]}")
    elif fed_rate is not None:
        _record("macro_fred", PASS,
                f"fed_funds_rate={fed_rate}, source={source}")
    else:
        _record("macro_fred", WARN, f"indicators empty, source={source}")
except Exception as exc:
    _record("macro_fred", FAIL, str(exc))

# Yield curve
try:
    from tradingagents.providers.macro import get_yield_curve
    yc = get_yield_curve()
    if yc.get("warnings"):
        _record("yield_curve", WARN, f"warnings={yc['warnings'][:1]}")
    else:
        _record("yield_curve", PASS,
                f"2Y={yc.get('two_year')}, 10Y={yc.get('ten_year')}, inverted={yc.get('inverted')}")
except Exception as exc:
    _record("yield_curve", WARN, f"{type(exc).__name__}: {exc}")


# ─── Section 9: Tavily Web Search ─────────────────────────────────────────────

print("\n" + "="*60)
print("SECTION 9: Tavily Web Search")
print("="*60)

try:
    web_results = router.search_web(f"{PRIMARY_TICKER} stock news today", max_results=3)
    if isinstance(web_results, list) and len(web_results) > 0:
        _record("tavily_search", PASS, f"{len(web_results)} results")
    else:
        _record("tavily_search", WARN, "0 results (key missing or rate limited)")
except Exception as exc:
    _record("tavily_search", WARN, f"{type(exc).__name__}: {exc}")


# ─── Section 10: DeepSeek LLM ─────────────────────────────────────────────────

print("\n" + "="*60)
print("SECTION 10: DeepSeek LLM")
print("="*60)

try:
    from tradingagents.infra.llm.llm_client import get_llm_client
    client = get_llm_client()
    provider = client.provider
    model = client.model
    response = client.complete(
        'Return exactly one sentence: "LLM provider is reachable."',
        max_tokens=30
    )
    if response and "reachable" in response.lower():
        _record("llm_deepseek", PASS,
                f"provider={provider}, model={model}, response confirmed")
    elif response:
        _record("llm_deepseek", WARN,
                f"provider={provider}, model={model}, response received (content differs)")
    else:
        _record("llm_deepseek", WARN,
                f"provider={provider}, model={model}, empty response")
    # Verify no API key in response
    if client._api_key and len(client._api_key) > 4:
        prefix = client._api_key[:3]
        if prefix in response:
            _record("llm_secret_check", FAIL, "API key prefix in LLM response")
        else:
            _record("llm_secret_check", PASS, "no key prefix in LLM response")
except RuntimeError as exc:
    _record("llm_deepseek", WARN, f"no LLM provider configured: {exc}")
except Exception as exc:
    _record("llm_deepseek", FAIL, f"{type(exc).__name__}: {str(exc)[:80]}")


# ─── Section 11: EvidenceService Fast Evidence ────────────────────────────────

print("\n" + "="*60)
print("SECTION 11: EvidenceService Fast Evidence")
print("="*60)

try:
    from tradingagents.services.evidence_service import EvidenceService
    from tradingagents.core.query.query_plan import QueryPlan

    ev_svc = EvidenceService()
    plan = QueryPlan(
        ticker=PRIMARY_TICKER,
        company_name="NVIDIA Corporation",
        question="Why is NVDA moving today?",
        intent="price_movement",
        time_window="1d",
    )
    bundle = ev_svc.build_fast_evidence(plan)
    ev_count = len(bundle.evidence)
    cit_count = len(bundle.citations)
    warn_count = len(bundle.warnings)
    source_types = list({e.source_type for e in bundle.evidence})
    if ev_count > 0:
        _record("fast_evidence", PASS,
                f"{ev_count} items, {cit_count} citations, sources={source_types}")
    else:
        _record("fast_evidence", WARN,
                f"0 evidence items, warnings={bundle.warnings[:2]}")
    _record("fast_evidence_warnings", PASS if warn_count == 0 else WARN,
            f"{warn_count} warnings")
except Exception as exc:
    _record("fast_evidence", FAIL, f"{type(exc).__name__}: {str(exc)[:80]}")


# ─── Section 12: EvidenceService Deep Evidence ────────────────────────────────

print("\n" + "="*60)
print("SECTION 12: EvidenceService Deep Evidence")
print("="*60)

try:
    bundle_deep = ev_svc.build_deep_evidence(plan)
    ev_count = len(bundle_deep.evidence)
    cit_count = len(bundle_deep.citations)
    source_types = list({e.source_type for e in bundle_deep.evidence})
    if ev_count > 0:
        _record("deep_evidence", PASS,
                f"{ev_count} items, {cit_count} citations, sources={source_types}")
    else:
        _record("deep_evidence", WARN,
                f"0 evidence items, warnings={bundle_deep.warnings[:2]}")
except Exception as exc:
    _record("deep_evidence", FAIL, f"{type(exc).__name__}: {str(exc)[:80]}")


# ─── Final Summary ────────────────────────────────────────────────────────────

print("\n" + "="*60)
print("SMOKE TEST SUMMARY")
print("="*60)

total = len(results)
passes = sum(1 for r in results if r["status"] == PASS)
warns = sum(1 for r in results if r["status"] == WARN)
fails = sum(1 for r in results if r["status"] == FAIL)

print(f"  Total checks : {total}")
print(f"  ✅ PASS      : {passes}")
print(f"  ⚠️  WARN      : {warns}")
print(f"  ❌ FAIL      : {fails}")

if fails > 0:
    print("\nFAILURES:")
    for r in results:
        if r["status"] == FAIL:
            print(f"  - {r['name']}: {r['notes']}")

if warns > 0:
    print("\nWARNINGS:")
    for r in results:
        if r["status"] == WARN:
            print(f"  - {r['name']}: {r['notes'][:80]}")

print()
if fails == 0:
    print("✅ Smoke test PASSED (no failures)")
else:
    print("❌ Smoke test FAILED -- see failures above")
    sys.exit(1)
