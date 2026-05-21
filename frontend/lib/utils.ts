import type { AgentOutput } from "./types";

// ─── Agent display names ──────────────────────────────────────────────────────

const AGENT_DISPLAY_NAMES: Record<string, string> = {
  price_action: "Price Action Agent",
  news_event: "News Agent",
  market_context: "Macro & Market Agent",
  sentiment: "Sentiment Agent",
  fundamentals: "Fundamentals Agent",
  valuation: "Valuation Agent",
  earnings: "Earnings Agent",
  sec_filings: "Filings Agent",
  insider_institutional: "Insider & Institutional Agent",
  research_factors: "Research Factors Agent",
  risk: "Risk Agent",
  balanced_thesis: "Scenario Agent",
  research_synthesizer: "Final Report Agent",
  evidence_auditor: "Evidence Auditor",
};

export function agentDisplayName(agentId: string): string {
  return AGENT_DISPLAY_NAMES[agentId] ?? agentId.replace(/_/g, " ");
}

// Deep Search agent execution order (1-14)
const AGENT_ORDER = [
  "price_action",
  "news_event",
  "market_context",
  "sentiment",
  "fundamentals",
  "earnings",
  "sec_filings",
  "valuation",
  "insider_institutional",
  "research_factors",
  "risk",
  "balanced_thesis",
  "research_synthesizer",
  "evidence_auditor",
];

export function sortedAgentEntries(
  outputs: Record<string, AgentOutput>
): [string, AgentOutput][] {
  const ordered = AGENT_ORDER.filter((id) => id in outputs).map(
    (id) => [id, outputs[id]] as [string, AgentOutput]
  );
  const extra = Object.entries(outputs).filter(
    ([id]) => !AGENT_ORDER.includes(id)
  );
  return [...ordered, ...extra];
}

// ─── Number / currency formatting ─────────────────────────────────────────────

export function fmtPrice(n: number | null | undefined): string {
  if (n == null) return "--";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(n);
}

export function fmtPct(n: number | null | undefined): string {
  if (n == null) return "--";
  const sign = n >= 0 ? "+" : "";
  return `${sign}${n.toFixed(2)}%`;
}

export function fmtMarketCap(n: number | null | undefined): string {
  if (n == null) return "--";
  if (n >= 1e12) return `$${(n / 1e12).toFixed(2)}T`;
  if (n >= 1e9) return `$${(n / 1e9).toFixed(2)}B`;
  if (n >= 1e6) return `$${(n / 1e6).toFixed(2)}M`;
  return `$${n.toLocaleString()}`;
}

export function fmtNumber(n: number | null | undefined, decimals = 2): string {
  if (n == null) return "--";
  return n.toFixed(decimals);
}

// ─── Date formatting ──────────────────────────────────────────────────────────

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "--";
  try {
    return new Date(iso).toLocaleDateString("en-US", {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  } catch {
    return iso;
  }
}

export function fmtRelativeTime(iso: string | null | undefined): string {
  if (!iso) return "";
  try {
    const diff = Date.now() - new Date(iso).getTime();
    const mins = Math.floor(diff / 60000);
    if (mins < 1) return "just now";
    if (mins < 60) return `${mins}m ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24) return `${hrs}h ago`;
    const days = Math.floor(hrs / 24);
    return `${days}d ago`;
  } catch {
    return "";
  }
}

// ─── Data quality helpers ─────────────────────────────────────────────────────

export function qualityColor(
  overall: string
): string {
  switch (overall) {
    case "excellent": return "text-emerald-400";
    case "good": return "text-green-400";
    case "partial": return "text-yellow-400";
    case "poor": return "text-orange-400";
    default: return "text-red-400";
  }
}

export function qualityBadgeColor(overall: string): string {
  switch (overall) {
    case "excellent": return "bg-emerald-900/60 text-emerald-300 border-emerald-700";
    case "good": return "bg-green-900/60 text-green-300 border-green-700";
    case "partial": return "bg-yellow-900/60 text-yellow-300 border-yellow-700";
    case "poor": return "bg-orange-900/60 text-orange-300 border-orange-700";
    default: return "bg-red-900/60 text-red-300 border-red-700";
  }
}

// ─── Ticker parsing ────────────────────────────────────────────────────────────

/** Extract a probable ticker from a free-text question. */
export function extractTicker(question: string): string | undefined {
  // Match standalone uppercase 1-5 letter words (common ticker format)
  const m = question.match(/\b([A-Z]{1,5})\b/);
  return m ? m[1] : undefined;
}

// ─── Change percentage color ──────────────────────────────────────────────────

export function changeColor(pct: number | null | undefined): string {
  if (pct == null) return "text-zinc-400";
  if (pct > 0) return "text-emerald-400";
  if (pct < 0) return "text-red-400";
  return "text-zinc-400";
}
