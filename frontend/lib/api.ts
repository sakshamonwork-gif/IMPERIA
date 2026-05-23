/**
 * api.ts -- the ONLY place in the frontend that calls backend endpoints.
 *
 * Frontend rules:
 * - Never import yfinance, SEC, FRED, Finnhub, OpenAI, Anthropic, or any provider SDK.
 * - All data flows: Frontend -> FastAPI backend -> Providers
 * - Every response includes not_investment_advice: true (enforced by backend schemas).
 */

import type {
  ChatResponse,
  ResearchJob,
  StockSummary,
  ChartPoint,
  NewsItem,
  FundamentalsData,
  SentimentData,
  EarningsData,
  FilingsData,
  MarketSummary,
  CompareResponse,
  ScreenerResponse,
  WatchlistResponse,
  WatchlistEntry,
} from "./types";

// Base URL -- set NEXT_PUBLIC_API_URL in .env.local for production.
// Defaults to the FastAPI dev server.
const BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

// ─── Internal fetch helper ────────────────────────────────────────────────────

async function apiFetch<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`API ${res.status} ${res.statusText}: ${body}`);
  }
  return res.json() as Promise<T>;
}

// ─── Chat ─────────────────────────────────────────────────────────────────────

export interface ChatRequest {
  question: string;
  ticker?: string;
  mode: "fast" | "deep" | "deep_search";
  time_window?: string;
}

export async function postChat(req: ChatRequest): Promise<ChatResponse> {
  return apiFetch<ChatResponse>("/api/chat", {
    method: "POST",
    body: JSON.stringify(req),
  });
}

// ─── Research jobs ────────────────────────────────────────────────────────────

export interface ResearchRequest {
  ticker: string;
  question?: string;
  time_window?: string;
}

export async function createResearchJob(
  req: ResearchRequest
): Promise<ResearchJob> {
  return apiFetch<ResearchJob>("/api/research", {
    method: "POST",
    body: JSON.stringify(req),
  });
}

export async function getResearchJob(jobId: string): Promise<ResearchJob> {
  return apiFetch<ResearchJob>(`/api/research/${jobId}`);
}

export async function getResearchStream(
  jobId: string
): Promise<{ events: ResearchJob["events"] }> {
  return apiFetch<{ events: ResearchJob["events"] }>(
    `/api/research/${jobId}/stream`
  );
}

// ─── Stock endpoints ──────────────────────────────────────────────────────────

export async function getStockSummary(ticker: string): Promise<StockSummary> {
  const res = await apiFetch<{
    ticker: string;
    quote?: {
      price?: number;
      change_pct?: number;
      market_cap?: number;
      exchange?: string;
    };
    profile?: {
      name?: string;
      company_name?: string;
      exchange?: string;
      sector?: string;
      industry?: string;
      market_cap?: number;
    };
    warnings?: string[];
  }>(`/api/stock/${ticker}/summary`);
  return {
    ticker: res.ticker,
    company_name: res.profile?.name || res.profile?.company_name || "",
    exchange: res.profile?.exchange || res.quote?.exchange,
    sector: res.profile?.sector,
    industry: res.profile?.industry,
    price: res.quote?.price,
    change_pct: res.quote?.change_pct,
    market_cap: res.quote?.market_cap || res.profile?.market_cap,
    warnings: res.warnings,
    not_investment_advice: true,
  };
}

export async function getStockChart(
  ticker: string,
  window?: string
): Promise<{ ticker: string; window: string; points: ChartPoint[]; warnings?: string[] }> {
  const q = window ? `?window=${window}` : "";
  return apiFetch(`/api/stock/${ticker}/chart${q}`);
}

export async function getStockNews(
  ticker: string
): Promise<{ ticker: string; news: NewsItem[]; warnings?: string[] }> {
  return apiFetch(`/api/stock/${ticker}/news`);
}

