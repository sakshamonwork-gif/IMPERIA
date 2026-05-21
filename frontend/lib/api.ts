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
  return apiFetch<StockSummary>(`/api/stock/${ticker}/summary`);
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
  return apiFetch<FundamentalsData>(`/api/stock/${ticker}/fundamentals`);
}

export async function getStockSentiment(
  ticker: string
): Promise<SentimentData> {
  return apiFetch<SentimentData>(`/api/stock/${ticker}/sentiment`);
}

export async function getStockEarnings(
  ticker: string
): Promise<EarningsData> {
  return apiFetch<EarningsData>(`/api/stock/${ticker}/earnings`);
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
