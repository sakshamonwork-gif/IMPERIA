"use client";

import type { DeepResearchResponse } from "@/lib/types";
import ScenarioCards from "@/components/common/ScenarioCards";
import RiskList from "@/components/common/RiskList";
import CitationList from "@/components/common/CitationList";
import DataQualityNotes from "@/components/research/DataQualityNotes";
import AgentCard from "@/components/research/AgentCard";
import { sortedAgentEntries } from "@/lib/utils";

interface ResearchReportProps {
  report: DeepResearchResponse;
}

/** Clean inline citation ID references from text content */
function cleanCitationIds(text: string | undefined | null): string {
  if (!text) return "";
  return text.replace(/\[?c_[a-f0-9]{6,}\]?/g, "").trim();
}

export default function ResearchReport({ report }: ResearchReportProps) {
  const agentEntries = sortedAgentEntries(report.agent_outputs ?? {});
  const auditOutput = report.agent_outputs?.["evidence_auditor"];
  const contextSections = [
    ["Price Action", cleanCitationIds(report.price_action)],
    ["Fundamentals Context", cleanCitationIds(report.fundamentals_context)],
    ["Macro/Sector Context", cleanCitationIds(report.macro_context)],
    ["Earnings Context", cleanCitationIds(report.earnings_context)],
    ["Filings Context", cleanCitationIds(report.filings_context)],
  ].filter(([, value]) => typeof value === "string" && value.trim().length > 0);

  // Clean direct answer and what_happened
  const directAnswer = cleanCitationIds(
    report.direct_answer || report.answer || report.executive_summary
  );
  const whatHappened = cleanCitationIds(report.what_happened);

  return (
    <div className="space-y-8">
      {/* Final report -- first and prominent */}
      <section className="rounded-xl border border-indigo-900/60 bg-indigo-950/20 p-6 space-y-4">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-indigo-400 uppercase tracking-wider">
            Final Research Report
          </span>
          <span className="text-xs text-zinc-600">&#8226; {report.ticker}</span>
        </div>

        <div className="space-y-2">
          <h3 className="text-sm font-semibold text-zinc-200">Direct Answer</h3>
          <p className="text-zinc-100 text-base leading-relaxed whitespace-pre-wrap">
            {directAnswer}
          </p>
        </div>

        {whatHappened && (
          <div className="border-t border-zinc-800 pt-4">
            <h3 className="text-sm font-semibold text-zinc-200 mb-2">What Happened</h3>
            <p className="text-sm text-zinc-300 leading-relaxed whitespace-pre-wrap">
              {whatHappened}
            </p>
          </div>
        )}

        {report.key_drivers?.length ? (
          <div className="border-t border-zinc-800 pt-4 space-y-2">
            <h3 className="text-sm font-semibold text-zinc-200">Main Drivers</h3>
            <ul className="space-y-1.5">
              {report.key_drivers.slice(0, 5).map((driver, i) => (
                <li key={i} className="text-sm text-zinc-300">
                  {cleanCitationIds(driver.summary || driver.driver)}
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        {contextSections.length > 0 && (
          <div className="border-t border-zinc-800 pt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
            {contextSections.map(([label, value]) => (
              <div key={label} className="space-y-1">
                <h3 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">{label}</h3>
                <p className="text-sm text-zinc-300 leading-relaxed">{value}</p>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Scenarios */}
      <ScenarioCards
        bull={report.bull_case}
        base={report.base_case}
        bear={report.bear_case}
      />

      {/* Risks */}
      <RiskList risks={report.risks ?? []} />

      {/* What to watch */}
      {report.what_to_watch_next?.length > 0 && (
        <div className="space-y-2">
          <h4 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">
            What to watch next
          </h4>
          <ul className="space-y-1.5">
            {report.what_to_watch_next.map((w, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-zinc-300">
                <span className="text-indigo-400 shrink-0 mt-0.5">&#8594;</span>
                {cleanCitationIds(w)}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Evidence Auditor result */}
      {auditOutput && (
        <div className="rounded-lg border border-zinc-800 bg-zinc-900/40 p-4 space-y-2">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">
              Evidence Audit
            </span>
            <span
              className={`text-xs px-2 py-0.5 rounded-full border ${
                auditOutput.status === "completed"
                  ? "bg-emerald-900/40 text-emerald-300 border-emerald-700"
                  : "bg-yellow-900/40 text-yellow-300 border-yellow-700"
              }`}
            >
              {auditOutput.status}
            </span>
          </div>
          <p className="text-xs text-zinc-400">{cleanCitationIds(auditOutput.summary)}</p>
        </div>
      )}

      {/* Citations */}
      <CitationList citations={report.citations ?? []} />

      {/* Data quality */}
      {report.data_quality && <DataQualityNotes quality={report.data_quality} />}

      {/* Warnings */}
      {report.warnings?.length > 0 && (
        <div className="space-y-1">
          <h4 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">
            Data warnings
          </h4>
          {report.warnings.map((w, i) => (
            <p key={i} className="text-xs text-yellow-400">&#9888; {w}</p>
          ))}
        </div>
      )}

      {/* Agent cards -- secondary expandable details below final report */}
      <details className="space-y-3" open={false}>
        <summary className="cursor-pointer text-sm font-semibold text-zinc-400">
          Agent details ({agentEntries.length})
        </summary>
        <div className="space-y-2 pt-3">
          {agentEntries.map(([id, output], i) => (
            <AgentCard key={id} agentId={id} output={output} index={i + 1} />
          ))}
        </div>
      </details>

      {/* Disclaimer */}
      <p className="text-xs text-zinc-600 border-t border-zinc-800 pt-4">
        &#9432; Not investment advice. Research only. Powered by {agentEntries.length} specialized AI agents.
        Verify all information independently.
      </p>
    </div>
  );
}
