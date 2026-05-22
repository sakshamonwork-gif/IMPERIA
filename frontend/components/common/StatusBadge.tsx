"use client";

interface StatusBadgeProps {
  status: "pending" | "running" | "completed" | "failed" | "skipped" | string;
  className?: string;
}

const STATUS_STYLES: Record<string, string> = {
  pending: "bg-zinc-800 text-zinc-400 border-zinc-700",
  running: "bg-indigo-900/60 text-indigo-300 border-indigo-700 animate-pulse",
  completed: "bg-emerald-900/60 text-emerald-300 border-emerald-700",
  failed: "bg-red-900/60 text-red-300 border-red-700",
  skipped: "bg-zinc-800 text-zinc-500 border-zinc-700",
  llm_fallback: "bg-yellow-900/60 text-yellow-300 border-yellow-700",
};

export default function StatusBadge({ status, className = "" }: StatusBadgeProps) {
  const style = STATUS_STYLES[status] ?? "bg-zinc-800 text-zinc-400 border-zinc-700";
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium border ${style} ${className}`}
    >
      {status}
    </span>
  );
}
