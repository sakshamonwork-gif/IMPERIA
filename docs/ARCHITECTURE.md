# IMPERIA Architecture

## Overview

IMPERIA is a research-only AI finance application. It produces evidence-backed,
citation-grounded research reports for normal investors. It is not a trading bot,
portfolio manager, or buy/sell signal service.

Every response includes `not_investment_advice: true`.

---

## System Layers

```
Browser / Next.js frontend
        |
        | HTTP (JSON only)
        |
FastAPI backend (api.py)
        |
   ┌────┴────────────────────────────────────────────────────┐
   │                                                          │
   │  ChatService  ──────────► FastAnswerService             │
   │       │                        │                        │
   │       │                    EvidenceService              │
   │       │                   (fast bundle)                 │
   │       │                                                  │
   │       └──────────► DeepResearchService                  │
   │                         │                               │
   │                    EvidenceService                      │
   │                   (deep bundle)                         │
   │                         │                               │
   │                   ExpertAgentRuntime                    │
   │                  (14 specialized agents)                │
   │                                                          │
   └──────────────────────────────────────────────────────────┘
        |
   ProviderRouter (providers/router.py)
        |
   ┌────┴──────────────────────────────────────────────────────┐
   │  Vendor adapters (fallback chain per data type):          │
   │  Quote:        Twelve Data -> yfinance -> Finnhub -> AV   │
   │  Profile:      FMP -> yfinance                            │
   │  Fundamentals: FMP -> EODHD -> yfinance                   │
   │  News:         NewsAPI -> NewsData -> TheNewsAPI ->        │
   │                  Tavily -> yfinance news                   │
   │  Macro:        FRED (9 series) -> demo                    │
   │  LLM:          DeepSeek -> Anthropic -> OpenAI            │
   └───────────────────────────────────────────────────────────┘
```

---

## Two Research Modes

### 1. Fast Answer

Fast Answer is for quick, evidence-first responses to common stock questions.

```
user question
  -> ChatService.ask(mode="fast")
  -> FastAnswerService.run()
      -> TickerResolverService.resolve_ticker()
      -> QueryRouter.route()
      -> EvidenceService.build_fast_evidence()
          -> get_quote()
          -> get_profile()
          -> get_news()
      -> lightweight synthesis (deterministic, no LLM, no agents)
  -> FastAnswerResponse
```

**FastAnswerService must never:**
- Call ExpertAgentRuntime
- Return DeepResearchResponse
- Bypass evidence collection

### 2. Deep Search (flagship)

Deep Search is a full specialized-agent research mission. It is the product differentiator.

```
user question
  -> ChatService.ask(mode="deep")
  -> DeepResearchService.run()
      -> TickerResolverService.resolve_ticker()
      -> QueryRouter.route()
      -> EvidenceService.build_deep_evidence()
          -> (all providers: market, news, macro, fundamentals,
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
          -> research_synthesizer (13)  <-- structured synthesis
          -> evidence_auditor   (14)    <-- always last, always deterministic
  -> DeepResearchResponse
```

**Deep Search must never be:**
```
user question -> generic LLM call -> answer
```

This is enforced structurally: ChatService cannot produce DeepResearchResponse
directly -- it can only obtain one from DeepResearchService, which can only
obtain one from ExpertAgentRuntime.

---

## Why ChatService Delegates

ChatService is a pure router. It:
1. Resolves the ticker
2. Inspects `mode`
3. Delegates to `FastAnswerService` (fast) or `DeepResearchService` (deep)
4. Returns whatever the service returns

ChatService never generates research content directly. This ensures:
- Fast and Deep paths are independently testable
- The Deep Search invariant cannot be accidentally bypassed
- Services can be scaled, cached, or replaced independently

---

## Why Deep Search Cannot Be a Generic LLM Response

A generic LLM response for "Why is NVDA moving?" would:
- Have no citations
- Have no evidence audit trail
- Have no agent trace
- Have no fabrication detection
- Potentially include advice language
- Have no data quality score

IMPERIA's Deep Search guarantees:
- 14 specialized agents run, each analyzing a specific evidence dimension
- The Research Synthesizer Agent aggregates only cited, structured evidence
- The Evidence Auditor checks for fabricated citations and advice language
- Every agent output includes `not_investment_advice: true`
- The pipeline trace is available to the frontend for transparency

