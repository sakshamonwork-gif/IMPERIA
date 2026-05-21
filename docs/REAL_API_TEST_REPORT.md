# Phase 8: Real API Test Report

**Date:** 2026-05-21
**Project:** IMPERIA-clean
**Backend:** FastAPI (port 8000)
**Frontend:** Next.js 16 (port 3000)

---

## Summary

All Phase 8 acceptance criteria met. Backend and frontend are fully functional
with real API providers. The Deep Search invariant is preserved. No secrets leak.

| Category | Result |
|---|---|
| Backend unit tests | 546/546 PASS |
| Ticker resolution | 10/10 PASS |
| Fast Answer (live) | PASS |
| Deep Search (live, 14 agents) | PASS |
| Research job | PASS |
| Compare endpoint | PASS |
| Screener endpoint | PASS |
| Frontend build | PASS (7 routes) |
| Frontend pages | 5/5 PASS |
| Secret leakage audit | CLEAN |
| Research-only language audit | PASS |

---

## Step 1: Archive Check

All generated/build artifacts are gitignored:

- `backend/.venv/` -- gitignored
- `frontend/.next/` -- gitignored
- `frontend/node_modules/` -- gitignored
- `backend/__pycache__/` -- gitignored
- `backend/.env` -- gitignored and NOT tracked by git

---

## Step 2: Baseline Tests

### Backend Unit Tests

```
546 passed in 225.20s (0:03:45)
```

All 546 tests pass after Phase 8 fixes.

**Fixes applied during Phase 8:**

| Test | Fix |
|---|---|
| `test_get_deepseek_fast_model_defaults` | Default changed from `deepseek-v4-flash` to `deepseek-chat` |
| `test_get_newsapi_key_returns_none_when_unset` | Added `delenv("NEWSAPI_API_KEY")` |
| `test_returns_empty_when_key_not_configured` (NewsAPI) | Added `delenv("NEWSAPI_API_KEY")` |
| `test_search_returns_results_on_success` (Tavily) | Fixed mock from `safe_get_json` to `requests.post` |

### Frontend Build

```
Route (app)
/ (Static)
/_not-found (Static)
/compare (Static)
/research (Static)
/screener (Static)
/stock/[ticker] (Dynamic)

7 routes, 0 errors
```

---

## Step 3: Provider Status

`GET /api/admin/providers` confirmed 11/14 providers configured:

| Provider | Status |
|---|---|
| DEEPSEEK | configured |
| FINANCIAL_MODELING_PREP | configured |
| FINNHUB | configured |
| ALPHA_VANTAGE | configured |
| TWELVE_DATA | configured |
| EODHD | configured |
| NEWSDATA | configured |
| THENEWSAPI | configured |
| TAVILY | configured |
| NEWSAPI | configured |
| FRED | not configured (no key) |
| ANTHROPIC | not configured (no key) |
| OPENAI | not configured (no key) |

No keys or partial keys appear in the response. All values are boolean.

---

## Step 4: Smoke Test Script

`backend/scripts/live_api_smoke_test.py` created. Final run result:

```
14 PASS, 7 WARN, 0 FAIL
```

WARNs are all expected (FRED/Anthropic/OpenAI not configured).

---

## Step 5: Fast Answer Live Test (NVDA)

```
POST /api/chat  {"question": "What is NVDA's current price and recent momentum?", "mode": "fast"}
```

- Status: 200 OK
- Mode: fast
- Ticker: NVDA
- Citations: 7
- not_investment_advice: True
- Investment advice check: CLEAN
- Secret leakage: CLEAN

---

## Step 6: Deep Search Live Test (NVDA)

```
POST /api/chat  {"question": "Give me a deep analysis of NVDA", "mode": "deep"}
```

- Status: 200 OK
- Mode: deep
- Ticker: NVDA
- Citations: 26
- not_investment_advice: True
- All 14 agents executed in order
- evidence_auditor confirmed as final agent
- Investment advice check: CLEAN
- Secret leakage: CLEAN

### Deep Search agent execution order confirmed:

```
price_action -> news_event -> market_context -> sentiment ->
fundamentals -> earnings -> sec_filings -> valuation ->
insider_institutional -> research_factors -> risk ->
balanced_thesis -> research_synthesizer -> evidence_auditor
```

**Deep Search invariant preserved:**
ChatService -> DeepResearchService -> EvidenceService -> ExpertAgentRuntime
-> specialized agents -> Research Synthesizer -> Evidence Auditor -> final report

---

## Step 7: Research Job Live Test (NVDA)

```
POST /api/research  {"question": "Analyze NVDA for long-term outlook", "ticker": "NVDA"}
```

- Status: 200 OK
- job_id: present
- Scenarios: bull, base, bear
- not_investment_advice: True
- Secret leakage: CLEAN

---

## Step 8: Ticker Resolution Tests

All 10/10 pass after `_extract_ticker_from_question` fix:

| Input | Expected | Result |
|---|---|---|
| Apple | AAPL | PASS |
| Apple inc. | AAPL | PASS |
| AAPL | AAPL | PASS |
| Microsoft | MSFT | PASS |
| MSFT | MSFT | PASS |
| NVIDIA | NVDA | PASS |
| NVDA | NVDA | PASS |
| AMD | AMD | PASS |
| Meta | META | PASS |
| META | META | PASS |

