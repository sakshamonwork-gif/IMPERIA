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

Phase 4 will implement: infra/llm (LLM client), ChatService, FastQueryEngine (Fast Answer), and the remaining API routes.

---

## Phase 3 Status

Phase 3 is complete.

### Specialized Agents (14 total)

All 14 agents are implemented as pure functions in `backend/tradingagents/core/agents/impl/`.
Each accepts `(bundle: dict, upstream: dict | None) -> dict` and always includes
`not_investment_advice: True` in its output.

| Agent ID | File | User-Facing Name |
|---|---|---|
| `price_action` | `price_action_agent.py` | Price Action Agent |
| `news_event` | `news_event_agent.py` | News Agent |
| `market_context` | `market_context_agent.py` | Macro & Market Agent |
| `sentiment` | `sentiment_agent.py` | Sentiment Agent |
| `fundamentals` | `fundamentals_agent.py` | Fundamentals Agent |
| `earnings` | `earnings_agent.py` | Earnings Agent |
| `sec_filings` | `sec_filings_agent.py` | Filings Agent |
| `valuation` | `valuation_agent.py` | Valuation Agent |
| `insider_institutional` | `insider_institutional_agent.py` | Insider & Institutional Agent |
| `research_factors` | `research_factors_agent.py` | Research Factors Agent |
| `risk` | `risk_agent.py` | Risk Agent |
| `balanced_thesis` | `balanced_thesis_agent.py` | Scenario Agent |
| `research_synthesizer` | `research_synthesizer_agent.py` | Final Report Agent |
| `evidence_auditor` | `evidence_auditor_agent.py` | Evidence Auditor |

### Shared Helpers

- `backend/tradingagents/core/agents/shared.py` -- `citation_ids()`, `output()` helpers

### Registry

- `backend/tradingagents/core/agents/registry.py` -- `AgentRegistry` class with
  `get_agent()`, `list_agents()`, `default_deep_search_order()`, `is_llm_patchable()`

### ExpertAgentRuntime

- `backend/tradingagents/core/research/expert_agent_runtime.py` -- orchestrates all
  14 agents, builds agent trace, manages optional LLM refinement (synthesis_only default),
  converts EvidenceBundle to normalized bundle dict

### Tests

- `backend/tests/test_agent_registry.py` -- 20 tests
- `backend/tests/test_expert_agent_runtime.py` -- 29 tests
- `backend/tests/test_evidence_auditor.py` -- 18 tests
- `backend/tests/test_deep_search_not_generic_llm.py` -- 16 tests

Total: **307 tests passing** (all Phase 1 + Phase 2 + Phase 3 tests pass)

### Architecture invariants enforced in Phase 3

- All 14 agents run deterministically without any LLM key
- `evidence_auditor` is always last and never LLM-patched
- `research_synthesizer` is always second-to-last
- `EvidenceService` never imports `ExpertAgentRuntime`
- Every agent output includes `not_investment_advice: True`
- Agents are pure functions with no side effects
- LLM refinement controlled by `IMPERIA_AGENT_LLM_REFINEMENT` env var (`synthesis_only` default)
- `_PATCHABLE_FIELDS` limits LLM to prose fields only; citations/warnings/flags never patched

### Documentation

- `docs/AGENT_DEEP_SEARCH.md` -- full architecture reference

---

## Phase 4 Status

Phase 4 is complete.

### Query Router

- `backend/tradingagents/core/query/query_router.py` -- deterministic keyword-based routing
  (14 deep trigger patterns, 20 intent patterns, window detection, no LLM)

### Services

- `backend/tradingagents/services/fast_answer_service.py` -- lightweight deterministic synthesis,
  never calls ExpertAgentRuntime, never returns DeepResearchResponse
- `backend/tradingagents/services/deep_research_service.py` -- always calls ExpertAgentRuntime,
  converts raw agent outputs to typed AgentOutput schema, extracts scenarios from balanced_thesis
- `backend/tradingagents/services/chat_service.py` -- pure router (TickerResolver -> QueryRouter
  -> FastAnswerService or DeepResearchService, never constructs DeepResearchResponse directly)
- `backend/tradingagents/services/research_service.py` -- in-memory job store, event list,
  synchronous execution (Phase 5 will add async workers)
- `backend/tradingagents/services/stock_service.py` -- per-ticker data (summary, chart, news,
  fundamentals, sentiment, earnings, filings)
