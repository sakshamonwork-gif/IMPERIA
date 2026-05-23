# IMPERIA Environment Variables

## Summary

IMPERIA reads all configuration from environment variables at runtime.

- **Never commit `.env`** -- it is excluded by `.gitignore`
- **`.env.example`** contains only blank variable names (no real values)
- No secret is ever printed, logged, or exposed in API responses
- All keys are optional -- the app falls back gracefully to demo mode or reduced functionality

---

## Backend Variables

### LLM Configuration

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | No | Anthropic Claude API key. Used for optional LLM refinement of agent prose output. |
| `OPENAI_API_KEY` | No | OpenAI API key. Fallback LLM provider. |
| `DEEPSEEK_API_KEY` | No | DeepSeek API key. Preferred LLM provider for Deep Search. |
| `DEEPSEEK_MODEL` | No | Legacy variable. Runtime DeepSeek calls are pinned to `deepseek-v4-pro`. |
| `DEEPSEEK_FAST_MODEL` | No | Legacy variable. Fast Answer DeepSeek calls are pinned to `deepseek-v4-pro`. |
| `LLM_PROVIDER` | No | Explicit LLM provider: `anthropic`, `openai`, or `deepseek`. Auto-detected from keys if unset. |
| `LLM_API_KEY` | No | Generic API key when `LLM_PROVIDER` is set explicitly. |
| `LLM_BASE_URL` | No | Custom base URL (e.g. for self-hosted models or API proxies). |
| `LLM_MODEL` | No | Explicit model name override for non-DeepSeek providers. DeepSeek remains pinned to `deepseek-v4-pro`. |

**Agent LLM reasoning behavior:**

- `IMPERIA_AGENT_LLM_REFINEMENT=all` (recommended/default) -- all eligible non-auditor agents may attempt LLM reasoning
- `IMPERIA_AGENT_LLM_REFINEMENT=all_except_auditor` -- equivalent guardrail-friendly spelling
- `IMPERIA_AGENT_LLM_REFINEMENT=synthesis_only` -- only Research Synthesizer may attempt LLM reasoning
- `IMPERIA_AGENT_LLM_REFINEMENT=selected` -- only comma-separated agent IDs in `IMPERIA_AGENT_LLM_SELECTED` may attempt LLM reasoning
- `IMPERIA_AGENT_LLM_REFINEMENT=all` -- all eligible analytical agents may attempt LLM reasoning
- `IMPERIA_AGENT_LLM_REFINEMENT=none` -- all agents run deterministically, no LLM calls
- `evidence_auditor` is never sent to an LLM in any mode
- If no LLM key is configured, refinement is silently skipped (deterministic output is used)
- LLM provider priority: explicit `LLM_*` config -> DeepSeek -> Anthropic -> OpenAI
- `IMPERIA_DEEPSEARCH_MAX_AGENT_OUTPUT_TOKENS=16000` controls agent mini-analysis output cap
- `IMPERIA_DEEPSEARCH_MAX_FINAL_OUTPUT_TOKENS=64000` controls final report output cap
- For DeepSeek, if a token cap env var is empty, IMPERIA omits `max_tokens` and lets the provider default apply
- LLM output must pass schema, citation, and no-investment-advice validation or deterministic fallback is used

### Market Data Providers

| Variable | Required | Description |
|---|---|---|
| `FINANCIAL_MODELING_PREP_API_KEY` | No | FMP API key. Source for quotes, profiles, fundamentals, ratios, and stock news. |
| `FMP_API_KEY` | No | Alias for `FINANCIAL_MODELING_PREP_API_KEY`. |
| `TWELVE_DATA_API_KEY` | No | Twelve Data API key. Primary source for real-time quotes. |
| `EODHD_API_KEY` | No | EODHD API key. Quote and fundamentals fallback. |
| `FINNHUB_API_KEY` | No | Finnhub API key. Quote fallback. |
| `ALPHA_VANTAGE_API_KEY` | No | Alpha Vantage API key. Quote fallback. |