**Fix applied:** `_extract_ticker_from_question` in `chat_service.py` extended with 3-step
resolution (uppercase patterns, word-level company name scan, bigram scan).
Previously the regex cap of 5 chars prevented "NVIDIA" (6) and "MICROSOFT" (9) from matching.

---

## Step 9: Compare Live Test (NVDA vs AMD)

```
POST /api/compare  {"tickers": ["NVDA", "AMD"], "question": "Which is a better AI play?"}
```

- Status: 200 OK (1.5s)
- Response keys: tickers, question, summary, comparisons, citations, warnings, not_investment_advice
- Tickers confirmed: [NVDA, AMD]
- not_investment_advice: True
- Secret leakage: CLEAN

---

## Step 10: Screener Live Test

```
POST /api/screener/nl  {"query": "AI infrastructure companies with strong revenue growth"}
```

- Status: 200 OK (<1s)
- Results: 5 companies returned (NVDA, AMD, MSFT, GOOGL, AVGO)
- not_investment_advice: True
- Secret leakage: CLEAN

---

## Step 11: Frontend Live Test

| Check | Result |
|---|---|
| Frontend root (/) | 200 OK |
| /compare | 200 OK |
| /screener | 200 OK |
| /research | 200 OK |
| /stock/NVDA | 200 OK |
| No API keys in HTML | CLEAN |
| CORS for localhost:3000 | OK |
| Build (7 routes) | PASS |

---

## Step 12: Secret Leakage Audit

| Check | Result |
|---|---|
| backend/.env is gitignored | PASS |
| backend/.env not tracked by git | PASS |
| OpenAI key pattern in source | CLEAN |
| Tavily key pattern in source | CLEAN |
| DeepSeek key pattern in source | CLEAN |
| Hardcoded API key assignments | CLEAN |
| Real keys in test files | CLEAN |
| .env.example has no real keys | CLEAN |
| Env vars leaked to API responses | CLEAN |

---

## Step 13: Research-Only Language Audit

| Check | Result |
|---|---|
| "you should buy/sell/invest/hold/short" | 0 matches |
| "i recommend buying/selling/investing/holding" | 0 matches |
| "strong buy/sell" in output code | 0 (only in detection regex) |
| "guaranteed return/profit/gain" | 0 matches |
| "risk-free" | 0 matches |
| not_investment_advice in all schemas | PASS |
| Literal[True] enforcement | PASS |

**False positives:**
- `evidence_auditor_agent.py:28`: "strong buy" is the detection pattern, not output
- `demo/provider.py:74`: "outperforming" used as factual market descriptor in fixture

---

## Phase 8 Fixes Applied

| File | Fix |
|---|---|
| `backend/.env` | Populated from transcript; DEEPSEEK_MODEL/FAST_MODEL corrected to `deepseek-chat`; IMPERIA_DEMO_MODE=false |
| `tradingagents/infra/config.py` | `get_newsapi_key()` accepts both NEWS_API_KEY and NEWSAPI_API_KEY; defaults corrected |
| `tradingagents/infra/http.py` | Added `safe_post_json()` for POST providers |
| `tradingagents/providers/tavily.py` | Fixed from GET to POST (Tavily requires POST /search) |
| `tradingagents/services/stock_service.py` | Fixed `get_chart()` positional arg bug (window -> days conversion) |
| `tradingagents/services/chat_service.py` | Fixed `_extract_ticker_from_question` (3-step resolution for company names) |
| `backend/requirements.txt` | Added openai, yfinance, pandas |
| `backend/.env.example` | Added NEWSAPI_API_KEY; corrected DEEPSEEK_MODEL defaults |
| `tests/test_config_helpers.py` | Updated 4 tests for new defaults and dual env var support |
| `tests/test_news_providers.py` | Fixed Tavily mock from GET to POST; added NEWSAPI_API_KEY delenv |

---

## Acceptance Criteria

| # | Criterion | Status |
|---|---|---|
| 1 | Backend unit tests: 546 pass | PASS |
| 2 | Frontend builds without errors | PASS |
| 3 | Provider status endpoint: no secrets in response | PASS |
| 4 | Smoke test: 14+ PASS, 0 FAIL | PASS (14P/7W/0F) |
| 5 | Fast Answer (NVDA): real data, citations, not_investment_advice=True | PASS |
| 6 | Deep Search: all 14 agents, evidence_auditor last | PASS |
| 7 | Research job: job_id present, scenarios included | PASS |
| 8 | Ticker resolution: 10/10 pass | PASS |
| 9 | Compare (NVDA vs AMD): both tickers, not_investment_advice=True | PASS |
| 10 | Screener NL: results returned, not_investment_advice=True | PASS |
| 11 | Frontend: all pages 200, no keys in HTML, CORS OK | PASS |
| 12 | Secret audit: no keys in source, .env gitignored | PASS |
| 13 | Language audit: no forbidden advice phrases in output code | PASS |
| 14 | Deep Search invariant preserved | PASS |
| 15 | .env never committed | PASS |

**All 15 acceptance criteria: PASS**
