"use client";

import { useEffect, useState } from "react";
import { getWatchlist, addToWatchlist, removeFromWatchlist } from "@/lib/api";
import type { WatchlistEntry } from "@/lib/types";
import { fmtRelativeTime } from "@/lib/utils";

interface WatchlistPanelProps {
  onSelectTicker?: (ticker: string) => void;
}

export default function WatchlistPanel({ onSelectTicker }: WatchlistPanelProps) {
  const [entries, setEntries] = useState<WatchlistEntry[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    try {
      const res = await getWatchlist();
      setEntries(res.watchlist ?? []);
    } catch {
      // Silently fail on watchlist load
    }
  };

  useEffect(() => { load(); }, []);

  const handleAdd = async () => {
    const t = input.trim().toUpperCase();
    if (!t) return;
    setError(null);
    setLoading(true);
    try {
      await addToWatchlist(t);
      setInput("");
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to add ticker");
    } finally {
      setLoading(false);
    }
  };

  const handleRemove = async (ticker: string) => {
    try {
      await removeFromWatchlist(ticker);
      await load();
    } catch {
      // Silently fail
    }
  };

  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-4 space-y-4">
      <h3 className="text-sm font-semibold text-zinc-300">Watchlist</h3>

      {/* Add input */}
      <div className="flex gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value.toUpperCase())}
          onKeyDown={(e) => e.key === "Enter" && handleAdd()}
          placeholder="Add ticker..."
          maxLength={10}
          disabled={loading}
          className="flex-1 bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-1.5 text-sm text-zinc-100
                     placeholder-zinc-500 focus:outline-none focus:border-indigo-600 disabled:opacity-50"
        />
        <button
          onClick={handleAdd}
          disabled={loading || !input.trim()}
          className="px-3 py-1.5 rounded-lg text-xs font-medium bg-indigo-600 text-white
                     hover:bg-indigo-500 disabled:opacity-40 transition-colors"
        >
          +
        </button>
      </div>

      {error && <p className="text-xs text-red-400">&#9888; {error}</p>}

      {/* List -- ticker and added_at only (no portfolio fields) */}
      {entries.length === 0 ? (
        <p className="text-xs text-zinc-600">No tickers added yet.</p>
      ) : (
        <ul className="space-y-1.5">
          {entries.map((e) => (
            <li
              key={e.ticker}
              className="flex items-center justify-between gap-2 rounded-lg bg-zinc-800/60 px-3 py-2"
            >
              <button
                onClick={() => onSelectTicker?.(e.ticker)}
                className="text-sm font-medium text-zinc-200 hover:text-white transition-colors"
              >
                {e.ticker}
              </button>
              <div className="flex items-center gap-2">
                <span className="text-xs text-zinc-600">{fmtRelativeTime(e.added_at)}</span>
                <button
                  onClick={() => handleRemove(e.ticker)}
                  className="text-zinc-600 hover:text-red-400 transition-colors text-xs"
                  aria-label={`Remove ${e.ticker}`}
                >
                  &#10005;
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}

      <p className="text-xs text-zinc-700">Tickers only. No holdings or portfolio tracking.</p>
    </div>
  );
}