---

## Agent V2 Internal Path

Deep Search still runs the same 14-agent pipeline, but each specialist now has
a strict internal contract:

```
deterministic agent output
  -> adapter to strict schema (`schemas/agents.py`)
  -> scoped evidence packet (`core/agents/evidence_packets.py`)
  -> optional LLM JSON reasoning via `infra/llm/llm_client.py`
  -> schema validation
  -> citation validation (`core/agents/validation.py`)
  -> no-investment-advice guardrail validation
  -> deterministic fallback if validation fails
```

`core/agents/specs.py` is the declarative registry for this path. Each
`AgentSpec` names the agent ID, task, prompt version, output schema,
deterministic runner, allowed source types, citation requirements, and LLM
eligibility.

`core/agents/prompts.py` stores the internal prompt templates for LLM-eligible
specialist agents. The Evidence Auditor has no prompt template because it is
always deterministic.

LLM reasoning is controlled by `IMPERIA_AGENT_LLM_REFINEMENT`:

| Value | Behavior |
|---|---|
| `none` | no agent attempts LLM reasoning |
| `synthesis_only` | only `research_synthesizer` may attempt LLM reasoning |
| `selected` | only IDs in `IMPERIA_AGENT_LLM_SELECTED` may attempt LLM reasoning |
| `all` | every eligible analytical agent may attempt LLM reasoning |

`evidence_auditor` is excluded from LLM reasoning in every mode. Missing LLM
keys never crash Deep Search; the strict deterministic output is used instead.

Public API responses may expose only safe metadata: `reasoning_mode`,
`llm.used`, `llm.provider`, `llm.model`, `llm.prompt_version`,
`llm.fallback_reason`, `guardrails.passed`, safe guardrail violations, status,
and warnings. Prompts, raw model responses, chain-of-thought, evidence packets,
provider raw payloads, stack traces, env values, and API keys are never exposed.

---

## Research-Only Safety Boundary

The following are enforced at the service level:

| Rule | Where enforced |
|---|---|
| `not_investment_advice: true` in all responses | Schemas (Literal[True]) + every agent output |
| No advice language | shared guardrail validator + Evidence Auditor |
| No portfolio fields in watchlist | `WatchlistAddRequest` extra="forbid" |
| Frontend never calls external APIs | Architecture (frontend -> FastAPI only) |
| No secrets in error responses | `generic_error_handler` in `api.py` |
| No secrets committed | `.gitignore` + `.env.example` |

---

## Provider Layer

The frontend **never** calls external data providers. All data flows:

```
Frontend -> FastAPI -> Services -> Providers -> External APIs
```

Providers:
- `providers/market_data.py` -- yfinance + Finnhub fallback
- `providers/news.py` -- yfinance
- `providers/macro.py` -- FRED
- `providers/fundamentals.py` -- yfinance
- `providers/filings.py` -- SEC EDGAR (stub in Phase 4)
- `providers/earnings.py` -- stub in Phase 4
- `providers/sentiment.py` -- stub in Phase 4
- `providers/insider_institutional.py` -- stub in Phase 4
- `providers/demo/provider.py` -- deterministic fixtures (IMPERIA_DEMO_MODE=true)

All providers return `{"warnings": [...]}` instead of raising on missing keys.
Demo mode (`IMPERIA_DEMO_MODE=true`) substitutes deterministic fixtures for all providers.

---

## Data Flow: Fast Answer

```
ChatRequest(question, ticker, mode="fast")
  -> ChatService
  -> FastAnswerService
  -> EvidenceService.build_fast_evidence(plan)
       returns EvidenceBundle{
         ticker, question, evidence=[EvidenceItem...], citations=[Citation...], warnings
       }
  -> lightweight synthesis
  -> FastAnswerResponse{
       mode="fast", ticker, answer, key_takeaways,
       movement_drivers, charts, risks, scenarios,
       citations, follow_up_questions, data_quality,
       not_investment_advice=True
     }
```

---

## Data Flow: Deep Search

