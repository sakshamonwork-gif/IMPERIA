// ─── Core primitives ──────────────────────────────────────────────────────────

export interface Citation {
  id: string;
  citation_id?: string;
  source_type: string;
  provider: string;
  label?: string;
  url?: string;
  published_at?: string;
  summary?: string;
}

export interface DataQuality {
  overall: "excellent" | "good" | "partial" | "poor" | "insufficient";
  providers_used?: string[];
  missing_sources?: string[];
  stale_sources?: string[];
  warnings?: string[];
  provider_warnings?: string[];
  auditor_notes?: string[];
  citation_coverage?: number;
  fabrication_risk?: "low" | "medium" | "high";
}

export interface MovementDriver {
  driver: string;
  direction: "bullish" | "bearish" | "neutral";
  magnitude: "large" | "moderate" | "small";
  citation_ids: string[];
  // Backend compat
  label?: string;
  summary?: string;
  evidence?: string[];
  citations?: string[];
}

export interface Scenario {
  label: string;
  summary: string;
  drivers: string[];
  citations: string[];
  // Legacy compat while old Fast Answer payloads age out.
  thesis?: string;
  key_factors?: string[];
  citation_ids?: string[];
}

// ─── Agent types ──────────────────────────────────────────────────────────────

export interface AgentOutput {
  agent_id: string;
  agent_name: string;
  task: string;
  status: "completed" | "failed" | "cached" | "skipped" | "llm_fallback";
  summary: string;
  key_findings: string[];
  confidence: number;
  citations?: string[];
  citation_ids?: string[];
  warnings: string[];
  reasoning_mode?: "deterministic" | "llm_reasoned" | "llm_failed";
  llm?: {
    used?: boolean;
    provider?: string | null;
    model?: string | null;
    prompt_version?: string | null;
    fallback_reason?: string | null;
  };
  guardrails?: {
    passed?: boolean;
    violations?: string[];
  };
  not_investment_advice: true;
}

export interface AgentTraceEvent {
  event: string;
  agent_id: string | null;
  agent_name: string | null;
  timestamp: string;
  message: string | null;
  duration_ms: number | null;
  error: string | null;
}

// ─── Fast Answer ──────────────────────────────────────────────────────────────

export interface FastAnswerResponse {
  mode: "fast";
  ticker: string;
  answer: string;
  key_takeaways: string[];
  movement_drivers: MovementDriver[];
  charts: Record<string, unknown>;
  risks: string[];
  scenarios: Scenario[];
  citations: Citation[];
  follow_up_questions: string[];
  data_quality: DataQuality;
  warnings: string[];
  not_investment_advice: true;
}

// ─── Deep Research ────────────────────────────────────────────────────────────

export interface DeepResearchResponse {
  mode: "deep";
  research_id: string;
  ticker: string;
  company_name?: string;
  question?: string;
  executive_summary: string;
  direct_answer?: string;
  answer?: string;
  what_happened?: string;
  price_action?: string;
  news_catalysts?: Array<{
    label?: string;
    summary?: string;
    evidence?: string[];
    citations?: string[];
  }>;
  fundamentals_context?: string;
  macro_context?: string;
  earnings_context?: string;
  filings_context?: string;
  key_drivers?: MovementDriver[];
  agent_outputs: Record<string, AgentOutput>;
  agent_trace: AgentTraceEvent[];
  bull_case: Scenario | null;
  base_case: Scenario | null;
  bear_case: Scenario | null;
  risks: string[];
  what_to_watch_next: string[];
  citations: Citation[];
  data_quality: DataQuality;
  follow_up_questions?: string[];
  warnings: string[];
  not_investment_advice: true;
}

// ─── Research job ─────────────────────────────────────────────────────────────

export interface ResearchJob {
  job_id: string;
  ticker: string;
  question: string;
  status: "pending" | "running" | "completed" | "failed";
  events: StreamEvent[];
  result: DeepResearchResponse | null;
  error: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface StreamEvent {
  event: string;
  agent_id?: string;
  agent_name?: string;
  timestamp?: string;
  message?: string;
}

// ─── Stock / Market ───────────────────────────────────────────────────────────

export interface ChartPoint {
  date: string;
  close: number;
  volume?: number;
}

export interface StockSummary {
  ticker: string;
  company_name: string;
  exchange?: string;
  sector?: string;
  industry?: string;
  price?: number;
  change_pct?: number;
  market_cap?: number;
  pe_ratio?: number;
  week_52_high?: number;
  week_52_low?: number;
  not_investment_advice: true;
  warnings?: string[];
}

export interface NewsItem {
  headline: string;
  title?: string;
  source?: string;
  published_at?: string;
  url?: string;
  summary?: string;
}

export interface FundamentalsData {
  ticker: string;
  revenue?: number;
  net_income?: number;
  eps?: number;
  pe_ratio?: number;
  pb_ratio?: number;
  debt_to_equity?: number;
  roe?: number;
  gross_margin?: number;
  not_investment_advice: true;
  warnings?: string[];
}

export interface SentimentData {
  ticker: string;
  overall_score?: number;
  news_score?: number;
  social_score?: number;
  analyst_score?: number;
  not_investment_advice: true;
  warnings?: string[];
}

export interface EarningsData {
  ticker: string;
  next_earnings_date?: string;
  last_eps_actual?: number;
  last_eps_estimate?: number;
  history?: Array<{
    period: string;
    eps_actual?: number;
    eps_estimate?: number;
  }>;
  not_investment_advice: true;
  warnings?: string[];
}

export interface FilingsData {
  ticker: string;
  filings?: Array<{
    type: string;
    filed_at?: string;
    description?: string;
    url?: string;
  }>;
  not_investment_advice: true;
  warnings?: string[];
}

export interface MarketSummary {
  indices: Record<string, { price?: number; change_pct?: number }>;
  macro: Record<string, unknown>;
  not_investment_advice: true;
  warnings?: string[];
}

// ─── Compare ──────────────────────────────────────────────────────────────────

export interface CompareResponse {
  tickers: string[];
  summary: string;
  comparisons: Array<{
    dimension: string;
    values: Record<string, string>;
  }>;
  citations: Citation[];
  not_investment_advice: true;
  warnings?: string[];
}

// ─── Screener ─────────────────────────────────────────────────────────────────

export interface ScreenerResult {
  ticker: string;
  company: string;
  sector?: string;
  market_cap?: number;
  pe_ratio?: number;
  revenue_growth?: number;
  gross_margin?: number;
  match_reason: string;
}

export interface ScreenerResponse {
  query: string;
  results: ScreenerResult[];
  not_investment_advice: true;
  warnings?: string[];
}

// ─── Watchlist ────────────────────────────────────────────────────────────────

export interface WatchlistEntry {
  ticker: string;
  added_at: string;
}

export interface WatchlistResponse {
  watchlist: WatchlistEntry[];
  count: number;
  note: string;
}

// ─── Chat API union ───────────────────────────────────────────────────────────

export interface FallbackResponse {
  mode: "fallback";
  ticker: string | null;
  company_name?: string;
  question?: string;
  answer: string;
  key_takeaways: string[];
  what_to_verify: string[];
  data_gaps: string[];
  risks: string[];
  follow_up_questions: string[];
  warnings: string[];
  citations: Citation[];
  data_quality: DataQuality;
  not_investment_advice: true;
}

export type ChatResponse = FastAnswerResponse | DeepResearchResponse | FallbackResponse;
