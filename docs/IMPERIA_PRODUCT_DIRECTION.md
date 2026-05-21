# IMPERIA Product Direction

## What IMPERIA Is

IMPERIA is a research-only AI finance intelligence tool for normal investors.

A normal investor opens IMPERIA, types a question like "Why is NVDA moving today?",
and receives a cited, evidence-backed answer with:

- A clear written answer
- Key takeaways
- A price chart
- Movement drivers
- News evidence
- Macro and market context
- Sentiment snapshot
- Fundamentals snapshot
- Risks
- Bull, base, and bear scenarios
- Source citations
- Follow-up research questions
- A disclaimer: `not_investment_advice: true`

## What IMPERIA Is Not

- Not a trading bot
- Not a portfolio manager
- Not a buy/sell signal service
- Not a generic chatbot
- Not a generic finance dashboard
- Not a brokerage
- Not a financial advisor

---

## Two Research Modes

### 1. Fast Answer (default)

Fast Answer delivers quick, evidence-first research responses without
running the full specialized-agent pipeline.

Fast Answer is:
- Quick (< 3 seconds target)
- Evidence-first (data collected before synthesis)
- Cache-friendly (TTL-based SQLite caching)
- Citation-backed (every source is cited)
- Structured (typed response schema)
- Normal-investor friendly (plain language)

Fast Answer must NOT run the full expert-agent runtime.
Fast Answer may use lightweight LLM synthesis after evidence collection.

### 2. Deep Search (flagship)

Deep Search is a full specialized-agent research mission.

Deep Search is:
- Comprehensive (all 14 specialized agents)
- Evidence-first (providers called before agents)
- Cited (every agent cites sources)
- Audited (Evidence Auditor validates quality)
- Structured (typed DeepResearchResponse schema)

Deep Search pipeline (non-negotiable):

```
user question
  -> ticker resolver          (resolve company names to ticker symbols)
  -> query router             (classify intent, select agents)
  -> evidence collection      (all providers: market, news, filings, earnings, macro, sentiment)
  -> evidence bundle          (structured bundle passed to all agents)
  -> specialized agents       (14 agents run in sequence)
  -> thesis / scenario layer  (balanced_thesis / Scenario Agent)
  -> research synthesizer     (Final Report Agent -- produces narrative)
  -> evidence auditor         (Evidence Auditor -- validates citations and data quality)
  -> final cited report
```

Deep Search is NEVER just: `question -> LLM -> answer`

---

## Specialized Agents (14)

User-facing friendly names:

| Agent | Role |
|---|---|
| Price Action Agent | Explains price and volume movement |
| News Agent | Analyzes recent news, catalysts, and events |
| Macro & Market Agent | FRED, sector, index, VIX, peer context |
| Sentiment Agent | News, price, Polymarket, analyst consensus signals |
| Fundamentals Agent | Revenue, margins, balance sheet, cash flow |
| Valuation Agent | P/E, PEG, multiples -- no price targets |
| Earnings Agent | Earnings history, next quarter context |
| Filings Agent | SEC 10-K/10-Q/8-K, Form 4, 13-F |
| Risk Agent | Business, financial, regulatory, macro risks |
| Scenario Agent | Bull, base, and bear research cases |
| Insider & Institutional Agent | Form 4 and 13-F signals |
| Research Factors Agent | Educational factors to investigate further |
| Final Report Agent | Synthesizes all upstream outputs into a cited narrative |
| Evidence Auditor | Audits citation coverage, data quality, and advice language |

---

## Target Users

Normal investors -- people who:
- Are not professional traders
- Do not want raw financial data dumps
- Do want cited, understandable research
- Are doing their own due diligence, not taking trading orders

---

## Deferred Features (Not MVP)

- Portfolio tracking
- Holdings management
- Cost basis tracking
- Allocation advice
- Account linking
- Brokerage integration
- Trade execution
- Personalized portfolio analysis

Watchlist is allowed in MVP.

---

## Research Language Rules

Never use:
- "buy" / "sell" / "hold" in advisory context
- "strong buy" / "strong sell"
- "guaranteed"
- "risk-free"
- "you should..."
- "recommendation: buy/sell"
- "increase your position"
- "reduce your position"
- "change your allocation"

Always use:
- "factors to watch"
- "evidence suggests"
- "could support" / "could pressure"
- "bull case" / "base case" / "bear case"
- "risks include"
- "uncertainty around"
- "research-only"
- "not investment advice"

---

## Disclosure

Every user-facing research response includes:

```json
{
  "not_investment_advice": true
}
```

This field is enforced at the schema level (`Literal[True] = True`) and
cannot be overridden or set to `false`.

If a user asks for direct investment advice, IMPERIA reframes:

> "I can't tell you whether to buy or sell. I can help you compare the
> evidence, risks, valuation, recent events, and scenarios for this stock."

---

## Frontend Architecture

- Next.js (App Router)
- Tailwind CSS
- Recharts for price and scenario charts
- Server-sent events (SSE) for Deep Search streaming progress
- Frontend only calls the FastAPI backend -- never external data providers directly

## Backend Architecture

- FastAPI + Python 3.11+
- Pydantic v2 for request/response validation
- SQLite cache (primary) + Redis (optional)
- Provider-neutral LLM abstraction (DeepSeek, Anthropic, OpenAI, OpenAI-compatible)
- Demo mode for offline/testing operation
