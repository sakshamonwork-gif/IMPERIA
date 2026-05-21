"use client";

interface FollowUpQuestionsProps {
  questions: string[];
  onSelect?: (q: string) => void;
  className?: string;
}

export default function FollowUpQuestions({
  questions,
  onSelect,
  className = "",
}: FollowUpQuestionsProps) {
  if (!questions || questions.length === 0) return null;

  return (
    <div className={`space-y-2 ${className}`}>
      <h4 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">
        Keep researching
      </h4>
      <div className="flex flex-wrap gap-2">
        {questions.map((q, i) => (
          <button
            key={i}
            onClick={() => onSelect?.(q)}
            className="text-xs text-indigo-300 bg-indigo-900/30 border border-indigo-800/60 rounded-full px-3 py-1.5 hover:bg-indigo-800/40 hover:text-indigo-200 transition-colors text-left"
          >
            {q}
          </button>
        ))}
      </div>
    </div>
  );
}
