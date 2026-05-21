"use client";

import { useEffect, useState } from "react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { getStockChart } from "@/lib/api";
import type { ChartPoint } from "@/lib/types";
import { fmtPrice } from "@/lib/utils";

interface StockChartProps {
  ticker: string;
  window?: "1d" | "5d" | "1mo" | "3mo" | "6mo" | "1y" | "2y" | "5y";
  height?: number;
}

const WINDOWS = ["1d", "1mo", "3mo", "6mo", "1y", "5y"] as const;
type Window = (typeof WINDOWS)[number];

interface TooltipPayloadItem {
  value: number;
}

function CustomTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: TooltipPayloadItem[];
  label?: string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-zinc-800 border border-zinc-700 rounded-lg px-3 py-2 text-xs">
      <p className="text-zinc-400">{label}</p>
      <p className="text-white font-semibold">{fmtPrice(payload[0].value)}</p>
    </div>
  );
}

export default function StockChart({
  ticker,
  window: initialWindow = "1mo",
  height = 220,
}: StockChartProps) {
  const [points, setPoints] = useState<ChartPoint[]>([]);
  const [window, setWindow] = useState<Window>(initialWindow as Window);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    getStockChart(ticker, window)
      .then((res) => {
        if (!cancelled) setPoints(res.points ?? []);
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof Error ? e.message : "Failed to load chart");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, [ticker, window]);

  const first = points[0]?.close ?? 0;
  const last = points[points.length - 1]?.close ?? 0;
  const isUp = last >= first;
  const strokeColor = isUp ? "#34d399" : "#f87171";
  const gradientId = `grad-${ticker}`;

  return (
    <div className="space-y-3">
      {/* Window selector */}
      <div className="flex gap-1">
        {WINDOWS.map((w) => (
          <button
            key={w}
            onClick={() => setWindow(w)}
            className={`px-2.5 py-1 rounded text-xs font-medium transition-colors ${
              window === w
                ? "bg-indigo-600 text-white"
                : "text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800"
            }`}
          >
            {w}
          </button>
        ))}
      </div>

      {/* Chart body */}
      {loading ? (
        <div
          className="flex items-center justify-center bg-zinc-900 rounded-lg"
          style={{ height }}
        >
          <span className="text-zinc-500 text-sm">Loading chart...</span>
        </div>
      ) : error ? (
        <div
          className="flex items-center justify-center bg-zinc-900 rounded-lg"
          style={{ height }}
        >
          <span className="text-zinc-500 text-sm">{error}</span>
        </div>
      ) : points.length === 0 ? (
        <div
          className="flex items-center justify-center bg-zinc-900 rounded-lg"
          style={{ height }}
        >
          <span className="text-zinc-500 text-sm">No chart data available</span>
        </div>
      ) : (
        <ResponsiveContainer width="100%" height={height}>
          <AreaChart data={points} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
            <defs>
              <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor={strokeColor} stopOpacity={0.2} />
                <stop offset="95%" stopColor={strokeColor} stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#27272a" />
            <XAxis
              dataKey="date"
              tick={{ fill: "#71717a", fontSize: 10 }}
              tickLine={false}
              axisLine={false}
              interval="preserveStartEnd"
            />
            <YAxis
              tick={{ fill: "#71717a", fontSize: 10 }}
              tickLine={false}
              axisLine={false}
              tickFormatter={(v: number) => `$${v.toFixed(0)}`}
              width={48}
              domain={["auto", "auto"]}
            />
            <Tooltip content={<CustomTooltip />} />
            <Area
              type="monotone"
              dataKey="close"
              stroke={strokeColor}
              strokeWidth={2}
              fill={`url(#${gradientId})`}
              dot={false}
              activeDot={{ r: 4, fill: strokeColor }}
            />
          </AreaChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}