- `backend/tradingagents/services/market_service.py` -- market-wide summary via FRED
- `backend/tradingagents/services/compare_service.py` -- multi-ticker comparison (max 5)
- `backend/tradingagents/services/screener_service.py` -- NL screener stub (Phase 5)

### API Layer

- `backend/tradingagents/api/models.py` -- ChatRequest, WatchlistAddRequest (extra="forbid")
- `backend/tradingagents/api/routes/chat.py` -- POST /api/chat, POST /api/chat/stream
- `backend/tradingagents/api/routes/research.py` -- POST /api/research, GET /api/research/{id},
  GET /api/research/{id}/stream
- `backend/tradingagents/api/routes/stock.py` -- 7 GET endpoints (/summary, /chart, /news,
  /fundamentals, /sentiment, /earnings, /filings)
- `backend/tradingagents/api/routes/market.py` -- GET /api/market/summary
- `backend/tradingagents/api/routes/compare.py` -- POST /api/compare
- `backend/tradingagents/api/routes/screener.py` -- POST /api/screener/nl
- `backend/tradingagents/api/routes/watchlist.py` -- GET/POST /api/watchlist,
  DELETE /api/watchlist/{ticker}
- `backend/api.py` -- FastAPI app with CORS, generic error handler, all 7 routers (23 routes)

### Infrastructure

- `backend/tradingagents/infra/watchlist.py` -- in-memory watchlist (ticker-only, no portfolio
  fields; `clear_watchlist()` for test isolation)

### Tests

- `backend/tests/test_chat_service_routing.py` -- routing invariants, fast mode never calls
  runtime, deep mode always calls runtime, ChatService source never constructs DeepResearchResponse
- `backend/tests/test_fast_answer_service.py` -- response shape, no advice language, no
  ExpertAgentRuntime import, runtime not triggered
- `backend/tests/test_deep_research_service.py` -- all 14 agents present, evidence_auditor last,
  ExpertAgentRuntime.run() called (spy), scenarios populated
- `backend/tests/test_api_routes.py` -- all routes 200, not_investment_advice, mode fields,
  422 on invalid input
- `backend/tests/test_watchlist_no_portfolio.py` -- CRUD, no portfolio fields in responses,
  extra fields (shares, cost_basis) rejected 422, entry has only ticker+added_at
- `backend/tests/test_deep_search_orchestration.py` -- end-to-end pipeline: ChatService ->
  DeepResearchService -> ExpertAgentRuntime -> 14 agents -> DeepResearchResponse,
  evidence_auditor always last, synthesizer before auditor, not_investment_advice top-level,
  final_report from research_synthesizer not a generic LLM string

Total: **437 tests passing** (all Phase 1 + Phase 2 + Phase 3 + Phase 4 tests pass)

### Documentation

- `docs/ARCHITECTURE.md` -- full architecture reference: system layers, two research modes,
  data flow diagrams, API routes table, streaming events, environment variables

### Architecture invariants enforced in Phase 4

- ChatService never constructs DeepResearchResponse directly (structurally impossible)
- FastAnswerService never imports or calls ExpertAgentRuntime
- Deep Search: every mode="deep" request goes through ExpertAgentRuntime and all 14 agents
- WatchlistAddRequest rejects portfolio fields at schema level (extra="forbid")
- Watchlist entries contain only `ticker` and `added_at` -- no holdings, cost basis, allocation
- CORS restricts origins to localhost dev origins (configurable via env var)
- Generic error handler never exposes stack traces or secret values in error responses
- Every API response includes `not_investment_advice: true`

### Modules intentionally not migrated in Phase 4

| Source path | Reason |
|---|---|
| `tradingagents/api/routes/portfolio.py` | Portfolio MVP -- out of scope |
| `tradingagents/infra/db/portfolio.py` | Portfolio DB -- out of scope |
| `tradingagents/infra/db/usage.py` | Agent run metrics DB -- Phase 5 |
| `tradingagents/infra/llm/llm_client.py` | LLM client -- Phase 5 |
| `tradingagents/services/chart_service.py` | Frontend-only chart helpers -- Phase 5 |
| ResearchService async workers | Sync execution in Phase 4; async in Phase 5 |

---

## Phase 6 Status

Phase 6 is complete.

### Services Improved

- `backend/tradingagents/services/compare_service.py` -- full structured comparison table
  (19 dimension rows: overview, valuation, growth, margins, capital efficiency, risk, context)
  with real provider data, citations, neutral research language
