"use client";

import { useState, useEffect, useCallback } from "react";
import { createResearchJob, getResearchJob } from "@/lib/api";
import type { ResearchJob, DeepResearchResponse } from "@/lib/types";
import AgentProgressList from "@/components/research/AgentProgressList";
import ResearchReport from "@/components/research/ResearchReport";

interface DeepSearchRunnerProps {
  initialTicker?: string;
  initialQuestion?: string;
}

const PROGRESS_STAGES = [
  "Resolving ticker",
  "Building research plan",
  "Collecting market data",
  "Searching recent news",
  "Checking fundamentals",
  "Checking earnings/filings",
  "Running specialist agents",
  "Writing final report",
  "Auditing evidence",
];

export default function DeepSearchRunner({
  initialTicker = "",
  initialQuestion = "",
}: DeepSearchRunnerProps) {
  const [ticker, setTicker] = useState(initialTicker);
  const [question, setQuestion] = useState(initialQuestion);
  const [job, setJob] = useState<ResearchJob | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Poll for job completion
  const pollJob = useCallback(async (jobId: string) => {
    const INTERVAL = 1500;
    const MAX_POLLS = 120; // ~3 minutes
    let polls = 0;

    const poll = async () => {
      try {
        const updated = await getResearchJob(jobId);
        setJob(updated);
        if (updated.status === "completed" || updated.status === "failed") {
          setLoading(false);
          return;
        }
        polls++;
        if (polls < MAX_POLLS) {
          setTimeout(poll, INTERVAL);
        } else {
          setLoading(false);
          setError("Research timed out. Please try again.");
        }
      } catch (e: unknown) {
        setLoading(false);
        setError(e instanceof Error ? e.message : "Polling failed");
      }
    };

    setTimeout(poll, INTERVAL);
  }, []);

  const startResearch = useCallback(async () => {
    if (!ticker.trim()) {
      setError("Please enter a ticker symbol.");
      return;
    }
    setError(null);
    setLoading(true);
    setJob(null);

    try {
      const created = await createResearchJob({
        ticker: ticker.trim().toUpperCase(),
        question: question.trim() || `Deep research on ${ticker.trim().toUpperCase()}`,
      });
      setJob(created);

      if (created.status === "completed") {
        setLoading(false);
      } else {
        pollJob(created.job_id);
      }
    } catch (e: unknown) {
      setLoading(false);
      setError(e instanceof Error ? e.message : "Failed to start research");
    }
  }, [ticker, question, pollJob]);

  // Auto-start if both initialTicker and initialQuestion are provided
  useEffect(() => {
    if (initialTicker && initialQuestion) {
      startResearch();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const result = job?.result as DeepResearchResponse | null;

  return (
    <div className="space-y-6">
      {/* Input form */}
      <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5 space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs text-zinc-500 mb-1">Ticker</label>
            <input
              type="text"
              value={ticker}
              onChange={(e) => setTicker(e.target.value.toUpperCase())}
              placeholder="AAPL"
              maxLength={10}
              disabled={loading}
              className="w-full bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-2 text-sm text-zinc-100
                         placeholder-zinc-500 focus:outline-none focus:border-indigo-600 disabled:opacity-50"
            />
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs text-zinc-500 mb-1">Research question (optional)</label>
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Why is NVDA moving today?"
              disabled={loading}
              className="w-full bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-2 text-sm text-zinc-100
                         placeholder-zinc-500 focus:outline-none focus:border-indigo-600 disabled:opacity-50"
            />
          </div>
        </div>

        <button
          onClick={startResearch}
          disabled={loading || !ticker.trim()}
          className="flex items-center gap-2 px-5 py-2.5 rounded-lg text-sm font-medium
                     bg-indigo-600 text-white hover:bg-indigo-500
                     disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
        >
          {loading ? (
            <>
              <span className="inline-block w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              Researching...
            </>
          ) : (
            <>
              <span>&#10024;</span>
              Start Deep Search
            </>
          )}
        </button>

        <p className="text-xs text-zinc-600">
          Deep Search runs specialist research agents and takes 1–3 minutes depending on data availability.
          Every finding is source-cited. Not investment advice.
        </p>
      </div>

      {/* Error */}
      {error && (
        <div className="rounded-lg border border-red-900 bg-red-950/30 p-4 text-sm text-red-400">
          &#9888; {error}
        </div>
      )}

      {/* Progress timeline */}
      {job && (job.status === "running" || job.status === "pending") && (
        <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5">
          <div className="flex items-center gap-2 mb-4">
            <span className="inline-block w-3 h-3 border-2 border-indigo-400/30 border-t-indigo-400 rounded-full animate-spin" />
            <span className="text-sm text-indigo-300">
              Collecting evidence, running specialist agents, writing the report, and auditing sources...
            </span>
          </div>
          <div className="mb-4 grid grid-cols-1 gap-1.5 sm:grid-cols-3">
            {PROGRESS_STAGES.map((stage) => (
              <div key={stage} className="text-xs text-zinc-400 bg-zinc-950/40 border border-zinc-800 rounded px-2 py-1">
                {stage}
              </div>
            ))}
          </div>
          <AgentProgressList events={job.events ?? []} />
        </div>
      )}

      {/* Final report */}
      {result && job?.status === "completed" && (
        <ResearchReport report={result} />
      )}

      {/* Failed */}
      {job?.status === "failed" && (
        <div className="rounded-lg border border-red-900 bg-red-950/30 p-4 text-sm text-red-400">
          &#9888; Research failed: {job.error ?? "Unknown error"}
        </div>
      )}
    </div>
  );
}