**Quote fallback chain:** Twelve Data -> FMP -> yfinance -> Finnhub -> Alpha Vantage -> empty with warning

**Profile/fundamentals chain:** FMP -> EODHD -> yfinance -> empty with warning

### Macro Data

| Variable | Required | Description |
|---|---|---|
| `FRED_API_KEY` | No | FRED (Federal Reserve Economic Data) API key. 9 macro series. If unset, IMPERIA uses ETF/index proxies such as SPY, QQQ, DIA, IWM, and a sector ETF when available. |

**FRED series (Phase 7):** fed_funds_rate, cpi_yoy, unemployment, ten_year_yield, two_year_yield, gdp_growth, core_pce, retail_sales_yoy, consumer_sentiment

### News Providers

| Variable | Required | Description |
|---|---|---|
| `MARKETAUX_API_KEY` | No | Marketaux key. Preferred finance-specific entity news source. |
| `NEWS_API_KEY` | No | NewsAPI.org key. General news fallback. |
| `NEWSAPI_API_KEY` | No | Alias for `NEWS_API_KEY`. |
| `NEWSDATA_API_KEY` | No | NewsData.io key. News fallback. |
| `THENEWSAPI_API_TOKEN` | No | TheNewsAPI token. News fallback. |
| `TAVILY_API_KEY` | No | Tavily search API key. Web-search news enrichment and fallback. |

**News fallback chain:** Marketaux -> FMP News -> NewsAPI -> NewsData -> TheNewsAPI -> yfinance news -> Tavily (final fallback/enrichment)

Articles from multiple providers are merged, deduplicated by URL, and filtered for ticker/company/question relevance before reaching the News Agent.

### SEC EDGAR

| Variable | Required | Description |
|---|---|---|
| `SEC_USER_AGENT` | No | User-Agent for SEC EDGAR requests. Default: `IMPERIA personal research app contact@example.com`. Set this to your contact email for live use. |

**Provider fallback behavior:**

- All providers catch exceptions and return `{"warnings": [...]}` rather than raising
- Missing keys produce a warning in the response, not an error
- `IMPERIA_DEMO_MODE=true` substitutes deterministic fixtures for all providers -- no live API calls

### Application Configuration

| Variable | Required | Description |
|---|---|---|
| `IMPERIA_DEMO_MODE` | No | Set to `true` to run with deterministic demo fixtures. All tests use this. Never calls live APIs. Default: `false`. |
| `IMPERIA_AGENT_LLM_REFINEMENT` | No | Controls agent LLM reasoning. Values: `all` (default), `all_except_auditor`, `synthesis_only`, `selected`, `none`. |
| `IMPERIA_AGENT_LLM_SELECTED` | No | Comma-separated agent IDs used only when `IMPERIA_AGENT_LLM_REFINEMENT=selected`. |
| `IMPERIA_CACHE_BACKEND` | No | Cache backend selection. `sqlite` (default), `redis`, or `none`. |
| `TRADINGAGENTS_SQLITE_CACHE` | No | Path to SQLite cache file. Default: `tradingagents_cache.db`. |
| `PERSISTENCE_DB_PATH` | No | Path to SQLite persistence database. Default: `tradingagents.db`. |
| `TRADINGAGENTS_CORS_ORIGINS` | No | Comma-separated allowed CORS origins. Default: `http://localhost:3000,http://localhost:3001,http://127.0.0.1:3000,http://127.0.0.1:3001`. |

---

## Frontend Variables

| Variable | Required | Description |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | No | Backend FastAPI URL. Default: `http://localhost:8000`. Must not include trailing slash. |

**Frontend security rules:**

- The frontend contains exactly one API client: `frontend/lib/api.ts`
- No frontend file may import or call yfinance, SEC, FRED, Finnhub, news APIs, or LLM APIs directly
- `NEXT_PUBLIC_API_URL` is the only external URL the frontend uses
- No LLM API keys are ever present in the frontend

