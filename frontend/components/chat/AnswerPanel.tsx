"use client";

import type { FastAnswerResponse, DeepResearchResponse, FallbackResponse } from "@/lib/types";
import CitationList from "@/components/common/CitationList";
import RiskList from "@/components/common/RiskList";
import ScenarioCards from "@/components/common/ScenarioCards";
import MovementDrivers from "@/components/chat/MovementDrivers";
import FollowUpQuestions from "@/components/chat/FollowUpQuestions";

interface AnswerPanelProps {
  result: FastAnswerResponse | DeepResearchResponse | FallbackResponse;
  onFollowUp?: (q: string) => void;
}

function Section({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-2">
      <h3 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">{title}</h3>
      {children}
    </div>
  );
}

function EvidenceMetrics({
  quality,
}: {
  quality?: { providers_used?: string[]; citation_coverage?: number; overall?: string };
}) {
  if (!quality) return null;
  const providers = quality.providers_used ?? [];
  const coverage =
    typeof quality.citation_coverage === "number"
      ? `${Math.round(quality.citation_coverage * 100)}% citation coverage`
      : null;

  if (!providers.length && !coverage && !quality.overall) return null;

  return (
    <Section title="Key Metrics">
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
        {quality.overall && (
          <div className="rounded-lg border border-zinc-800 bg-zinc-900/50 px-3 py-2">
            <p className="text-[11px] uppercase tracking-wider text-zinc-500">Data Quality</p>
            <p className="text-sm font-medium text-zinc-200">{quality.overall}</p>
          </div>
        )}
        {coverage && (
          <div className="rounded-lg border border-zinc-800 bg-zinc-900/50 px-3 py-2">
            <p className="text-[11px] uppercase tracking-wider text-zinc-500">Evidence</p>
            <p className="text-sm font-medium text-zinc-200">{coverage}</p>
          </div>
        )}
        {providers.length > 0 && (
          <div className="rounded-lg border border-zinc-800 bg-zinc-900/50 px-3 py-2">
            <p className="text-[11px] uppercase tracking-wider text-zinc-500">Providers</p>
            <p className="truncate text-sm font-medium text-zinc-200">{providers.slice(0, 4).join(", ")}</p>
          </div>
        )}
      </div>
    </Section>
  );
}

function DataGaps({
  missing,
  warnings,
}: {
  missing?: string[];
  warnings?: string[];
}) {
  const gaps = [...(missing ?? []), ...(warnings ?? [])].filter(Boolean).slice(0, 6);
  if (!gaps.length) return null;
  return (
    <Section title="Data Gaps">
      <div className="flex flex-wrap gap-2">
        {gaps.map((gap, i) => (
          <span
            key={`${gap}-${i}`}
            className="rounded-md border border-zinc-700 bg-zinc-900 px-2 py-1 text-xs text-zinc-300"
          >
            {gap}
          </span>
        ))}
      </div>
    </Section>
  );
}

function FallbackPanel({
  result,
  onFollowUp,
}: {
  result: FallbackResponse;
  onFollowUp?: (q: string) => void;
}) {
  return (
    <div className="space-y-6">
      {/* Premium Amber Warning Alert Box */}
      <div className="relative overflow-hidden rounded-lg border border-amber-500/20 bg-gradient-to-r from-amber-500/10 via-amber-500/5 to-transparent p-4">
        <div className="flex items-start gap-3">
          <span className="text-xl text-amber-500 leading-none shrink-0 mt-0.5">⚠️</span>
          <div className="space-y-1">
            <h4 className="text-sm font-semibold text-amber-400">Limited Data Fallback Mode</h4>
            <p className="text-xs text-amber-200/80 leading-relaxed">
              Live data retrieval failed or was insufficient. This fallback answer is generated from general reasoning and should be verified against primary sources.
            </p>
          </div>
        </div>
      </div>

      {/* Direct answer */}
      <Section title="Direct Answer">
        <p className="text-zinc-100 text-base leading-relaxed whitespace-pre-wrap">
          {result.answer}
        </p>
      </Section>

      {/* Thesis */}
      {result.key_takeaways?.length > 0 && (
        <Section title="Thesis">
          <ul className="space-y-1.5">
            {result.key_takeaways.map((t, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-zinc-300">
                <span className="text-indigo-400 shrink-0 mt-0.5">&#10003;</span>
                {t}
              </li>
            ))}
          </ul>
        </Section>
      )}

      {/* What to verify */}
      {result.what_to_verify?.length > 0 && (
        <Section title="What to verify next">
          <ul className="space-y-1.5">
            {result.what_to_verify.map((v, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-zinc-300">
                <span className="text-amber-400 shrink-0 mt-0.5">&#8594;</span>
                {v}
              </li>
            ))}
          </ul>
        </Section>
      )}

      {/* Data gaps */}
      {result.data_gaps?.length > 0 && (
        <Section title="Data gaps identified">
          <div className="flex flex-wrap gap-2">
            {result.data_gaps.map((gap, i) => (
              <span
                key={i}
                className="inline-flex items-center rounded-md bg-zinc-800 border border-zinc-700 px-2 py-0.5 text-xs text-zinc-300"
              >
                {gap}
              </span>
            ))}
          </div>
        </Section>
      )}

      {/* Risks */}
      {result.risks?.length > 0 && (
        <Section title="General risks">
          <ul className="space-y-1.5">
            {result.risks.map((r, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-zinc-300">
                <span className="text-rose-400 shrink-0 mt-0.5">&bull;</span>
                {r}
              </li>
            ))}
          </ul>
        </Section>
      )}

      {/* Follow-up */}
      <FollowUpQuestions
        questions={result.follow_up_questions ?? []}
        onSelect={onFollowUp}
      />

      {/* Disclaimer */}
      <p className="text-xs text-zinc-600 border-t border-zinc-800 pt-3">
        &#9432; Not investment advice. Research only. Verify all information independently.
      </p>
    </div>
  );
}

