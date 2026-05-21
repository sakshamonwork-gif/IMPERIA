"use client";

import type { StreamEvent } from "@/lib/types";
import { agentDisplayName } from "@/lib/utils";

interface AgentProgressListProps {
  events: StreamEvent[];
  className?: string;
}

const EVENT_STYLES: Record<string, string> = {
  queued: "text-zinc-500",
  running: "text-indigo-400",
  data_collection_completed: "text-blue-400",
  agent_started: "text-indigo-300 font-medium",
  agent_completed: "text-emerald-400",
  agent_failed: "text-red-400",
  pipeline_completed: "text-emerald-300 font-semibold",
  completed: "text-emerald-400 font-semibold",
  failed: "text-red-400 font-semibold",
};

export default function AgentProgressList({
  events,
  className = "",
}: AgentProgressListProps) {
  if (!events || events.length === 0) return null;

  return (
    <div className={`space-y-1.5 ${className}`}>
      <h4 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">
        Research progress
      </h4>
      <ul className="space-y-1 max-h-64 overflow-y-auto pr-1">
        {events.map((ev, i) => {
          const agentName = ev.agent_id ? agentDisplayName(ev.agent_id) : null;
          const label =
            agentName ??
            ev.message ??
            ev.event.replace(/_/g, " ");
          const style = EVENT_STYLES[ev.event] ?? "text-zinc-400";

          return (
            <li key={i} className="flex items-start gap-2">
              <span className="text-zinc-600 text-xs mt-0.5 shrink-0 w-4 text-right">
                {i + 1}.
              </span>
              <div className="flex items-center gap-1.5 min-w-0">
                <span className="text-xs shrink-0">
                  {ev.event === "agent_completed"
                    ? "✓"
                    : ev.event === "agent_failed"
                    ? "✗"
                    : ev.event === "agent_started"
                    ? "▶"
                    : ev.event === "running"
                    ? "⟳"
                    : "·"}
                </span>
                <span className={`text-xs ${style} truncate`}>{label}</span>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
