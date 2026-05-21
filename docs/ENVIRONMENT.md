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
| `DEEPSEEK_API_KEY` | No | DeepSeek API key. Alternative LLM provider. |
| `Deepseek_API_KEY` | No | Alias for `DEEPSEEK_API_KEY` (case variant, checked as fallback). |
| `LLM_PROVIDER` | No | Explicit LLM provider: `anthropic`, `openai`, or `deepseek`. Auto-detected from keys if unset. |
| `LLM_API_KEY` | No | Generic API key when `LLM_PROVIDER` is set explicitly. |
| `LLM_BASE_URL` | No | Custom base URL (e.g. for self-hosted models or API proxies). |
| `LLM_MODEL` | No | Explicit model name override. Defaults to provider-appropriate model. |

**LLM refinement behavior:**

- `IMPERIA_AGENT_LLM_REFINEMENT=synthesis_only` (default) -- only the Research Synthesizer Agent prose is LLM-refined
- `IMPERIA_AGENT_LLM_REFINEMENT=all` -- all 14 agent outputs may be LLM-refined
- `IMPERIA_AGENT_LLM_REFINEMENT=none` -- all agents run deterministically, no LLM calls
- If no LLM key is configured, refinement is silently skipped (deterministic output is used)
- LLM provider priority: DeepSeek -> Anthropic -> OpenAI (first configured key wins)
- DeepSeek default model: `deepseek-v4-pro` (full) / `deepseek-v4-flash` (fast refinement)

### Market Data Providers

| Variable | Required | Description |
|---|---|---|
| `FINANCIAL_MODELING_PREP_API_KEY` | No | FMP API key. Primary source for quotes, profiles, and fundamentals. |
| `TWELVE_DATA_API_KEY` | No | Twelve Data API key. Primary source for real-time quotes. |
| `EODHD_API_KEY` | No | EODHD API key. Quote and fundamentals fallback. |
| `FINNHUB_API_KEY` | No | Finnhub API key. Quote fallback. |
| `ALPHA_VANTAGE_API_KEY` | No | Alpha Vantage API key. Quote fallback. |

**Quote fallback chain:** Twelve Data -> yfinance -> Finnhub -> Alpha Vantage -> empty with warning

**Profile/fundamentals chain:** FMP -> EODHD -> yfinance -> empty with warning

### Macro Data

| Variable | Required | Description |
|---|---|---|
| `FRED_API_KEY` | No | FRED (Federal Reserve Economic Data) API key. 9 macro series. Falls back gracefully if unset. |

**FRED series (Phase 7):** fed_funds_rate, cpi_yoy, unemployment, ten_year_yield, two_year_yield, gdp_growth, core_pce, retail_sales_yoy, consumer_sentiment

### News Providers

| Variable | Required | Description |
|---|---|---|
| `NEWS_API_KEY` | No | NewsAPI.org key. Primary news source. |
| `NEWSDATA_API_KEY` | No | NewsData.io key. News fallback. |
| `THENEWSAPI_API_TOKEN` | No | TheNewsAPI token. News fallback. |
| `TAVILY_API_KEY` | No | Tavily search API key. Web-search news enrichment and fallback. |

**News fallback chain:** NewsAPI -> NewsData -> TheNewsAPI -> Tavily -> yfinance news -> empty with warning

Articles from multiple providers are merged and deduplicated by URL.

**Provider fallback behavior:**

- All providers catch exceptions and return `{"warnings": [...]}` rather than raising
- Missing keys produce a warning in the response, not an error
- `IMPERIA_DEMO_MODE=true` substitutes deterministic fixtures for all providers -- no live API calls

### Application Configuration

| Variable | Required | Description |
|---|---|---|
| `IMPERIA_DEMO_MODE` | No | Set to `true` to run with deterministic demo fixtures. All tests use this. Never calls live APIs. Default: `false`. |
| `IMPERIA_AGENT_LLM_REFINEMENT` | No | Controls which agents receive LLM prose refinement. Values: `synthesis_only` (default), `all`, `none`. |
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
# Minimum for demo mode (no keys required):
IMPERIA_DEMO_MODE=true

# Minimum for live data:
FRED_API_KEY=your_fred_key   # free at https://fred.stlouisfed.org/docs/api/api_key.html

# For LLM-refined research synthesis (optional):
ANTHROPIC_API_KEY=your_anthropic_key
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
| Twelve Data | `TWELVE_DATA_API_KEY` | Skip to yfinance |
| FMP | `FINANCIAL_MODELING_PREP_API_KEY` | Skip to yfinance |
| EODHD | `EODHD_API_KEY` | Skip to yfinance |
| Finnhub | `FINNHUB_API_KEY` | Skip, warn |
| Alpha Vantage | `ALPHA_VANTAGE_API_KEY` | Skip, warn |
| FRED | `FRED_API_KEY` | Return empty macro dict with warning |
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
  "summary": {"total": 14, "configured": 1, "unconfigured": 13},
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
