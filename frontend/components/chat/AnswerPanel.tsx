"use client";

import type { FastAnswerResponse, DeepResearchResponse } from "@/lib/types";
import CitationList from "@/components/common/CitationList";
import RiskList from "@/components/common/RiskList";
import ScenarioCards from "@/components/common/ScenarioCards";
import MovementDrivers from "@/components/chat/MovementDrivers";
import FollowUpQuestions from "@/components/chat/FollowUpQuestions";
import { qualityBadgeColor } from "@/lib/utils";

interface AnswerPanelProps {
  result: FastAnswerResponse | DeepResearchResponse;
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

      {/* Movement drivers */}
      <MovementDrivers drivers={result.movement_drivers ?? []} />

      {/* Risks */}
      <RiskList risks={result.risks ?? []} />

      {/* Scenarios */}
      <ScenarioCards scenarios={result.scenarios ?? []} />

      {/* Citations */}
      <CitationList citations={result.citations ?? []} />

      {/* Follow-up */}
      <FollowUpQuestions
        questions={result.follow_up_questions ?? []}
        onSelect={onFollowUp}
      />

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

      {/* Data quality */}
      {result.data_quality && (
        <div className="flex items-center gap-2">
          <span className="text-xs text-zinc-500">Data quality:</span>
          <span
            className={`text-xs font-medium border px-2 py-0.5 rounded-full ${qualityBadgeColor(result.data_quality.overall)}`}
          >
            {result.data_quality.overall}
          </span>
        </div>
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
      {/* Executive summary */}
      <p className="text-zinc-100 text-base leading-relaxed whitespace-pre-wrap">
        {result.executive_summary}
      </p>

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
        <Section title="What to watch next">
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

      {/* Citations */}
      <CitationList citations={result.citations ?? []} />

      {/* Data quality */}
      {result.data_quality && (
        <div className="flex items-center gap-2">
          <span className="text-xs text-zinc-500">Data quality:</span>
          <span
            className={`text-xs font-medium border px-2 py-0.5 rounded-full ${qualityBadgeColor(result.data_quality.overall)}`}
          >
            {result.data_quality.overall}
          </span>
        </div>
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
      {result.mode === "fast" ? (
        <FastPanel result={result as FastAnswerResponse} onFollowUp={onFollowUp} />
      ) : (
        <DeepPanel result={result as DeepResearchResponse} onFollowUp={onFollowUp} />
      )}
    </div>
  );
}
