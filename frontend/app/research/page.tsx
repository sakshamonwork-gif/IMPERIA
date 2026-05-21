"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import DeepSearchRunner from "@/components/research/DeepSearchRunner";

function ResearchContent() {
  const params = useSearchParams();
  const ticker = params.get("ticker") ?? "";
  const question = params.get("q") ?? "";

  return (
    <DeepSearchRunner
      initialTicker={ticker}
      initialQuestion={question}
    />
  );
}

export default function ResearchPage() {
  return (
    <div className="min-h-screen bg-zinc-950">
      {/* Nav */}
      <nav className="border-b border-zinc-800 bg-zinc-950/80 backdrop-blur sticky top-0 z-10">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2">
            <span className="text-lg font-bold text-white tracking-tight">IMPERIA</span>
          </Link>
          <div className="flex items-center gap-1">
            {[
              ["Home", "/"],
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

      <main className="max-w-5xl mx-auto px-4 sm:px-6 py-8 space-y-6">
        <div className="space-y-1">
          <h1 className="text-xl font-bold text-white">
            &#10024; Deep Search
          </h1>
          <p className="text-sm text-zinc-500">
            14 specialized AI research agents. Source-cited findings. Evidence audit.
            Not investment advice.
          </p>
        </div>

        {/* Agent legend */}
        <div className="rounded-lg border border-zinc-800 bg-zinc-900/40 p-4">
          <p className="text-xs text-zinc-500 mb-3 font-semibold uppercase tracking-wider">
            Research pipeline
          </p>
          <div className="flex flex-wrap gap-2">
            {[
              "Price Action Agent",
              "News Agent",
              "Macro & Market Agent",
              "Sentiment Agent",
              "Fundamentals Agent",
              "Earnings Agent",
              "Filings Agent",
              "Valuation Agent",
              "Insider & Institutional Agent",
              "Research Factors Agent",
              "Risk Agent",
              "Scenario Agent",
              "Final Report Agent",
              "Evidence Auditor",
            ].map((name) => (
              <span
                key={name}
                className="text-xs text-zinc-400 bg-zinc-800/60 border border-zinc-700/60 rounded-full px-2 py-1"
              >
                {name}
              </span>
            ))}
          </div>
        </div>

        {/* Runner -- handles input + progress + report */}
        <Suspense fallback={<div className="text-zinc-500 text-sm">Loading...</div>}>
          <ResearchContent />
        </Suspense>
      </main>
    </div>
  );
}
