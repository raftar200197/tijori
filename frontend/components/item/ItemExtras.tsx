"use client";

import { useState } from "react";
import type { ChecklistEntry } from "@/lib/api";

/** Grocery-style checklist. Ticks are local only (not saved). */
export function Checklist({ entries }: { entries: ChecklistEntry[] }) {
  const [done, setDone] = useState(() => entries.map((e) => e.done));

  return (
    <ul className="flex flex-col gap-1">
      {entries.map((e, i) => (
        <li key={e.text}>
          <label className="flex cursor-pointer items-center gap-sm rounded-md px-1 py-1.5 hover:bg-tertiary/40">
            <input
              type="checkbox"
              checked={done[i]}
              onChange={() => setDone((d) => d.map((v, j) => (j === i ? !v : v)))}
              className="size-4 accent-secondary"
            />
            <span className={`text-body-md transition-colors ${done[i] ? "text-secondary/50 line-through" : "text-on-surface"}`}>
              {e.text}
            </span>
          </label>
        </li>
      ))}
    </ul>
  );
}

export function Bullets({ items }: { items: string[] }) {
  return (
    <ul className="flex list-disc flex-col gap-1 pl-5 text-body-md text-on-surface marker:text-primary">
      {items.map((b) => (
        <li key={b}>{b}</li>
      ))}
    </ul>
  );
}
