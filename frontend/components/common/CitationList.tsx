"use client";

import type { Citation } from "@/lib/types";
import { fmtDate } from "@/lib/utils";

interface CitationListProps {
  citations: Citation[];
  className?: string;
}

export default function CitationList({ citations, className = "" }: CitationListProps) {
  if (!citations || citations.length === 0) return null;

  return (
    <div className={`space-y-1.5 ${className}`}>
      <h4 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider mb-2">
        Sources ({citations.length})
      </h4>
      <ul className="space-y-1.5">
        {citations.map((cit, i) => (
          <li key={cit.id ?? cit.citation_id ?? i} className="flex items-start gap-2">
            <span className="text-xs text-zinc-500 mt-0.5 shrink-0 w-5 text-right">
              [{i + 1}]
            </span>
            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="text-xs font-medium text-zinc-300 truncate">
                  {cit.label ?? cit.provider ?? cit.source_type}
                </span>
                <span className="text-xs text-zinc-600 shrink-0">
                  {cit.source_type}
                </span>
                {cit.published_at && (
                  <span className="text-xs text-zinc-600 shrink-0">
                    {fmtDate(cit.published_at)}
                  </span>
                )}
              </div>
              {cit.summary && (
                <p className="text-xs text-zinc-500 mt-0.5 line-clamp-2">{cit.summary}</p>
              )}
              {cit.url && (
                <a
                  href={cit.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs text-indigo-400 hover:text-indigo-300 truncate block"
                >
                  {cit.url}
                </a>
              )}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
