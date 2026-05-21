"use client";

import { useState, useRef, type KeyboardEvent } from "react";

const SUGGESTED_PROMPTS = [
  "Why is NVDA moving today?",
  "What are AMD's biggest risks?",
  "When is AAPL earnings?",
  "Compare MSFT vs GOOGL",
  "Analyze META before earnings",
];

interface ChatComposerProps {
  onFastAnswer: (question: string) => void;
  onDeepSearch: (question: string) => void;
  loading?: boolean;
  defaultValue?: string;
}

export default function ChatComposer({
  onFastAnswer,
  onDeepSearch,
  loading = false,
  defaultValue = "",
}: ChatComposerProps) {
  const [question, setQuestion] = useState(defaultValue);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (question.trim() && !loading) onFastAnswer(question.trim());
    }
  };

  const handleSuggest = (prompt: string) => {
    setQuestion(prompt);
    textareaRef.current?.focus();
  };

  const canSubmit = question.trim().length > 0 && !loading;

  return (
    <div className="space-y-4 w-full">
      {/* Input */}
      <div className="relative rounded-xl border border-zinc-700 bg-zinc-900 focus-within:border-indigo-600 transition-colors">
        <textarea
          ref={textareaRef}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={handleKeyDown}
          rows={3}
          placeholder="Ask anything about a US stock..."
          disabled={loading}
          className="w-full resize-none bg-transparent px-4 pt-4 pb-12 text-sm text-zinc-100 placeholder-zinc-500 focus:outline-none disabled:opacity-50"
        />
        {/* Action buttons */}
        <div className="absolute bottom-3 right-3 flex items-center gap-2">
          <button
            onClick={() => canSubmit && onDeepSearch(question.trim())}
            disabled={!canSubmit}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium
                       bg-zinc-800 text-zinc-300 border border-zinc-700
                       hover:bg-zinc-700 hover:text-white
                       disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <span className="text-indigo-400">&#10024;</span>
            Deep Search
          </button>
          <button
            onClick={() => canSubmit && onFastAnswer(question.trim())}
            disabled={!canSubmit}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium
                       bg-indigo-600 text-white
                       hover:bg-indigo-500
                       disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            {loading ? (
              <span className="inline-block w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" />
            ) : (
              <span>&#9654;</span>
            )}
            Fast Answer
          </button>
        </div>
      </div>

      {/* Suggested prompts */}
      <div className="flex flex-wrap gap-2">
        {SUGGESTED_PROMPTS.map((p) => (
          <button
            key={p}
            onClick={() => handleSuggest(p)}
            disabled={loading}
            className="text-xs text-zinc-400 bg-zinc-800/60 border border-zinc-700/60 rounded-full px-3 py-1.5
                       hover:text-zinc-200 hover:bg-zinc-800 transition-colors disabled:opacity-40"
          >
            {p}
          </button>
        ))}
      </div>
    </div>
  );
}
