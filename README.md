# IMPERIA

**Source-cited AI stock research for normal investors.**

IMPERIA is a research-only AI finance application. A normal investor asks a stock question
like "Why is NVDA moving today?" and receives a cited, evidence-backed answer with a
price chart, movement drivers, news, macro context, sentiment, fundamentals, risks,
bull/base/bear scenarios, and follow-up questions.

IMPERIA is not a trading bot, portfolio manager, or buy/sell signal service.
Every response includes `not_investment_advice: true`.

---

## What IMPERIA Is

- A research tool for individual investors
- Source-cited, evidence-first responses
- Two research modes: Fast Answer and Deep Search
- Powered by 14 specialized AI research agents for Deep Search
- Clean dark UI, normal-investor-friendly language

## What IMPERIA Is Not

- Not a trading bot
- Not a portfolio manager
- Not a buy/sell/hold recommendation system
- Not a generic AI chatbot
- Not a brokerage integration
- Not personalized investment advice

---

## MVP Features

| Feature | Description |
|---|---|
| Fast Answer | Quick cited response: chart, news, drivers, fundamentals, risks, scenarios |
| Deep Search | 14 specialized agent pipeline: evidence collection, synthesis, evidence audit |
| Stock page | Per-ticker: price, chart, news, fundamentals, sentiment, earnings, filings |
| Compare | Side-by-side fundamental comparison of 2-5 tickers |
| Screener | Natural-language research candidate discovery |
| Watchlist | Add/remove tickers (no portfolio features) |
| ProviderRouter | Central fallback dispatch: 14 live data providers, 5 fallback chains |
| Admin endpoint | `GET /api/admin/providers` -- provider status (no secrets exposed) |

---

## Architecture Overview

```
Browser / Next.js frontend
        |
        | HTTP (JSON only) -- lib/api.ts is the only fetch layer
        |
FastAPI backend (api.py)
        |
   ┌────┴─────────────────────────────────────────────────────────┐
   │                                                               │
   │  ChatService  ──────────► FastAnswerService                  │
   │       │                        │                             │
   │       │                    EvidenceService                   │
   │       │                   (fast bundle)                      │
   │       │                                                       │
   │       └──────────► DeepResearchService                       │
   │                         │                                    │
   │                    EvidenceService                           │
   │                   (deep bundle)                              │
   │                         │                                    │
   │                   ExpertAgentRuntime                         │
   │                  (14 specialized agents)                     │
   │                                                               │
   └───────────────────────────────────────────────────────────────┘
        |
   Provider layer (yfinance, FRED, Finnhub, SEC EDGAR, ...)
```

**Frontend rule**: The frontend never calls yfinance, SEC, FRED, LLM APIs, or any external
data provider directly. All data flows through the FastAPI backend.

---

## Fast Answer

Fast Answer produces a quick, evidence-backed response to a stock question.

**Path:**
```
user question
  -> ChatService (mode="fast")
  -> FastAnswerService
  -> TickerResolver
  -> QueryRouter
  -> EvidenceService.build_fast_evidence()
      -> get_quote()
      -> get_profile()
      -> get_news()
  -> lightweight deterministic synthesis
  -> FastAnswerResponse (answer, takeaways, drivers, chart, risks, scenarios, citations)
```

**Fast Answer never calls ExpertAgentRuntime.**
**Fast Answer never returns DeepResearchResponse.**

---

## Deep Search

Deep Search is the flagship feature. It runs 14 specialized AI research agents,
each analyzing a specific evidence dimension, then synthesizes the findings into a
fully cited research report with an evidence audit.

**Path:**
```
user question
  -> ChatService (mode="deep")
  -> DeepResearchService
  -> TickerResolver
  -> QueryRouter
  -> EvidenceService.build_deep_evidence()
      -> all providers (market, news, macro, fundamentals,
         filings, earnings, sentiment, insider, ...)
  -> ExpertAgentRuntime.run()
      -> price_action       (1)
      -> news_event         (2)
      -> market_context     (3)
      -> sentiment          (4)
      -> fundamentals       (5)
      -> earnings           (6)
      -> sec_filings        (7)
      -> valuation          (8)
      -> insider_institutional (9)
      -> research_factors   (10)
      -> risk               (11)
      -> balanced_thesis    (12)
      -> research_synthesizer  (13) -- structured synthesis, optional LLM reasoning
      -> evidence_auditor      (14) -- always last, always deterministic
  -> DeepResearchResponse (agent_outputs, agent_trace, executive_summary,
                           bull/base/bear, risks, citations, data_quality)
```

**Deep Search is never:** `user question -> generic LLM call -> answer`

This invariant is enforced structurally:
- `ChatService` cannot construct `DeepResearchResponse` directly
- `FastAnswerService` does not import `ExpertAgentRuntime`
- `DeepResearchService` always calls `ExpertAgentRuntime.run()`

