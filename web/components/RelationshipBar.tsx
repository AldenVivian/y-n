"use client";

import { avatarColor, initials } from "@/lib/avatar";
import type { Character } from "@/lib/types";

/** Surfaces the affinity state (−100..100) so characters visibly "feel alive". */
export default function RelationshipBar({
  characters,
  affinity,
}: {
  characters: Character[];
  affinity: Record<string, number>;
}) {
  if (characters.length === 0) return null;
  return (
    <div className="flex flex-wrap gap-3 border-b border-ink/10 bg-white/60 px-4 py-3">
      {characters.map((c) => {
        const value = affinity[c.id] ?? 0;
        const pct = (value + 100) / 2; // 0..100
        const tone =
          value > 15 ? "#3aa07a" : value < -15 ? "#e6655a" : "#9a93b5";
        return (
          <div key={c.id} className="flex min-w-[7rem] items-center gap-2">
            <span
              className="grid h-7 w-7 shrink-0 place-items-center rounded-full text-xs font-semibold text-white"
              style={{ backgroundColor: avatarColor(c.avatar_seed || c.name) }}
              title={c.persona}
            >
              {initials(c.name)}
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex items-center justify-between text-[11px] text-ink/70">
                <span className="truncate">{c.name}</span>
                <span className="tabular-nums">{value > 0 ? `+${value}` : value}</span>
              </div>
              <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-ink/10">
                <div
                  className="h-full rounded-full transition-all duration-500"
                  style={{ width: `${pct}%`, backgroundColor: tone }}
                />
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
