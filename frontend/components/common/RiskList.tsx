"use client";

interface RiskListProps {
  risks: string[];
  className?: string;
}

export default function RiskList({ risks, className = "" }: RiskListProps) {
  if (!risks || risks.length === 0) return null;

  return (
    <div className={className}>
      <h4 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider mb-2">
        Key Risks
      </h4>
      <ul className="space-y-1.5">
        {risks.map((risk, i) => (
          <li key={i} className="flex items-start gap-2 text-sm text-zinc-300">
            <span className="text-orange-400 mt-0.5 shrink-0">&#9632;</span>
            <span>{risk}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