function FastPanel({
  result,
  onFollowUp,
}: {
  result: FastAnswerResponse;
  onFollowUp?: (q: string) => void;
}) {
  return (
    <div className="space-y-6">
      {/* Answer */}
      <div className="prose prose-invert prose-sm max-w-none">
        <p className="text-zinc-100 text-base leading-relaxed whitespace-pre-wrap">
          {result.answer}
        </p>
      </div>

      {/* Key takeaways */}
      {result.key_takeaways?.length > 0 && (
        <Section title="Key takeaways">
          <ul className="space-y-1.5">
            {result.key_takeaways.map((t, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-zinc-300">
                <span className="text-indigo-400 shrink-0 mt-0.5">&#10003;</span>
                {t}
              </li>
            ))}
          </ul>
        </Section>
      )}

      <EvidenceMetrics quality={result.data_quality} />

      {/* Drivers */}
      <MovementDrivers drivers={result.movement_drivers ?? []} />

      {/* Risks */}
      <RiskList risks={result.risks ?? []} />

      {/* Scenarios */}
      <ScenarioCards scenarios={result.scenarios ?? []} />

      <DataGaps
        missing={result.data_quality?.missing_sources}
        warnings={result.data_quality?.provider_warnings}
      />

      {/* Sources */}
      <CitationList citations={result.citations ?? []} />

      {/* What to watch */}
      {result.follow_up_questions?.length > 0 && (
        <Section title="What to Watch">
          <FollowUpQuestions
            questions={result.follow_up_questions ?? []}
            onSelect={onFollowUp}
          />
        </Section>
      )}

      {/* Warnings */}
      {result.warnings?.length > 0 && (
        <Section title="Data warnings">
          <ul className="space-y-1">
            {result.warnings.map((w, i) => (
              <li key={i} className="text-xs text-yellow-400">
                &#9888; {w}
              </li>
            ))}
          </ul>
        </Section>
      )}

      {/* Disclaimer */}
      <p className="text-xs text-zinc-600 border-t border-zinc-800 pt-3">
        &#9432; Not investment advice. Research only. Verify all information independently.
      </p>
    </div>
  );
}

function DeepPanel({
  result,
  onFollowUp,
}: {
  result: DeepResearchResponse;
  onFollowUp?: (q: string) => void;
}) {
  return (
    <div className="space-y-6">
      {/* Direct answer */}
      <Section title="Direct Answer">
        <p className="text-zinc-100 text-base leading-relaxed whitespace-pre-wrap">
          {result.direct_answer || result.answer || result.executive_summary}
        </p>
      </Section>

      {result.executive_summary && result.executive_summary !== result.direct_answer && (
        <Section title="Thesis">
          <p className="text-sm text-zinc-300 leading-relaxed whitespace-pre-wrap">
            {result.executive_summary}
          </p>
        </Section>
      )}

      <EvidenceMetrics quality={result.data_quality} />

      <MovementDrivers drivers={result.key_drivers ?? []} />

      {/* Scenarios */}
      <ScenarioCards
        bull={result.bull_case}
        base={result.base_case}
        bear={result.bear_case}
      />

      {/* Risks */}
      <RiskList risks={result.risks ?? []} />

      {/* What to watch */}
      {result.what_to_watch_next?.length > 0 && (
        <Section title="What to Watch">
          <ul className="space-y-1.5">
            {result.what_to_watch_next.map((w, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-zinc-300">
                <span className="text-indigo-400 shrink-0 mt-0.5">&#8594;</span>
                {w}
              </li>
            ))}
          </ul>
        </Section>
      )}

      <DataGaps
        missing={result.data_quality?.missing_sources}
        warnings={result.data_quality?.provider_warnings}
      />

      {/* Sources */}
      <CitationList citations={result.citations ?? []} />

      {/* Warnings */}
      {result.warnings?.length > 0 && (
        <Section title="Data warnings">
          <ul className="space-y-1">
            {result.warnings.map((w, i) => (
              <li key={i} className="text-xs text-yellow-400">
                &#9888; {w}
              </li>
            ))}
          </ul>
        </Section>
      )}

      <FollowUpQuestions
        questions={[]}
        onSelect={onFollowUp}
      />

      <p className="text-xs text-zinc-600 border-t border-zinc-800 pt-3">
        &#9432; Not investment advice. Research only. Verify all information independently.
      </p>
    </div>
  );
}

export default function AnswerPanel({ result, onFollowUp }: AnswerPanelProps) {
  if (!result) return null;

  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900/60 p-5">
      {result.mode === "fallback" ? (
        <FallbackPanel result={result as FallbackResponse} onFollowUp={onFollowUp} />
      ) : result.mode === "fast" ? (
        <FastPanel result={result as FastAnswerResponse} onFollowUp={onFollowUp} />
      ) : (
        <DeepPanel result={result as DeepResearchResponse} onFollowUp={onFollowUp} />
      )}
    </div>
  );
}