- `backend/tradingagents/services/screener_service.py` -- richer stub database (11 research
  candidates) with keyword/tag scoring, frontend-compatible ScreenerResult schema, neutral
  language ("research candidates", "matched criteria", not "best buy")

### Documentation Created

- `docs/ENVIRONMENT.md` -- complete environment variable reference
- `README.md` -- comprehensive project README (see below)

### Audits Completed

| Audit | Result |
|---|---|
| Safety audit (advice language in backend) | PASS -- only in test fixture strings and detection regex, not in output |
| Safety audit (advice language in frontend) | PASS -- zero occurrences |
| Portfolio audit | PASS -- no portfolio fields exposed in routes, schemas, or frontend |
| Deep Search canonical path audit | PASS -- single path: ChatService -> DeepResearchService -> ExpertAgentRuntime |
| Frontend provider audit | PASS -- lib/api.ts is the only fetch layer; no provider SDKs in frontend |

### Final Test Results

- Backend: **437 tests passing**, 0 failures
- Frontend lint: **PASS** (0 errors, 0 warnings)
- Frontend typecheck: **PASS** (0 TypeScript errors)
- Frontend build: **PASS** (7 pages compiled)

### Acceptance Criteria Status

All 17 acceptance criteria met. See Final Project Report.

---

## Phase 9 Status -- Specialized AI Agent Upgrade

Phase 9 upgrades Deep Search specialists without changing the canonical Deep
Search architecture.

### Files Created

- `backend/tradingagents/schemas/agents.py` -- strict internal schemas for all 14 agent outputs
- `backend/tradingagents/core/agents/specs.py` -- `AgentSpec` registry and source-scope metadata
- `backend/tradingagents/core/agents/adapters.py` -- deterministic output adapters
- `backend/tradingagents/core/agents/evidence_packets.py` -- scoped per-agent evidence packets
- `backend/tradingagents/core/agents/prompts.py` -- internal prompt templates for LLM-eligible agents
- `backend/tradingagents/core/agents/validation.py` -- citation and no-investment-advice validators
- New backend tests for schemas, specs, packets, adapters, LLM reasoning, citation validation,
  guardrails, runtime invariants, and strict auditor behavior

### Files Modified

- `backend/tradingagents/core/research/expert_agent_runtime.py` -- replaced the old generic prose
  patch with per-agent `_apply_agent_reasoning`
- `backend/tradingagents/infra/llm/llm_client.py` -- added structured `complete_json`
- `backend/tradingagents/core/agents/impl/evidence_auditor_agent.py` -- stricter deterministic
  structured citation and advice-language audit
- `backend/tradingagents/services/deep_research_service.py` -- exposes only safe agent metadata
- `backend/tradingagents/schemas/research.py` -- public `AgentOutput` now includes safe
  reasoning metadata and per-agent `not_investment_advice`
- Frontend agent-card types/display updated only for safe metadata

### Architecture Changes

Each analytical agent now follows:

```
deterministic extraction
  -> strict schema adaptation
  -> scoped evidence packet
  -> optional LLM JSON reasoning
  -> schema, citation, and guardrail validation
  -> deterministic fallback on failure
```

`IMPERIA_AGENT_LLM_REFINEMENT` supports `none`, `synthesis_only`, `selected`,
and `all`. `IMPERIA_AGENT_LLM_SELECTED` is used only in `selected` mode.
Unknown modes fall back safely. Missing LLM keys never crash Deep Search.

The Evidence Auditor remains deterministic, never LLM-refined, and always last.
Research Synthesizer remains second-to-last. Fast Answer still does not import
or call `ExpertAgentRuntime`.

### Safety Improvements

- Unknown citation IDs from LLM output are rejected
- High/medium material claims require citations
- Direct advice language from LLM output causes deterministic fallback
- Auditor detects structured fabricated citations and source-attributed wording safely
- Public metadata excludes prompts, raw model output, chain-of-thought, evidence packets,
  provider raw payloads, stack traces, env values, and API keys

### Remaining Limitations

- Deterministic extraction quality still depends on current provider coverage
- Some specialist evidence dimensions remain sparse when providers are unavailable
- LLM quality is intentionally bounded by strict schemas and cited evidence packets
- Public frontend display shows safe reasoning status only, not detailed internal reasoning
