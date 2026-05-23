"use client";

import { useState } from "react";
import type { Citation } from "@/lib/types";
import { fmtDate } from "@/lib/utils";

interface CitationListProps {
  citations: Citation[];
  className?: string;
}

// Map source_type to display labels
const SOURCE_TYPE_LABELS: Record<string, string> = {
  news: "News Article",
  market: "Market Data",
  profile: "Company Info",
  fundamentals: "Financial Statement",
  macro: "Macro Data",
  sec_filing: "SEC Filing",
  filings: "SEC Filing",
  sentiment: "Sentiment Data",
  insider: "Insider Data",
  earnings: "Earnings Report",
};

// Group source_type into sections
const SOURCE_GROUPS: Record<string, string> = {
  news: "News & Analysis",
  market: "Market Data",
  profile: "Company Info",
  fundamentals: "Financial Statements",
  earnings: "Financial Statements",
  sec_filing: "Regulatory Filings",
  filings: "Regulatory Filings",
  macro: "Macro Data",
  sentiment: "Market Data",
  insider: "Company Info",
};

// Badge colors per source type group
const BADGE_COLORS: Record<string, string> = {
  "News Article": "bg-blue-900/40 text-blue-300 border-blue-800",
  "Market Data": "bg-zinc-800 text-zinc-300 border-zinc-700",
  "Company Info": "bg-zinc-800 text-zinc-300 border-zinc-700",
  "Financial Statement": "bg-zinc-800 text-zinc-300 border-zinc-700",
  "Macro Data": "bg-zinc-800 text-zinc-300 border-zinc-700",
  "SEC Filing": "bg-amber-900/40 text-amber-300 border-amber-800",
  "Sentiment Data": "bg-zinc-800 text-zinc-300 border-zinc-700",
  "Insider Data": "bg-zinc-800 text-zinc-300 border-zinc-700",
  "Earnings Report": "bg-zinc-800 text-zinc-300 border-zinc-700",
  Reference: "bg-zinc-800/60 text-zinc-400 border-zinc-700",
};

// Regex to detect raw hex citation IDs
const HEX_ID_RE = /^c_[a-f0-9]{6,}$/;

/** Clean display text by removing raw hex citation IDs */
function cleanText(text: string | undefined | null): string {
  if (!text) return "";
  return text.replace(/\[?c_[a-f0-9]{6,}\]?/g, "").trim();
}

function getLabel(cit: Citation): string {
  const sourceLabel = SOURCE_TYPE_LABELS[cit.source_type] ?? "Reference";
  return sourceLabel;
}

export default function CitationList({ citations, className = "" }: CitationListProps) {
  const [showAll, setShowAll] = useState(false);

  if (!citations || citations.length === 0) return null;

  // Filter out citations that are only hex IDs with no useful info
  const displayCitations = citations.filter(
    (cit) => cit.label || cit.url || cit.provider || cit.source_type
  );

  if (displayCitations.length === 0) return null;

  // Group citations by section
  const groups: Record<string, Citation[]> = {};
  for (const cit of displayCitations) {
    const group = SOURCE_GROUPS[cit.source_type] ?? "Market Data";
    if (!groups[group]) groups[group] = [];
    groups[group].push(cit);
  }

  // Section order
  const sectionOrder = [
    "News & Analysis",
    "Regulatory Filings",
    "Company Info",
    "Financial Statements",
    "Market Data",
    "Macro Data",
  ];
  const orderedSections = sectionOrder.filter((s) => groups[s]?.length);

  // Default: show top 8
  const DEFAULT_VISIBLE = 8;
  const totalCount = displayCitations.length;
  const shouldCollapse = totalCount > DEFAULT_VISIBLE;

  // Track how many to show
  let shown = 0;

  return (
    <div className={`space-y-3 ${className}`}>
      <h4 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">
        Sources ({totalCount})
      </h4>

      {orderedSections.map((sectionName) => {
        const sectionCits = groups[sectionName]!;
        const items = shouldCollapse && !showAll
          ? sectionCits.filter(() => {
              if (shown >= DEFAULT_VISIBLE) return false;
              shown++;
              return true;
            })
          : sectionCits;

        if (items.length === 0) return null;

        return (
          <div key={sectionName}>
            <p className="text-[11px] font-medium text-zinc-500 uppercase tracking-wider mb-1.5">
              {sectionName}
            </p>
            <ul className="space-y-1.5">
              {items.map((cit, i) => {
                const label = getLabel(cit);
                const badgeColor = BADGE_COLORS[label] ?? BADGE_COLORS["Reference"];
                const displayLabel = cleanText(cit.label);
                
                const provider = cit.provider || "provider";
                let finalTitle = displayLabel;
                const isHexTitle = HEX_ID_RE.test(finalTitle || "");
                
                if (!finalTitle || isHexTitle || finalTitle.toLowerCase() === provider.toLowerCase()) {
                  if (cit.source_type === "market" || cit.source_type === "quote") {
                    finalTitle = `Quote data from ${provider}`;
                  } else if (cit.source_type === "profile") {
                    finalTitle = `Company profile from ${provider}`;
                  } else if (cit.source_type === "fundamentals") {
                    finalTitle = `Financial statements from ${provider}`;
                  } else if (cit.source_type === "earnings") {
                    finalTitle = `Earnings details from ${provider}`;
                  } else if (cit.source_type === "sentiment") {
                    finalTitle = `Sentiment signals from ${provider}`;
                  } else {
                    finalTitle = `Market data from ${provider}`;
                  }
                }

                const showProvider = provider && !finalTitle.toLowerCase().includes(provider.toLowerCase());

                return (
                  <li key={cit.id ?? cit.citation_id ?? `${sectionName}-${i}`} className="flex items-start gap-2">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        {/* Source type badge */}
                        <span className={`text-[10px] font-medium border rounded px-1.5 py-0.5 shrink-0 ${badgeColor}`}>
                          {label}
                        </span>
                        <span className="text-xs font-medium text-zinc-300 truncate">
                          {finalTitle}
                        </span>
                        {showProvider && (
                          <span className="text-[11px] text-zinc-600 shrink-0">
                            {provider}
                          </span>
                        )}
                        {cit.published_at && (
                          <span className="text-[11px] text-zinc-600 shrink-0">
                            {fmtDate(cit.published_at)}
                          </span>
                        )}
                      </div>
                      {cit.summary && (
                        <p className="text-xs text-zinc-500 mt-0.5 line-clamp-2">
                          {cleanText(cit.summary)}
                        </p>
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
                );
              })}
            </ul>
          </div>
        );
      })}

      {/* Show all / Show fewer toggle */}
      {shouldCollapse && (
        <button
          onClick={() => setShowAll(!showAll)}
          className="text-xs text-indigo-400 hover:text-indigo-300 transition-colors"
        >
          {showAll ? "Show fewer" : `Show all ${totalCount} sources`}
        </button>
      )}
    </div>
  );
}
