"use client";

import type { MovementDriver } from "@/lib/types";

interface MovementDriversProps {
  drivers: MovementDriver[];
  className?: string;
}

const DIRECTION_STYLES = {
  bullish: "text-emerald-400 bg-emerald-900/30 border-emerald-800",
  bearish: "text-red-400 bg-red-900/30 border-red-800",
  neutral: "text-zinc-400 bg-zinc-800/30 border-zinc-700",
};

const DIRECTION_ICONS = {
  bullish: "▲",
  bearish: "▼",
  neutral: "●",
};

const MAGNITUDE_LABEL = {
  large: "High impact",
  moderate: "Moderate",
  small: "Minor",
};

export default function MovementDrivers({ drivers, className = "" }: MovementDriversProps) {
  if (!drivers || drivers.length === 0) return null;

  return (
    <div className={`space-y-2 ${className}`}>
      <h4 className="text-xs font-semibold text-zinc-500 uppercase tracking-wider">
        Why it moved
      </h4>
      <ul className="space-y-2">
        {drivers.map((d, i) => {
          const driverText = d.driver || d.summary || d.label || "";
          if (!driverText) return null; // Skip empty drivers
          const dir = d.direction in DIRECTION_STYLES ? d.direction : "neutral";
          const style = DIRECTION_STYLES[dir];
          const icon = DIRECTION_ICONS[dir];
          return (
            <li
              key={i}
              className={`flex items-start gap-3 rounded-lg border px-3 py-2 ${style}`}
            >
              <span className="mt-0.5 shrink-0 text-sm">{icon}</span>
              <div className="min-w-0">
                <p className="text-sm text-zinc-200">{driverText}</p>
                <p className="text-xs text-zinc-500 mt-0.5">
                  {MAGNITUDE_LABEL[d.magnitude] ?? d.magnitude ?? ""}
                </p>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
