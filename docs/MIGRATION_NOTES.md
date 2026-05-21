# IMPERIA-clean Migration Notes

## Source Project

Inspected: `/Users/imperia/IMPERIA-main/`

The source project is the reference. It is not modified. IMPERIA-clean is the clean
rewrite from that reference.

---

## New Clean Folder

`/Users/imperia/IMPERIA-clean/`

---

## Modules Planned for Migration (Phase 2+)

### Specialized Agents (14 total)

Source: `tradingagents/core/agents/impl/`
Target: `backend/tradingagents/core/agents/impl/`

| Agent file | Friendly user-facing name |
|---|---|
| `news_event.py` | News Agent |
| `price_action.py` | Price Action Agent |
| `fundamentals.py` | Fundamentals Agent |
| `valuation.py` | Valuation Agent |
| `sec_filings.py` | Filings Agent |
| `earnings.py` | Earnings Agent |
| `market_context.py` | Macro & Market Agent |
| `sentiment.py` | Sentiment Agent |
| `risk.py` | Risk Agent |
| `balanced_thesis.py` | Scenario Agent |
| `insider_activity.py` | Insider & Institutional Agent |
| `research_factors.py` | Research Factors Agent |
| `synthesizer.py` | Final Report Agent |
| `evidence_auditor.py` | Evidence Auditor |

### ExpertAgentRuntime

Source: `tradingagents/core/research/runtime.py`
Target: `backend/tradingagents/core/research/runtime.py`

### Providers

Source: `tradingagents/providers/`
Target: `backend/tradingagents/providers/`

| Provider group | Source path |
|---|---|
| Market (yfinance, alpha_vantage, fallbacks) | `providers/market/` |
| News aggregator | `providers/news/` |
| SEC EDGAR, Form 4, 13F | `providers/filings/` |
| Metrics, earnings, holders, consensus, peers | `providers/financials/` |
| FRED macro | `providers/macro/` |
| Polymarket sentiment | `providers/sentiment/` |
| Demo mode provider | `providers/demo/` |

### Infrastructure

Source: `tradingagents/infra/`
Target: `backend/tradingagents/infra/`

- `infra/cache/sqlite.py` -- SQLite cache (primary)
- `infra/cache/redis.py` -- Redis cache (optional)
- `infra/db/usage.py` -- Agent run records
- `infra/db/watchlist.py` -- Watchlist persistence
- `infra/llm/llm_client.py` -- Provider-neutral LLM resolution
- `infra/http.py` -- Safe HTTP helpers

### Services

- `services/chat_service.py` -- ChatService (fast vs. deep routing)
- `services/research_service.py` -- ResearchService (portfolio path stripped)
- `services/chart_service.py` -- Chart payload helpers

### Frontend

Source: `frontend/` (Next.js, already structured)
Target: `frontend/` in IMPERIA-clean

All existing Next.js components migrate as-is. Portfolio-related pages are skipped.

---

## Modules Intentionally Left Behind

| Source path | Reason |
|---|---|
| `app.py` + `pages/` | Streamlit dashboard -- not production |
| `lib/` | Streamlit helper library |
| `tradingagents/agents/` | LangGraph portfolio manager, trader, bear/bull researchers |
| `tradingagents/graph/` | TradingAgentsGraph (LangGraph portfolio) |
| `tradingagents/dataflows/` | Old provider duplicates, superseded by `providers/` |
| `tradingagents/expert_agents/agents/` | Duplicate of `core/agents/impl/` |
| `tradingagents/engine/` | Older orchestration, superseded by `core/` |
| `tradingagents/llm_clients/` | Older LLM layer, superseded by `infra/llm/` |
| `tradingagents/cache/` | Older cache, superseded by `infra/cache/` |
| `tradingagents/persistence/` | Older DB, superseded by `infra/db/` |
| `tradingagents/workers/` | Shim re-export only |
| `tradingagents/api/routes/portfolio.py` | Portfolio MVP -- out of scope |
| `tradingagents/infra/db/portfolio.py` | Portfolio DB -- out of scope |
| Local `.db` files | Runtime artifacts -- never committed |
| `.env` | Contains real secrets -- never committed |

---

## Secret Handling Rules

1. `.env` is excluded from git via `.gitignore`.
2. `.env.example` contains only empty variable names.
3. No secret values are printed, logged, or committed.
4. No hard-coded API keys appear anywhere in the codebase.
5. Environment variables are read at runtime via `os.getenv()` only.
6. Tests do not require live API keys to pass.

