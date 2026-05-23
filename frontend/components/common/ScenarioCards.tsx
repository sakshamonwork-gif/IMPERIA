"use client";

import { useState } from "react";
import type { Scenario } from "@/lib/types";

interface ScenarioCardsProps {
  bull?: Scenario | null;
  base?: Scenario | null;
  bear?: Scenario | null;
  /** For Fast Answer, which uses an array of 3 scenarios */
  scenarios?: Scenario[];
  className?: string;
}

interface ScenarioCardProps {
  scenario: Scenario;
  variant: "bull" | "base" | "bear";
}

const VARIANT_STYLES = {
  bull: {
    border: "border-emerald-800",
    label: "bg-emerald-900/50 text-emerald-300",
    dot: "bg-emerald-400",
    heading: "text-emerald-300",
  },
  base: {
    border: "border-indigo-800",
    label: "bg-indigo-900/50 text-indigo-300",
    dot: "bg-indigo-400",
    heading: "text-indigo-300",
  },
  bear: {
    border: "border-red-900",
    label: "bg-red-900/50 text-red-300",
    dot: "bg-red-400",
    heading: "text-red-300",
  },
};

// Regex to detect and remove raw hex citation IDs from text
const HEX_CIT_RE = /\[?c_[a-f0-9]{6,}\]?/g;
const HEX_ONLY_RE = /^c_[a-f0-9]{6,}$/;

/** Clean text by removing raw hex citation IDs */
function cleanText(text: string | undefined | null): string {
  if (!text) return "";
  return text.replace(HEX_CIT_RE, "").trim();
}

function ScenarioCard({ scenario, variant }: ScenarioCardProps) {
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const s = VARIANT_STYLES[variant];
  const summary = cleanText(scenario.summary || scenario.thesis);
  const drivers = (scenario.drivers?.length ? scenario.drivers : scenario.key_factors ?? [])
    .map((d) => cleanText(d))
    .filter(Boolean);
  const citations = (scenario.citations?.length ? scenario.citations : scenario.citation_ids ?? [])
    .filter((c) => !HEX_ONLY_RE.test(c));
  // Keep raw citation IDs only for inspector section
  const rawCitationIds = scenario.citation_ids ?? [];
  const hasRawIds = rawCitationIds.length > 0;

  return (
    <div className={`rounded-lg border ${s.border} bg-zinc-900/50 p-4 space-y-2`}>
      <div className="flex items-center gap-2">
        <span className={`inline-block w-2 h-2 rounded-full ${s.dot}`} />
        <span className={`text-xs font-semibold uppercase tracking-wider px-2 py-0.5 rounded ${s.label}`}>
          {scenario.label ?? variant}
        </span>
      </div>
      <p className="text-sm text-zinc-200">{summary}</p>
      {drivers.length > 0 && (
        <ul className="space-y-1 mt-1">
          {drivers.map((f, i) => (
            <li key={i} className="flex items-start gap-1.5 text-xs text-zinc-400">
              <span className={`mt-1 shrink-0 w-1 h-1 rounded-full ${s.dot}`} />
              {f}
            </li>
          ))}
        </ul>
      )}
      {/* Clean citations (non-hex) */}
      {citations.length > 0 && (
        <div className="flex flex-wrap gap-1 pt-1">
          {citations.map((citation) => (
            <span
              key={citation}
              className="text-[11px] text-zinc-500 bg-zinc-800/80 border border-zinc-700 rounded px-1.5 py-0.5"
            >
              {citation}
            </span>
          ))}
        </div>
      )}
      {/* Inspector section for raw citation IDs */}
      {hasRawIds && (
        <details
          className="mt-1"
          open={inspectorOpen}
          onToggle={(e) => setInspectorOpen((e.target as HTMLDetailsElement).open)}
        >
          <summary className="text-[10px] text-zinc-600 cursor-pointer hover:text-zinc-400 transition-colors">
            {inspectorOpen ? "Hide" : "Show"} citation IDs ({rawCitationIds.length})
          </summary>
          <div className="flex flex-wrap gap-1 pt-1">
            {rawCitationIds.map((id) => (
              <span
                key={id}
                className="text-[10px] text-zinc-600 bg-zinc-900 border border-zinc-800 rounded px-1 py-0.5 font-mono"
              >
                {id}
              </span>
            ))}
          </div>
        </details>
      )}
    </div>
  );
}

export default function ScenarioCards({
  bull,
  base,
  bear,
  scenarios,
  className = "",
}: ScenarioCardsProps) {
  // Normalise: prefer named bull/base/bear; fall back to scenarios array
  let bullScenario = bull;
  let baseScenario = base;
  let bearScenario = bear;

  if (!bullScenario && !baseScenario && !bearScenario && scenarios) {
    // Fast Answer returns an array; try to map by label
    for (const s of scenarios) {
      const lbl = (s.label ?? "").toLowerCase();
      if (lbl.includes("bull") || lbl.includes("construct")) bullScenario = s;
      else if (lbl.includes("bear") || lbl.includes("caut")) bearScenario = s;
      else baseScenario = s;
    }
  }

  // Task 8: If all scenarios are null/undefined AND scenarios array is empty, render nothing
  if (!bullScenario && !baseScenario && !bearScenario) return null;

  return (
    <div className={`space-y-3 ${className}`}>
      <h4 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">
        Scenarios
      </h4>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        {bullScenario && <ScenarioCard scenario={bullScenario} variant="bull" />}
        {baseScenario && <ScenarioCard scenario={baseScenario} variant="base" />}
        {bearScenario && <ScenarioCard scenario={bearScenario} variant="bear" />}
      </div>
    </div>
  );
}
