# IMPERIA Deep Search -- Agent Architecture

## Overview

Deep Search produces a fully cited, multi-perspective research report
on a stock or market topic. It is never a generic LLM call. Every Deep
Search request runs through the full 14-agent pipeline before any text
reaches the user.

---

## The Deep Search Invariant

```
user question
  -> ticker resolver
  -> query router
  -> evidence collection   (EvidenceService -- no agents)
  -> evidence bundle
  -> 14 specialized agents (ExpertAgentRuntime)
      -> deterministic evidence extraction
      -> strict schema adaptation
      -> optional per-agent JSON reasoning
      -> citation and guardrail validation
      -> deterministic fallback on failure
  -> thesis / scenario layer
  -> Research Synthesizer Agent  (second-to-last)
  -> Evidence Auditor            (always last, always deterministic)
  -> final cited user-facing report
```

Deep Search must **never** be:

```
user question -> generic LLM call -> answer
```

This invariant is enforced at three levels:

1. `EvidenceService` -- never imports or calls `ExpertAgentRuntime`
2. `ExpertAgentRuntime.run()` -- always runs all 14 agents before returning
3. `evidence_auditor_agent` -- always runs last, checks the synthesizer output for fabrications

---

## Agent Execution Order

| # | Agent ID | User-Facing Name | When it runs |
|---|---|---|---|
| 1 | `price_action` | Price Action Agent | First -- immediate market signal |
| 2 | `news_event` | News Agent | Headline catalysts |
| 3 | `market_context` | Macro & Market Agent | Macro and sector backdrop |
| 4 | `sentiment` | Sentiment Agent | Market/social sentiment |
| 5 | `fundamentals` | Fundamentals Agent | Financial metrics |
| 6 | `earnings` | Earnings Agent | Earnings history and catalysts |
| 7 | `sec_filings` | Filings Agent | Regulatory disclosures |
| 8 | `valuation` | Valuation Agent | Valuation multiples |
| 9 | `insider_institutional` | Insider & Institutional Agent | Insider/institutional activity |
| 10 | `research_factors` | Research Factors Agent | Cross-agent gap analysis |
| 11 | `risk` | Risk Agent | Top material risks |
| 12 | `balanced_thesis` | Scenario Agent | Bull/bear/base scenario framework |
| 13 | `research_synthesizer` | Final Report Agent | Structured claim synthesis |
| 14 | `evidence_auditor` | Evidence Auditor | Quality audit (always deterministic) |

---

## Agent V2 Architecture

Phase 9 upgrades each specialist from a loose deterministic module into a
validated research-agent contract:

```
deterministic extraction
  -> strict Pydantic schema
  -> scoped evidence packet
  -> optional LLM JSON reasoning
  -> schema validation
  -> citation validation
  -> no-investment-advice guardrails
  -> deterministic fallback if anything fails
```

New internal modules:

| Module | Purpose |
|---|---|
| `schemas/agents.py` | Strict internal output schemas for all 14 agents |
| `core/agents/specs.py` | `AgentSpec` registry: schema, task, source scope, LLM eligibility |
| `core/agents/adapters.py` | Converts deterministic outputs into strict schemas |
| `core/agents/evidence_packets.py` | Builds minimal agent-scoped evidence packets |
| `core/agents/validation.py` | Citation and no-investment-advice validation |

The schema layer never calls providers or LLMs. Evidence packets include only
agent-relevant fields and citation IDs. News packets include title, snippet,
publisher, URL, timestamp, and citation ID; they do not include full article text.

## Agent Contract

Every agent is a **pure function** with this signature:

```python
def run(
    bundle: dict[str, Any],
    upstream: dict[str, dict[str, Any]] | None,
) -> dict[str, Any]:
    ...
```

- `bundle` -- normalized evidence dict built from `EvidenceBundle` by `_bundle_to_dict()`
- `upstream` -- cumulative outputs from all previously-run agents in this pipeline
- Returns a structured output dict; always includes `not_investment_advice: True`

Agents **never**:
- Import or call the LLM directly
- Access live market data
- Call each other directly
- Read environment variables

---

## Shared Helpers (`core/agents/shared.py`)

### `citation_ids(bundle, *groups) -> list[str]`

Returns citation IDs from the bundle, optionally filtered by source group:

```python
citation_ids(bundle)             # all citation IDs
citation_ids(bundle, "news")     # news citation IDs only
citation_ids(bundle, "market_data")  # market/quote citation IDs
```

Supported group names: `news`, `market_data`, `market`, `fundamentals`,
`macro`, `sec_filing`, `filings`, `earnings`, `sentiment`, `insider`, `profile`.

