"use client";

import { useState } from "react";
import type { AgentOutput } from "@/lib/types";
import StatusBadge from "@/components/common/StatusBadge";
import { agentDisplayName } from "@/lib/utils";

interface AgentCardProps {
  agentId: string;
  output: AgentOutput;
  index?: number;
}

export default function AgentCard({ agentId, output, index }: AgentCardProps) {
  const [expanded, setExpanded] = useState(false);
  const displayName = agentDisplayName(agentId);

  const confidencePct = Math.min(100, Math.max(0, output.confidence ?? 0));
  const confidenceColor =
    confidencePct >= 70
      ? "bg-emerald-500"
      : confidencePct >= 40
      ? "bg-yellow-500"
      : "bg-red-500";
  const citations = output.citation_ids ?? output.citations ?? [];
  const modeLabel =
    output.reasoning_mode === "llm_reasoned"
      ? "LLM reasoned"
      : output.reasoning_mode === "llm_failed"
      ? "LLM fallback"
      : "Deterministic";
  const guardrailsPassed = output.guardrails?.passed ?? true;

  return (
    <div className="rounded-lg border border-zinc-800 bg-zinc-900/60 overflow-hidden">
      {/* Header -- always visible */}
      <button
        className="w-full text-left px-4 py-3 flex items-start gap-3 hover:bg-zinc-800/30 transition-colors"
        onClick={() => setExpanded((e) => !e)}
      >
        {/* Index badge */}
        {index != null && (
          <span className="shrink-0 w-5 h-5 rounded-full bg-zinc-800 text-zinc-500 text-xs flex items-center justify-center mt-0.5">
            {index}
          </span>
        )}

        <div className="flex-1 min-w-0 space-y-1">
          {/* Agent name + status */}
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-sm font-medium text-zinc-200">{displayName}</span>
            <StatusBadge status={output.status} />
            <span className="text-[11px] text-zinc-400 bg-zinc-800 border border-zinc-700 rounded px-1.5 py-0.5">
              {modeLabel}
            </span>
            {output.reasoning_mode !== "deterministic" && (
              <span
                className={`text-[11px] border rounded px-1.5 py-0.5 ${
                  guardrailsPassed
                    ? "text-emerald-300 bg-emerald-950/40 border-emerald-800"
                    : "text-yellow-300 bg-yellow-950/40 border-yellow-800"
                }`}
              >
                Guardrails {guardrailsPassed ? "passed" : "flagged"}
              </span>
            )}
          </div>

          {/* Task */}
          <p className="text-xs text-zinc-500 truncate">{output.task}</p>

          {/* Summary -- key visible line */}
          {output.summary && (
            <p className="text-xs text-zinc-300 line-clamp-2">{output.summary}</p>
          )}

          {/* Confidence bar */}
          <div className="flex items-center gap-2 mt-1">
            <div className="flex-1 h-1 rounded-full bg-zinc-800">
              <div
                className={`h-1 rounded-full ${confidenceColor} transition-all`}
                style={{ width: `${confidencePct}%` }}
              />
            </div>
            <span className="text-xs text-zinc-500 shrink-0">{confidencePct}%</span>
          </div>
        </div>

        {/* Expand chevron */}
        <span className="text-zinc-600 shrink-0 mt-1 text-xs">
          {expanded ? "▲" : "▼"}
        </span>
      </button>

      {/* Expanded details */}
      {expanded && (
        <div className="px-4 pb-4 space-y-3 border-t border-zinc-800 pt-3">
          {/* Key findings */}
          {output.key_findings?.length > 0 && (
            <div>
              <h5 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider mb-1.5">
                Key findings
              </h5>
              <ul className="space-y-1">
                {output.key_findings.map((f, i) => (
                  <li key={i} className="flex items-start gap-2 text-xs text-zinc-300">
                    <span className="text-indigo-400 mt-0.5 shrink-0">&#9656;</span>
                    {f}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Citations */}
          {citations.length > 0 && (
            <div>
              <h5 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider mb-1">
                Sources checked
              </h5>
              <div className="flex flex-wrap gap-1">
                {citations.map((c, i) => (
                  <span
                    key={i}
                    className="text-xs text-zinc-400 bg-zinc-800 border border-zinc-700 rounded px-1.5 py-0.5"
                  >
                    {c}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Safe LLM metadata */}
          {(output.reasoning_mode || output.llm?.fallback_reason) && (
            <div>
              <h5 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider mb-1">
                Reasoning mode
              </h5>
              <p className="text-xs text-zinc-400">
                {modeLabel}
                {output.llm?.used && output.llm.provider ? ` via ${output.llm.provider}` : ""}
                {output.llm?.fallback_reason ? `; fallback: ${output.llm.fallback_reason}` : ""}
              </p>
            </div>
          )}

          {/* Warnings */}
          {output.warnings?.length > 0 && (
            <div>
              <h5 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider mb-1">
                Data warnings
              </h5>
              <ul className="space-y-0.5">
                {output.warnings.map((w, i) => (
                  <li key={i} className="text-xs text-yellow-500">
                    &#9888; {w}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