export async function getStockFundamentals(
  ticker: string
): Promise<FundamentalsData> {
  const res = await apiFetch<{
    ticker: string;
    fundamentals?: {
      revenue?: number;
      net_income?: number;
      eps?: number;
      pe_ratio?: number;
      pb_ratio?: number;
      debt_to_equity?: number;
      roe?: number;
      gross_margin?: number;
    };
    warnings?: string[];
  }>(`/api/stock/${ticker}/fundamentals`);
  return {
    ticker: res.ticker,
    revenue: res.fundamentals?.revenue,
    net_income: res.fundamentals?.net_income,
    eps: res.fundamentals?.eps,
    pe_ratio: res.fundamentals?.pe_ratio,
    pb_ratio: res.fundamentals?.pb_ratio,
    debt_to_equity: res.fundamentals?.debt_to_equity,
    roe: res.fundamentals?.roe,
    gross_margin: res.fundamentals?.gross_margin,
    warnings: res.warnings,
    not_investment_advice: true,
  };
}

export async function getStockSentiment(
  ticker: string
): Promise<SentimentData> {
  const res = await apiFetch<{
    ticker: string;
    sentiment?: {
      overall_score?: number;
      news_score?: number;
      social_score?: number;
      analyst_score?: number;
    };
    warnings?: string[];
  }>(`/api/stock/${ticker}/sentiment`);
  return {
    ticker: res.ticker,
    overall_score: res.sentiment?.overall_score,
    news_score: res.sentiment?.news_score,
    social_score: res.sentiment?.social_score,
    analyst_score: res.sentiment?.analyst_score,
    warnings: res.warnings,
    not_investment_advice: true,
  };
}

export async function getStockEarnings(
  ticker: string
): Promise<EarningsData> {
  const res = await apiFetch<{
    ticker: string;
    earnings?: {
      next_earnings_date?: string;
      last_eps_actual?: number;
      last_eps_estimate?: number;
      history?: Array<{
        period: string;
        eps_actual?: number;
        eps_estimate?: number;
      }>;
    };
    warnings?: string[];
  }>(`/api/stock/${ticker}/earnings`);
  return {
    ticker: res.ticker,
    next_earnings_date: res.earnings?.next_earnings_date,
    last_eps_actual: res.earnings?.last_eps_actual,
    last_eps_estimate: res.earnings?.last_eps_estimate,
    history: res.earnings?.history,
    warnings: res.warnings,
    not_investment_advice: true,
  };
}

export async function getStockFilings(
  ticker: string
): Promise<FilingsData> {
  return apiFetch<FilingsData>(`/api/stock/${ticker}/filings`);
}

// ─── Market ───────────────────────────────────────────────────────────────────

export async function getMarketSummary(): Promise<MarketSummary> {
  return apiFetch<MarketSummary>("/api/market/summary");
}

// ─── Compare ──────────────────────────────────────────────────────────────────

export async function postCompare(
  tickers: string[],
  question?: string
): Promise<CompareResponse> {
  return apiFetch<CompareResponse>("/api/compare", {
    method: "POST",
    body: JSON.stringify({ tickers, question }),
  });
}

// ─── Screener ─────────────────────────────────────────────────────────────────

export async function postScreener(
  query: string,
  max_results?: number
): Promise<ScreenerResponse> {
  return apiFetch<ScreenerResponse>("/api/screener/nl", {
    method: "POST",
    body: JSON.stringify({ query, max_results }),
  });
}

// ─── Watchlist ────────────────────────────────────────────────────────────────

export async function getWatchlist(): Promise<WatchlistResponse> {
  return apiFetch<WatchlistResponse>("/api/watchlist");
}

export async function addToWatchlist(
  ticker: string
): Promise<{ added: WatchlistEntry }> {
  return apiFetch<{ added: WatchlistEntry }>("/api/watchlist", {
    method: "POST",
    body: JSON.stringify({ ticker }),
  });
}

export async function removeFromWatchlist(
  ticker: string
): Promise<{ removed: string }> {
  return apiFetch<{ removed: string }>(`/api/watchlist/${ticker}`, {
    method: "DELETE",
  });
}
