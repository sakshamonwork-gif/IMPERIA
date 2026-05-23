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

/** Keywords that indicate a missing data stream warning */
const MISSING_DATA_KEYWORDS = [
  "unavailable",
  "missing",
  "FRED",
  "API_KEY",
  "api_key",
  "sentiment",
  "insider",
  "macro",
  "failed",
  "provider_unavailable",
];

/** Check if a warning is about missing data streams */
function isMissingDataWarning(w: string): boolean {
  const lower = w.toLowerCase();
  return MISSING_DATA_KEYWORDS.some((kw) => lower.includes(kw.toLowerCase()));
}

/** Check if a warning/note is an auditor pass note */
function isAuditorPassNote(w: string): boolean {
  const lower = w.toLowerCase();
  return (
    (lower.includes("passed") || lower.includes("pass")) &&
    (lower.includes("evidence auditor") || lower.includes("quality check") || lower.includes("audit"))
  );
}

/** Extract the name of the missing item from a warning */
function extractMissingItem(w: string): string {
  // Try to extract a meaningful label from warnings like "provider_unavailable:sentiment"
  const colonMatch = w.match(/:(\w+)/);
  if (colonMatch) return colonMatch[1];
  // Try to extract from "X unavailable" pattern
  const unavailMatch = w.match(/(\w+)\s+unavailable/i);
  if (unavailMatch) return unavailMatch[1];
  return w;
}

export default function DataQualityNotes({ quality, className = "" }: DataQualityNotesProps) {
  if (!quality) return null;

  const allWarnings = [
    ...(quality.warnings ?? []),
    ...(quality.provider_warnings ?? []),
    ...(quality.auditor_notes ?? []),
  ];

  // Separate auditor pass notes from other warnings
  const auditorPassNotes = allWarnings.filter(isAuditorPassNote);
  const nonAuditorWarnings = allWarnings.filter((w) => !isAuditorPassNote(w));

  // Deduplicate missing data stream warnings
  const missingDataWarnings = nonAuditorWarnings.filter(isMissingDataWarning);
  const otherWarnings = nonAuditorWarnings.filter((w) => !isMissingDataWarning(w));

  // Cluster missing data into one line
  const missingItems = [...new Set(missingDataWarnings.map(extractMissingItem))];
  const clusteredMissingNote =
    missingItems.length > 0
      ? `Optional data unavailable: ${missingItems.join(", ")}`
      : null;

  // Deduplicate remaining warnings
  const uniqueWarnings = [...new Set(otherWarnings)];
  if (clusteredMissingNote) {
    uniqueWarnings.unshift(clusteredMissingNote);
  }

  const providersUsed = quality.providers_used ?? [];
  const missingSources = quality.missing_sources ?? [];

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

      {/* Auditor pass note -- shown as positive baseline */}
      {auditorPassNotes.length > 0 && (
        <div className="flex items-center gap-2 text-xs text-emerald-400">
          <span className="shrink-0">✓</span>
          <span>Report passed the Evidence Auditor quality check</span>
        </div>
      )}

      {providersUsed.length > 0 && (
        <div>
          <p className="text-xs text-zinc-500 mb-1">Providers used</p>
          <div className="flex flex-wrap gap-1">
            {providersUsed.map((p, i) => (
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

      {missingSources.length > 0 && (
        <div>
          <p className="text-xs text-zinc-500 mb-1">Missing data</p>
          <div className="flex flex-wrap gap-1">
            {missingSources.map((s, i) => (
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

      {(quality.citation_coverage !== undefined && quality.citation_coverage !== null) ||
      quality.fabrication_risk ? (
        <div className="flex items-center gap-4 text-xs">
          {quality.citation_coverage !== undefined && quality.citation_coverage !== null && (
            <div>
              <span className="text-zinc-500">Citation coverage </span>
              <span className="text-zinc-300 font-medium">
                {Math.round(quality.citation_coverage * 100)}%
              </span>
            </div>
          )}
          {quality.fabrication_risk && (
            <div>
              <span className="text-zinc-500">Fabrication risk </span>
              <span className={`font-medium ${RISK_COLORS[quality.fabrication_risk] ?? "text-zinc-300"}`}>
                {quality.fabrication_risk}
              </span>
            </div>
          )}
        </div>
      ) : null}

      {/* Deduplicated warnings */}
      {uniqueWarnings.length > 0 && (
        <ul className="space-y-0.5">
          {uniqueWarnings.map((w, i) => (
            <li key={i} className="text-xs text-yellow-400">
              &#9888; {w}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