---

## Deep Search Invariant

Deep Search must ALWAYS follow this pipeline:

```
user question
  -> ticker resolver
  -> query router
  -> evidence collection
  -> evidence bundle
  -> specialized agents (14 agents)
  -> thesis / scenario layer
  -> research synthesizer agent (Final Report Agent)
  -> evidence and data quality auditor (Evidence Auditor)
  -> final cited user-facing report
```

Deep Search must NEVER be:

```
user question -> generic LLM call -> answer
```

This invariant is enforced by the architecture:
- `ChatService._deep()` delegates to `DeepResearchService`
- `DeepResearchService` delegates to `ExpertAgentRuntime`
- `ExpertAgentRuntime` runs all specialized agents before synthesis

---

## Phase 1 Status

Phase 1 is complete.

Created:
- Project skeleton (all directories and `__init__.py` files)
- `.gitignore`, `.env.example`, `README.md`
- `backend/tradingagents/schemas/research.py` -- all response schemas
- `backend/tradingagents/utils/safety.py` -- advice language detection and sanitization
- `backend/tradingagents/services/ticker_resolver_service.py` -- ticker/company resolver
- `backend/api.py` -- health endpoint
- `backend/tests/` -- 4 test files, 126 tests passing

---

## Phase 2 Status

Phase 2 is complete.

### Infrastructure

- `backend/tradingagents/infra/config.py` -- safe env var access (never raises on missing keys)
- `backend/tradingagents/infra/http.py` -- HTTP helpers with retries and sanitized logging
- `backend/tradingagents/infra/cache/sqlite.py` -- thread-safe SQLite cache with TTL and stale-read fallback

### Provider Layer

- `backend/tradingagents/providers/base.py` -- DataProvider protocol
- `backend/tradingagents/providers/demo/provider.py` -- deterministic demo fixtures (IMPERIA_DEMO_MODE)
- `backend/tradingagents/providers/market/fallbacks.py` -- Finnhub and Alpha Vantage fallbacks (keys optional)
- `backend/tradingagents/providers/market_data.py` -- quote, profile, price history (yfinance + fallbacks + demo)
- `backend/tradingagents/providers/news.py` -- news items (yfinance + demo)
- `backend/tradingagents/providers/macro.py` -- FRED macro indicators (graceful if FRED_API_KEY unset)
- `backend/tradingagents/providers/fundamentals.py` -- financial metrics (yfinance + demo)
- `backend/tradingagents/providers/filings.py` -- SEC filings stub (demo + scaffold for Phase 3)
- `backend/tradingagents/providers/earnings.py` -- earnings history stub (demo + scaffold for Phase 3)
- `backend/tradingagents/providers/sentiment.py` -- sentiment signals stub (demo + scaffold for Phase 3)
- `backend/tradingagents/providers/insider_institutional.py` -- Form 4 / 13-F stub (demo + scaffold for Phase 3)

### Evidence Layer

- `backend/tradingagents/core/query/query_plan.py` -- QueryPlan model (mode, intent, ticker, question, time_window)
- `backend/tradingagents/services/evidence_service.py` -- EvidenceService with build_fast_evidence() and build_deep_evidence()
- `backend/tradingagents/utils/citations.py` -- make_citation, deduplicate_citations, attach_citation_to_evidence, validate_citation_ids
- `backend/tradingagents/services/chart_payloads.py` -- JSON-safe chart payload builders

### Tests

- `backend/tests/test_citations.py` -- 27 tests
- `backend/tests/test_chart_payloads.py` -- 24 tests
- `backend/tests/test_evidence_service.py` -- 20 tests (all run in demo mode)
- `backend/tests/test_provider_safety.py` -- 37 tests (no live API calls required)

Total: 234 tests passing (all Phase 1 + Phase 2 tests pass)

### Schema fixes made in Phase 2

- `EvidenceItem.ticker: str = ""` -- made optional (required by macro/market-wide evidence items)

### Provider safety rules enforced

- All providers return `{"warnings": [...]}` instead of raising on missing API keys
- Demo mode (`IMPERIA_DEMO_MODE=true`) substitutes deterministic fixtures for all providers
- API keys are read from env vars at call time -- never printed, logged, or committed
- yfinance is imported inside functions -- not at module level (avoids import-time failures)

Phase 3 will implement: infra/llm (LLM client), ChatService, FastQueryEngine (Fast Answer), and the ExpertAgentRuntime + specialized agents (Deep Search).