---

## Specialized Agents

| # | Agent ID | User-Facing Name | Purpose |
|---|---|---|---|
| 1 | `price_action` | Price Action Agent | Quote, volume, unusual movement detection |
| 2 | `news_event` | News Agent | Material news, catalysts, headline analysis |
| 3 | `market_context` | Macro & Market Agent | FRED indicators or ETF/index proxy context |
| 4 | `sentiment` | Sentiment Agent | News/social sentiment scoring |
| 5 | `fundamentals` | Fundamentals Agent | Revenue, EPS, margins, growth rates |
| 6 | `earnings` | Earnings Agent | Earnings history, beat/miss, guidance |
| 7 | `sec_filings` | Filings Agent | 10-K/10-Q/8-K regulatory filings |
| 8 | `valuation` | Valuation Agent | P/E, P/B, EV/EBITDA, DCF context |
| 9 | `insider_institutional` | Insider & Institutional Agent | Form 4 trades, 13-F holdings |
| 10 | `research_factors` | Research Factors Agent | Analyst coverage, factor signals |
| 11 | `risk` | Risk Agent | Top risks: macro, regulatory, competitive |
| 12 | `balanced_thesis` | Scenario Agent | Bull/base/bear scenario framework |
| 13 | `research_synthesizer` | Final Report Agent | Executive summary, synthesized findings |
| 14 | `evidence_auditor` | Evidence Auditor | Fabrication check, advice language check |

**Agent contract:**
- Each agent is a pure function: `run(bundle: dict, upstream: dict) -> dict`
- Every agent output includes `not_investment_advice: True`
- Evidence Auditor always runs last and is never LLM-refined
- All eligible non-auditor agents are LLM-refined by default when an LLM key is configured

### Specialized AI Agent Upgrade

Phase 9 upgrades Deep Search agents from loose deterministic modules into strict
specialized research agents:

```
deterministic extraction
  -> strict agent schema
  -> scoped evidence packet
  -> optional LLM JSON reasoning
  -> schema/citation/guardrail validation
  -> deterministic fallback on failure
```

Every analytical agent keeps deterministic evidence extraction first. Optional
DeepSeek or OpenAI-compatible reasoning is controlled by environment variables
and never replaces the agent workflow. Invalid JSON, fabricated citations,
direct advice language, missing keys, or provider errors all fall back to the
strict deterministic output.

LLM modes:

| Mode | Behavior |
|---|---|
| `none` | no agent LLM reasoning |
| `all` | all eligible non-auditor agents may use LLM reasoning |
| `all_except_auditor` | same guardrail-friendly behavior as `all` |
| `synthesis_only` | only the Final Report Agent may use LLM reasoning |
| `selected` | only IDs in `IMPERIA_AGENT_LLM_SELECTED` may use LLM reasoning |
| `all` | all eligible analytical agents may use LLM reasoning |

The Evidence Auditor remains deterministic in every mode and always runs last.
Deep Search remains agent-powered; it is never a generic LLM answer.

---

## Research-Only Safety Boundary

| Rule | Where enforced |
|---|---|
| `not_investment_advice: true` in all responses | Pydantic schemas (Literal[True]) + every agent |
| No advice language in output | `safety.py` regex + Evidence Auditor check |
| No portfolio fields in watchlist | `WatchlistAddRequest` extra="forbid" |
| Frontend never calls external APIs | Architecture (frontend -> FastAPI only) |
| No secrets in error responses | generic_error_handler in api.py |
| No secrets committed | .gitignore + .env.example blanks only |

---

## Backend Setup

### Requirements

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) (recommended) or pip

### Install

```bash
cd backend
uv sync
# or: pip install -r requirements.txt
```

### Configure

```bash
cp .env.example .env
# Edit .env -- all keys are optional
```

Minimum for demo mode (no API keys needed):
```
IMPERIA_DEMO_MODE=true
```

### Run

```bash
cd backend
uv run uvicorn api:app --reload --port 8000
# or: uvicorn api:app --reload --port 8000
```

API available at `http://localhost:8000`
Health check: `GET http://localhost:8000/health`

---

## Frontend Setup

### Requirements

- Node.js 18+
- npm 9+

### Install

```bash
cd frontend
npm install
```

### Configure

```bash
cp .env.local.example .env.local
# Edit if backend runs on a different URL
```

Default: `NEXT_PUBLIC_API_URL=http://localhost:8000`

### Run

```bash
cd frontend
npm run dev
```

App available at `http://localhost:3000`

---

## Environment Variables

See `docs/ENVIRONMENT.md` for the full reference.

Key variables:

