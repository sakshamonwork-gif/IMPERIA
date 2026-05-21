"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { postScreener } from "@/lib/api";
import type { ScreenerResponse, ScreenerResult } from "@/lib/types";
import { fmtMarketCap, fmtNumber, fmtPct } from "@/lib/utils";

const SAMPLE_QUERIES = [
  "High growth tech stocks with positive earnings",
  "Dividend stocks with low P/E",
  "Beaten down value plays with strong balance sheets",
  "Small cap biotech with recent FDA approvals",
];

function ScreenerResultCard({
  result,
  onDeepSearch,
  onViewStock,
}: {
  result: ScreenerResult;
  onDeepSearch: (ticker: string) => void;
  onViewStock: (ticker: string) => void;
}) {
  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-4 space-y-3">
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <span className="text-sm font-bold text-white">{result.ticker}</span>
            {result.sector && (
              <span className="text-xs text-zinc-500 bg-zinc-800 rounded px-1.5 py-0.5">
                {result.sector}
              </span>
            )}
          </div>
          <p className="text-xs text-zinc-400 mt-0.5">{result.company}</p>
        </div>
        <div className="text-right shrink-0">
          {result.market_cap != null && (
            <p className="text-xs text-zinc-400">{fmtMarketCap(result.market_cap)}</p>
          )}
        </div>
      </div>

      {/* Key stats */}
      <div className="flex flex-wrap gap-3 text-xs">
        {result.pe_ratio != null && (
          <div>
            <span className="text-zinc-600">P/E </span>
            <span className="text-zinc-300 font-medium">{fmtNumber(result.pe_ratio)}</span>
          </div>
        )}
        {result.revenue_growth != null && (
          <div>
            <span className="text-zinc-600">Rev growth </span>
            <span className="text-zinc-300 font-medium">{fmtPct(result.revenue_growth * 100)}</span>
          </div>
        )}
        {result.gross_margin != null && (
          <div>
            <span className="text-zinc-600">Margin </span>
            <span className="text-zinc-300 font-medium">{fmtPct(result.gross_margin * 100)}</span>
          </div>
        )}
      </div>

      {/* Why matched */}
      {result.match_reason && (
        <p className="text-xs text-zinc-400 leading-relaxed">{result.match_reason}</p>
      )}

      {/* Actions */}
      <div className="flex gap-2 pt-1">
        <button
          onClick={() => onViewStock(result.ticker)}
          className="text-xs text-zinc-300 bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-1.5
                     hover:bg-zinc-700 hover:text-white transition-colors"
        >
          View stock
        </button>
        <button
          onClick={() => onDeepSearch(result.ticker)}
          className="flex items-center gap-1 text-xs text-indigo-300 bg-indigo-900/30 border border-indigo-800/60 rounded-lg px-3 py-1.5
                     hover:bg-indigo-800/40 hover:text-indigo-200 transition-colors"
        >
          <span>&#10024;</span> Deep Search
        </button>
      </div>
    </div>
  );
}

export default function ScreenerPage() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<ScreenerResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleScreen = async (q?: string) => {
    const finalQuery = (q ?? query).trim();
    if (!finalQuery) return;
    setError(null);
    setLoading(true);
    setResult(null);
    if (q) setQuery(q);
    try {
      const res = await postScreener(finalQuery);
      setResult(res);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Screener failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-zinc-950">
      <nav className="border-b border-zinc-800 bg-zinc-950/80 backdrop-blur sticky top-0 z-10">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 h-14 flex items-center gap-3">
          <Link href="/" className="text-zinc-500 hover:text-zinc-200 text-sm">&#8592; Home</Link>
          <span className="text-zinc-700">/</span>
          <span className="text-sm font-semibold text-white">Screener</span>
        </div>
      </nav>

      <main className="max-w-5xl mx-auto px-4 sm:px-6 py-8 space-y-6">
        <div className="space-y-1">
          <h1 className="text-xl font-bold text-white">Natural-Language Screener</h1>
          <p className="text-sm text-zinc-500">
            Describe the type of stocks you&apos;re researching. Not investment advice.
          </p>
        </div>

        {/* Input */}
        <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-4">
          <div>
            <label className="block text-xs text-zinc-500 mb-1">Describe what you&apos;re looking for</label>
            <div className="flex gap-3">
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleScreen()}
                placeholder="e.g. High growth tech stocks with positive earnings"
                disabled={loading}
                className="flex-1 bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-2 text-sm text-zinc-100
                           placeholder-zinc-500 focus:outline-none focus:border-indigo-600 disabled:opacity-50"
              />
              <button
                onClick={() => handleScreen()}
                disabled={loading || !query.trim()}
                className="shrink-0 flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium
                           bg-indigo-600 text-white hover:bg-indigo-500
                           disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
              >
                {loading ? (
                  <span className="inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                ) : "Screen"}
              </button>
            </div>
          </div>

          {/* Sample queries */}
          <div className="flex flex-wrap gap-2">
            {SAMPLE_QUERIES.map((q) => (
              <button
                key={q}
                onClick={() => handleScreen(q)}
                disabled={loading}
                className="text-xs text-zinc-400 bg-zinc-800/60 border border-zinc-700/60 rounded-full px-3 py-1.5
                           hover:text-zinc-200 hover:bg-zinc-800 transition-colors disabled:opacity-40"
              >
                {q}
              </button>
            ))}
          </div>
        </div>

        {error && (
          <div className="rounded-lg border border-red-900 bg-red-950/30 p-4 text-sm text-red-400">
            &#9888; {error}
          </div>
        )}

        {/* Results */}
        {result && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <p className="text-sm text-zinc-400">
                {result.results?.length ?? 0} results for &quot;{result.query}&quot;
              </p>
            </div>

            {result.warnings?.map((w, i) => (
              <p key={i} className="text-xs text-yellow-400">&#9888; {w}</p>
            ))}

            {!result.results?.length ? (
              <p className="text-sm text-zinc-500">No stocks matched this query.</p>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {result.results.map((r) => (
                  <ScreenerResultCard
                    key={r.ticker}
                    result={r}
                    onViewStock={(t) => router.push(`/stock/${t}`)}
                    onDeepSearch={(t) =>
                      router.push(`/research?ticker=${t}&q=Deep research on ${t}`)
                    }
                  />
                ))}
              </div>
            )}

            <p className="text-xs text-zinc-700 border-t border-zinc-800 pt-3">
              &#9432; Not investment advice. Research only. Screener is in early access.
            </p>
          </div>
        )}
      </main>
    </div>
  );
}
