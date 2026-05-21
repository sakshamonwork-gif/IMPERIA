"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import ChatComposer from "@/components/chat/ChatComposer";
import AnswerPanel from "@/components/chat/AnswerPanel";
import StockChart from "@/components/charts/StockChart";
import WatchlistPanel from "@/components/watchlist/WatchlistPanel";
import { postChat } from "@/lib/api";
import type { ChatResponse } from "@/lib/types";
import { extractTicker } from "@/lib/utils";

export default function HomePage() {
  const router = useRouter();
  const [result, setResult] = useState<ChatResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeTicker, setActiveTicker] = useState<string | null>(null);

  const handleFastAnswer = async (question: string) => {
    setError(null);
    setLoading(true);
    setResult(null);
    const ticker = extractTicker(question);
    if (ticker) setActiveTicker(ticker);
    try {
      const res = await postChat({ question, ticker, mode: "fast" });
      setResult(res);
      if (res.ticker) setActiveTicker(res.ticker);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Request failed. Is the backend running?");
    } finally {
      setLoading(false);
    }
  };

  const handleDeepSearch = (question: string) => {
    const ticker = extractTicker(question) ?? "";
    const params = new URLSearchParams();
    if (ticker) params.set("ticker", ticker);
    if (question) params.set("q", question);
    router.push(`/research?${params.toString()}`);
  };

  return (
    <div className="min-h-screen bg-zinc-950">
      {/* Nav */}
      <nav className="border-b border-zinc-800 bg-zinc-950/80 backdrop-blur sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2">
            <span className="text-lg font-bold text-white tracking-tight">IMPERIA</span>
            <span className="text-xs text-zinc-500 hidden sm:block">AI Stock Research</span>
          </Link>
          <div className="flex items-center gap-1">
            {[
              ["Research", "/research"],
              ["Compare", "/compare"],
              ["Screener", "/screener"],
            ].map(([label, href]) => (
              <a
                key={href}
                href={href}
                className="px-3 py-1.5 rounded-lg text-xs text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800 transition-colors"
              >
                {label}
              </a>
            ))}
          </div>
        </div>
      </nav>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
          {/* Left: main content */}
          <div className="lg:col-span-3 space-y-8">
            {/* Hero */}
            <div className="space-y-2">
              <h1 className="text-2xl sm:text-3xl font-bold text-white tracking-tight">
                Source-cited AI stock research
                <br className="hidden sm:block" />
                <span className="text-indigo-400"> for normal investors.</span>
              </h1>
              <p className="text-sm text-zinc-500">
                Every finding is backed by real data sources. Not investment advice.
              </p>
            </div>

            {/* Composer */}
            <ChatComposer
              onFastAnswer={handleFastAnswer}
              onDeepSearch={handleDeepSearch}
              loading={loading}
            />

            {/* Loading state */}
            {loading && (
              <div className="flex items-center gap-3 text-sm text-zinc-400">
                <span className="inline-block w-4 h-4 border-2 border-indigo-400/30 border-t-indigo-400 rounded-full animate-spin" />
                Gathering evidence...
              </div>
            )}

            {/* Error */}
            {error && (
              <div className="rounded-lg border border-red-900 bg-red-950/30 p-4 text-sm text-red-400">
                &#9888; {error}
              </div>
            )}

            {/* Price chart -- show if we have a ticker */}
            {activeTicker && !loading && (
              <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="text-sm font-semibold text-zinc-300">{activeTicker}</h2>
                  <a
                    href={`/stock/${activeTicker}`}
                    className="text-xs text-indigo-400 hover:text-indigo-300"
                  >
                    Full profile &#8594;
                  </a>
                </div>
                <StockChart ticker={activeTicker} />
              </div>
            )}

            {/* Answer */}
            {result && !loading && (
              <AnswerPanel result={result} onFollowUp={handleFastAnswer} />
            )}
          </div>

          {/* Right: sidebar */}
          <div className="space-y-6">
            <WatchlistPanel onSelectTicker={(t) => router.push(`/stock/${t}`)} />

            {/* Deep Search CTA */}
            <div className="rounded-xl border border-indigo-900/60 bg-indigo-950/20 p-4 space-y-3">
              <h3 className="text-sm font-semibold text-indigo-300">&#10024; Deep Search</h3>
              <p className="text-xs text-zinc-400">
                Run 14 specialized AI research agents. Citations, evidence audit,
                and scenario analysis included.
              </p>
              <a
                href="/research"
                className="block text-center text-xs font-medium bg-indigo-600 text-white rounded-lg px-3 py-2 hover:bg-indigo-500 transition-colors"
              >
                Start Deep Search
              </a>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