| Variable | Default | Description |
|---|---|---|
| `IMPERIA_DEMO_MODE` | `false` | Use deterministic fixtures (no live API calls) |
| `DEEPSEEK_API_KEY` | -- | LLM refinement (priority 1) |
| `DEEPSEEK_MODEL` | `deepseek-v4-pro` | Legacy variable; runtime DeepSeek calls stay pinned to `deepseek-v4-pro` |
| `ANTHROPIC_API_KEY` | -- | LLM refinement (priority 2) |
| `FINANCIAL_MODELING_PREP_API_KEY` | -- | Quotes, profiles, fundamentals, news |
| `FMP_API_KEY` | -- | Alias for Financial Modeling Prep |
| `TWELVE_DATA_API_KEY` | -- | Real-time quotes (primary) |
| `FRED_API_KEY` | -- | Macro data; ETF/index proxies are used if unset |
| `MARKETAUX_API_KEY` | -- | Finance-specific news (preferred) |
| `NEWS_API_KEY` | -- | General news fallback |
| `TAVILY_API_KEY` | -- | Web search enrichment |
| `SEC_USER_AGENT` | `IMPERIA personal research app contact@example.com` | Required header identity for SEC EDGAR |
| `IMPERIA_AGENT_LLM_REFINEMENT` | `all_except_auditor` | Controls LLM refinement scope |
| `IMPERIA_DEEPSEARCH_MAX_AGENT_OUTPUT_TOKENS` | `16000` | Agent LLM output token cap |
| `IMPERIA_DEEPSEARCH_MAX_FINAL_OUTPUT_TOKENS` | `64000` | Final report LLM output token cap |
| `IMPERIA_AGENT_LLM_SELECTED` | -- | Comma-separated agent IDs for selected mode |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Frontend -> backend URL |

See `docs/ENVIRONMENT.md` for the full reference including provider aliases and fallback chains.

---

## Run Tests

### Backend

```bash
cd backend
uv run pytest                    # all tests
uv run pytest --tb=short -q      # compact output
uv run pytest tests/test_deep_search_orchestration.py  # Deep Search invariants
uv run pytest tests/test_provider_router.py            # ProviderRouter fallback chains
uv run pytest tests/test_admin_route.py                # Admin provider status endpoint
```

### Frontend

```bash
cd frontend
npm run lint        # ESLint
npm run typecheck   # TypeScript
npm run build       # Production build
```

---

## Primary Demo

1. Start the backend: `cd backend && uv run uvicorn api:app --reload --port 8000`
2. Start the frontend: `cd frontend && npm run dev`
3. Open `http://localhost:3000`
4. Click "Why is NVDA moving today?" in suggested prompts
5. Click **Fast Answer** -- get cited response with chart, news, drivers
6. Click **Deep Search** -- navigate to `/research`, run 14-agent pipeline

---

## Known Limitations

| Limitation | Impact | Phase |
|---|---|---|
| Earnings, sentiment, insider providers are partial | Deep Search agents clearly label unavailable dimensions | Phase 7 |
| ResearchService is synchronous | Large requests block event loop; no background workers | Phase 7 |
| NL screener is keyword-matching against stub database | Not live screening against all US equities | Phase 7 |
| No persistent watchlist storage | Watchlist resets on server restart (in-memory) | Phase 7 |
| Chart streaming (SSE) not implemented | Research progress is polled, not streamed | Phase 7 |
| No authentication | Single-user local deployment only | Phase 7+ |

---

## Future Improvements

1. **Live provider data** -- Expand earnings, Form 4, sentiment, and institutional providers
2. **Async research workers** -- Background thread pool for concurrent Deep Search jobs
3. **SSE streaming** -- Real-time agent progress streaming to frontend
4. **Persistent watchlist** -- SQLite-backed watchlist with user sessions
5. **Live NL screener** -- Real filtering against a live ticker universe
6. **PDF/export** -- Export Deep Search reports as PDF
7. **Caching layer** -- Redis or SQLite caching for repeated questions
8. **Authentication** -- User sessions for personalized watchlist and history

---

## Documentation

| Doc | Contents |
|---|---|
| `docs/ARCHITECTURE.md` | System layers, data flow, API routes, streaming events |
| `docs/AGENT_DEEP_SEARCH.md` | Agent list, contracts, execution order, citation rules |
| `docs/ENVIRONMENT.md` | All environment variables, provider fallbacks, security rules |
| `docs/IMPERIA_PRODUCT_DIRECTION.md` | Product goals, what IMPERIA is and is not |
| `docs/MIGRATION_NOTES.md` | Phase-by-phase build log, what was migrated and why |

---

## Disclaimer

IMPERIA is an educational research tool for informational purposes only.
It does not provide investment advice, financial recommendations, or trading signals.
All information should be independently verified before making any financial decision.
Past data does not guarantee future results.

Every API response includes `"not_investment_advice": true`.
