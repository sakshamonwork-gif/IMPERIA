"use client";

import { useState } from "react";
import Link from "next/link";
import { postCompare } from "@/lib/api";
import type { CompareResponse } from "@/lib/types";
import CitationList from "@/components/common/CitationList";

export default function ComparePage() {
  const [tickerA, setTickerA] = useState("");
  const [tickerB, setTickerB] = useState("");
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleCompare = async () => {
    const tickers = [tickerA.trim().toUpperCase(), tickerB.trim().toUpperCase()].filter(Boolean);
    if (tickers.length < 2) {
      setError("Enter two ticker symbols to compare.");
      return;
    }
    setError(null);
    setLoading(true);
    setResult(null);
    try {
      const res = await postCompare(tickers, question.trim() || undefined);
      setResult(res);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Compare failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-zinc-950">
      <nav className="border-b border-zinc-800 bg-zinc-950/80 backdrop-blur sticky top-0 z-10">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 h-14 flex items-center gap-3">
          <Link href="/" className="text-zinc-500 hover:text-zinc-200 text-sm">&#8592; Home</Link>
          <span className="text-zinc-700">/</span>
          <span className="text-sm font-semibold text-white">Compare</span>
        </div>
      </nav>

      <main className="max-w-4xl mx-auto px-4 sm:px-6 py-8 space-y-6">
        <div className="space-y-1">
          <h1 className="text-xl font-bold text-white">Compare Stocks</h1>
          <p className="text-sm text-zinc-500">Side-by-side fundamental comparison. Not investment advice.</p>
        </div>

        {/* Input */}
        <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs text-zinc-500 mb-1">Ticker A</label>
              <input
                type="text"
                value={tickerA}
                onChange={(e) => setTickerA(e.target.value.toUpperCase())}
                placeholder="AAPL"
                maxLength={10}
                disabled={loading}
                className="w-full bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-2 text-sm text-zinc-100
                           placeholder-zinc-500 focus:outline-none focus:border-indigo-600 disabled:opacity-50"
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-500 mb-1">Ticker B</label>
              <input
                type="text"
                value={tickerB}
                onChange={(e) => setTickerB(e.target.value.toUpperCase())}
                placeholder="MSFT"
                maxLength={10}
                disabled={loading}
                className="w-full bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-2 text-sm text-zinc-100
                           placeholder-zinc-500 focus:outline-none focus:border-indigo-600 disabled:opacity-50"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs text-zinc-500 mb-1">Focus question (optional)</label>
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Which is better for long-term revenue growth?"
              disabled={loading}
              className="w-full bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-2 text-sm text-zinc-100
                         placeholder-zinc-500 focus:outline-none focus:border-indigo-600 disabled:opacity-50"
            />
          </div>
          <button
            onClick={handleCompare}
            disabled={loading || !tickerA.trim() || !tickerB.trim()}
            className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium
                       bg-indigo-600 text-white hover:bg-indigo-500
                       disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            {loading ? (
              <>
                <span className="inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                Comparing...
              </>
            ) : "Compare"}
          </button>
        </div>

        {error && (
          <div className="rounded-lg border border-red-900 bg-red-950/30 p-4 text-sm text-red-400">
            &#9888; {error}
          </div>
        )}

        {/* Results */}
        {result && (
          <div className="space-y-6">
            {/* Summary */}
            {result.summary && (
              <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5">
                <p className="text-sm text-zinc-200 leading-relaxed">{result.summary}</p>
              </div>
            )}

            {/* Comparison table */}
            {result.comparisons && result.comparisons.length > 0 && (
              <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 overflow-hidden">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-zinc-800">
                      <th className="text-left px-4 py-3 text-xs font-semibold text-zinc-500 uppercase tracking-wider">
                        Dimension
                      </th>
                      {result.tickers.map((t) => (
                        <th key={t} className="text-left px-4 py-3 text-xs font-semibold text-zinc-300 uppercase tracking-wider">
                          {t}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {result.comparisons.map((row, i) => (
                      <tr key={i} className="border-b border-zinc-800/60 hover:bg-zinc-800/20">
                        <td className="px-4 py-3 text-xs text-zinc-500 font-medium whitespace-nowrap">
                          {row.dimension}
                        </td>
                        {result.tickers.map((t) => (
                          <td key={t} className="px-4 py-3 text-sm text-zinc-300">
                            {row.values[t] ?? "--"}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <CitationList citations={result.citations ?? []} />

            <p className="text-xs text-zinc-700 border-t border-zinc-800 pt-3">
              &#9432; Not investment advice. Research only.
            </p>
          </div>
        )}
      </main>
    </div>
  );
}