```
ChatRequest(question, ticker, mode="deep")
  -> ChatService
  -> DeepResearchService
  -> EvidenceService.build_deep_evidence(plan)
       returns EvidenceBundle (comprehensive)
  -> ExpertAgentRuntime.run(question, ticker, evidence_bundle)
       -> _bundle_to_dict(evidence_bundle)   -- normalize for agents
       -> for agent_id in [14 agents]:
            deterministic = agent_fn(bundle_dict, upstream)
            if _should_refine(agent_id):    -- synthesis_only by default
                result = _apply_llm_patch(...)  -- prose improvement only
            else:
                result = deterministic
            trace.append({event: "agent_completed", ...})
       returns {
         agent_outputs: {agent_id: raw_dict, ...},
         agent_trace: [trace_events],
         final_report: research_synthesizer output,
         audit_result: evidence_auditor output,
         data_quality, warnings, citations
       }
  -> DeepResearchService._build_response()
       -> convert raw agent outputs to AgentOutput schema
       -> convert trace to AgentTraceEvent schema
       -> extract bull/base/bear scenarios
       -> build DataQuality from audit_result
  -> DeepResearchResponse{
       mode="deep", research_id, ticker, executive_summary,
       agent_outputs, agent_trace, bull_case, base_case, bear_case,
       risks, what_to_watch_next, citations, data_quality,
       not_investment_advice=True
     }
```

---

## API Routes Summary

| Method | Path | Mode | Service |
|---|---|---|---|
| GET | /health | -- | -- |
| POST | /api/chat | fast/deep | ChatService |
| POST | /api/chat/stream | fast/deep | ChatService + events |
| POST | /api/research | deep | ResearchService |
| GET | /api/research/{id} | -- | ResearchService |
| GET | /api/research/{id}/stream | -- | ResearchService (polling) |
| GET | /api/stock/{ticker}/summary | -- | StockService |
| GET | /api/stock/{ticker}/chart | -- | StockService |
| GET | /api/stock/{ticker}/news | -- | StockService |
| GET | /api/stock/{ticker}/fundamentals | -- | StockService |
| GET | /api/stock/{ticker}/sentiment | -- | StockService |
| GET | /api/stock/{ticker}/earnings | -- | StockService |
| GET | /api/stock/{ticker}/filings | -- | StockService |
| GET | /api/market/summary | -- | MarketService |
| POST | /api/compare | -- | CompareService |
| POST | /api/screener/nl | -- | ScreenerService (stub) |
| GET | /api/watchlist | -- | watchlist module |
| POST | /api/watchlist | -- | watchlist module |
| DELETE | /api/watchlist/{ticker} | -- | watchlist module |

---

## Streaming Events

Deep Search progress events (available via `/api/research/{id}/stream` polling):

| Event | When |
|---|---|
| `queued` | Job created |
| `running` | Pipeline starting |
| `data_collection_completed` | Evidence bundle assembled |
| `agent_started` | Agent about to run |
| `agent_completed` | Agent finished successfully |
| `agent_failed` | Agent failed gracefully |
| `pipeline_completed` | All 14 agents finished |
| `completed` | Job stored and available |
| `failed` | Job failed (pipeline error) |

Phase 5 will convert the polling endpoint to SSE (`text/event-stream`).

---

## Environment Variables

| Variable | Purpose | Required |
|---|---|---|
| `IMPERIA_DEMO_MODE` | Use deterministic fixtures | No (false) |
| `ANTHROPIC_API_KEY` | Optional LLM reasoning provider | No |
| `OPENAI_API_KEY` | Optional LLM reasoning provider | No |
| `DEEPSEEK_API_KEY` | Optional LLM reasoning provider | No |
| `FRED_API_KEY` | FRED macro data | No |
| `FINNHUB_API_KEY` | Finnhub fallback quotes | No |
| `IMPERIA_AGENT_LLM_REFINEMENT` | `none`/`synthesis_only`/`selected`/`all` | No |
| `IMPERIA_AGENT_LLM_SELECTED` | Agent IDs for selected LLM mode | No |
| `TRADINGAGENTS_CORS_ORIGINS` | Comma-separated CORS origins | No |
| `IMPERIA_CACHE_BACKEND` | Cache backend selection | No |