---

## Setup Instructions

### 1. Copy the example file

```bash
cp backend/.env.example backend/.env
```

### 2. Fill in only the keys you have

```
IMPERIA_DEMO_MODE=
FRED_API_KEY=
MARKETAUX_API_KEY=
TAVILY_API_KEY=
SEC_USER_AGENT=IMPERIA personal research app your-email@example.com
ANTHROPIC_API_KEY=
DEEPSEEK_API_KEY=
IMPERIA_AGENT_LLM_REFINEMENT=
IMPERIA_AGENT_LLM_SELECTED=
IMPERIA_DEEPSEARCH_MAX_AGENT_OUTPUT_TOKENS=
IMPERIA_DEEPSEARCH_MAX_FINAL_OUTPUT_TOKENS=
```

### 3. Never commit `.env`

The `.gitignore` excludes `.env` at all levels. Verify with:

```bash
git status  # .env must not appear here
```

---

## Provider Fallback Summary

| Provider | Key Variable | Fallback |
|---|---|---|
| yfinance | None (no key needed) | Always available; warn on fetch failure |
| Twelve Data | `TWELVE_DATA_API_KEY` | Skip to FMP |
| FMP | `FINANCIAL_MODELING_PREP_API_KEY` or `FMP_API_KEY` | Skip to yfinance |
| EODHD | `EODHD_API_KEY` | Skip to yfinance |
| Finnhub | `FINNHUB_API_KEY` | Skip, warn |
| Alpha Vantage | `ALPHA_VANTAGE_API_KEY` | Skip, warn |
| FRED | `FRED_API_KEY` | Fall back to ETF/index proxies |
| SEC EDGAR | `SEC_USER_AGENT` | No key required; return empty filings with warning on fetch failure |
| Marketaux | `MARKETAUX_API_KEY` | Skip to FMP News |
| NewsAPI | `NEWS_API_KEY` | Skip to NewsData |
| NewsData | `NEWSDATA_API_KEY` | Skip to TheNewsAPI |
| TheNewsAPI | `THENEWSAPI_API_TOKEN` | Skip to Tavily |
| Tavily | `TAVILY_API_KEY` | Skip to yfinance news |
| DeepSeek | `DEEPSEEK_API_KEY` | Skip LLM refinement, use deterministic output |
| Anthropic | `ANTHROPIC_API_KEY` | Skip LLM refinement, use deterministic output |
| OpenAI | `OPENAI_API_KEY` | Skip LLM refinement, use deterministic output |
| Demo mode | `IMPERIA_DEMO_MODE=true` | Replace all providers with deterministic fixtures |

## Admin Endpoint

`GET /api/admin/providers` -- returns provider status (configured: true/false, purpose).

**Never returns:** key values, partial keys, key lengths, env file paths, or any secret data.

```json
{
  "providers": [
    {"name": "yfinance", "configured": true, "purpose": "quotes, profiles, fundamentals, news (free, no key)"},
    {"name": "Financial Modeling Prep", "configured": false, "purpose": "quotes, profiles, fundamentals"},
    ...
  ],
  "summary": {"total": 15, "configured": 1, "unconfigured": 14},
  "note": "Key values are never returned.",
  "not_investment_advice": true
}
```

---

## Security Rules

1. `.env` is excluded from git via `.gitignore` at project root and `backend/.gitignore`
2. `.env.example` (both root and backend) contains only blank variable names
3. API keys are read at runtime via `os.getenv()` -- never hard-coded
4. Error responses use a generic handler that strips stack traces and environment values
5. Tests always use `IMPERIA_DEMO_MODE=true` -- no live keys required for CI
6. `NEXT_PUBLIC_` prefix is used only for `API_URL` (not secret) -- frontend has no secrets
