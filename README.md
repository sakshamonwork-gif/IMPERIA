# IMPERIA-clean

Research-only AI finance intelligence for normal investors.

## What is IMPERIA?

IMPERIA answers stock research questions with cited, evidence-backed responses.
It is not a trading bot, portfolio manager, or buy/sell signal service.

## Two Research Modes

**Fast Answer** -- Quick, evidence-first response with chart, news, fundamentals, sentiment, risks, and scenarios.

**Deep Search** -- Full specialized-agent research mission across 14 expert agents: News, Price Action, Fundamentals, Valuation, Filings, Earnings, Macro, Sentiment, Risk, Scenario, Insider, Research Factors, Final Report, and Evidence Auditor.

## Setup

```bash
cp .env.example .env
# Fill in only the keys you have
```

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn api:app --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

### Tests

```bash
cd backend
python -m pytest tests/
```

## Disclaimer

IMPERIA is an educational research tool. It is not financial advice,
not an investment recommendation, and not a trading instruction.
Every response includes `not_investment_advice: true`.