### `output(*, agent_name, bundle, task, summary, ...) -> dict`

Builds a structured agent output dict. Always sets `not_investment_advice=True`.

---

## Optional LLM Reasoning

LLM reasoning is optional and controlled by `IMPERIA_AGENT_LLM_REFINEMENT`.
Deep Search does not depend on LLM availability.

| Value | Behavior |
|---|---|
| `synthesis_only` (default) | Only `research_synthesizer` may attempt LLM reasoning |
| `selected` | Only comma-separated IDs in `IMPERIA_AGENT_LLM_SELECTED` may attempt LLM reasoning |
| `all` | All eligible analytical agents may attempt LLM reasoning |
| `none` | No LLM calls; every output is deterministic |

### Rules

- `evidence_auditor` is never sent to an LLM, even in `all` or `selected`
- Every LLM result must be valid JSON and match the agent schema
- Every material claim must cite allowed citation IDs
- Unknown citation IDs cause deterministic fallback
- Direct advice language causes deterministic fallback
- Empty, malformed, markdown-wrapped, or schema-invalid responses fall back
- If no LLM key is configured, all agents run deterministically without error

Fallback outputs are explicit and safe:

```json
{
  "status": "llm_fallback",
  "reasoning_mode": "llm_failed",
  "llm": {"used": false, "fallback_reason": "safe_reason"},
  "not_investment_advice": true
}
```

Safe metadata may be exposed to the frontend: `reasoning_mode`, `llm.used`,
`llm.provider`, `llm.model`, `llm.prompt_version`, `llm.fallback_reason`,
`guardrails.passed`, safe guardrail violations, status, and warnings.

Never expose prompts, raw model output, chain-of-thought, evidence packets,
provider raw payloads, stack traces, env values, or API keys.

---

## Evidence Auditor

The `evidence_auditor` agent is the final quality gate. It always runs last
and **always runs deterministically** regardless of LLM configuration.

It checks:

| Check | What it detects |
|---|---|
| Citation fabrication | Structured citation fields or `[cit:ID]` references absent from the evidence bundle |
| Advice language | Direct action/advice phrases while allowing source-attributed analyst labels, buybacks, and insider-purchase wording |
| Provider failures | Data sources that failed or were unconfigured |
| NIA flag | Whether `not_investment_advice=True` is present in synthesizer output |

### Audit outcomes

| `recommended_action` | Meaning |
|---|---|
| `release` | Report passed all checks -- safe to deliver |
| `redact_and_release` | Minor issues -- redaction recommended before delivery |
| `reject_and_regenerate` | Fabrications or advice language detected -- do not deliver |

---

## ExpertAgentRuntime

`ExpertAgentRuntime` in `backend/tradingagents/core/research/expert_agent_runtime.py`
orchestrates the full pipeline.

```python
runtime = ExpertAgentRuntime()
result = runtime.run(
    question="Why is AAPL up today?",
    ticker="AAPL",
    company_name="Apple Inc.",
    intent="price_movement",
    evidence_bundle=bundle,   # EvidenceBundle from EvidenceService
    emit_event=callback,      # optional SSE progress callback
)
```

### Result shape

```python
{
    "ticker": "AAPL",
    "company_name": "Apple Inc.",
    "question": "...",
    "intent": "price_movement",
    "agent_outputs": {agent_id: output_dict, ...},  # 14 entries
    "agent_trace": [trace_event, ...],
    "final_report": {...},    # research_synthesizer output
    "audit_result": {...},    # evidence_auditor output
    "data_quality": "good",  # from auditor
    "warnings": [...],
    "citations": [...],
    "not_investment_advice": True,
}
```

---

## Deterministic Fallback

If no LLM key is configured:

- All 14 agents run deterministically from evidence data alone
- The pipeline never crashes or skips agents
- Agent outputs are structurally identical to LLM-refined outputs
- The only difference is prose quality (factual content is identical)

This means IMPERIA is fully functional in offline / no-key mode.

---

## Forbidden Patterns

These patterns violate the Deep Search invariant and must never appear:

```python
# WRONG: bypasses all 14 agents
result = llm_client.complete(f"Research {ticker}: {question}")

# WRONG: skips evidence_auditor
agents = ["price_action", ..., "research_synthesizer"]  # no evidence_auditor

# WRONG: evidence_auditor gets LLM refinement
if agent_id == "evidence_auditor":
    result = _apply_agent_reasoning(...)

# WRONG: EvidenceService calls ExpertAgentRuntime
from tradingagents.core.research.expert_agent_runtime import ExpertAgentRuntime
bundle = ExpertAgentRuntime().run(...)  # must NOT appear in evidence_service.py
```
