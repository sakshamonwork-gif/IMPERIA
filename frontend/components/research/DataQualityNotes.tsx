"use client";

import type { DataQuality } from "@/lib/types";
import { qualityBadgeColor } from "@/lib/utils";

interface DataQualityNotesProps {
  quality: DataQuality;
  className?: string;
}

const RISK_COLORS: Record<string, string> = {
  low: "text-emerald-400",
  medium: "text-yellow-400",
  high: "text-red-400",
};

export default function DataQualityNotes({ quality, className = "" }: DataQualityNotesProps) {
  if (!quality) return null;

  return (
    <div className={`rounded-lg border border-zinc-800 bg-zinc-900/40 p-4 space-y-3 ${className}`}>
      <div className="flex items-center justify-between">
        <h4 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">
          Data quality
        </h4>
        <span
          className={`text-xs font-medium border px-2 py-0.5 rounded-full ${qualityBadgeColor(quality.overall)}`}
        >
          {quality.overall}
        </span>
      </div>

      {quality.providers_used?.length > 0 && (
        <div>
          <p className="text-xs text-zinc-500 mb-1">Providers used</p>
          <div className="flex flex-wrap gap-1">
            {quality.providers_used.map((p, i) => (
              <span
                key={i}
                className="text-xs text-zinc-300 bg-zinc-800 border border-zinc-700 rounded px-1.5 py-0.5"
              >
                {p}
              </span>
            ))}
          </div>
        </div>
      )}

      {quality.missing_sources?.length > 0 && (
        <div>
          <p className="text-xs text-zinc-500 mb-1">Missing data</p>
          <div className="flex flex-wrap gap-1">
            {quality.missing_sources.map((s, i) => (
              <span
                key={i}
                className="text-xs text-yellow-500 bg-yellow-900/20 border border-yellow-900/40 rounded px-1.5 py-0.5"
              >
                {s}
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="flex items-center gap-4 text-xs">
        <div>
          <span className="text-zinc-500">Citation coverage </span>
          <span className="text-zinc-300 font-medium">
            {Math.round((quality.citation_coverage ?? 0) * 100)}%
          </span>
        </div>
        <div>
          <span className="text-zinc-500">Fabrication risk </span>
          <span className={`font-medium ${RISK_COLORS[quality.fabrication_risk] ?? "text-zinc-300"}`}>
            {quality.fabrication_risk}
          </span>
        </div>
      </div>

      {quality.warnings?.length > 0 && (
        <ul className="space-y-0.5">
          {quality.warnings.map((w, i) => (
            <li key={i} className="text-xs text-yellow-400">
              &#9888; {w}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
