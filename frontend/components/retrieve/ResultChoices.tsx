"use client";

import { ChevronRight } from "lucide-react";
import { useAppDispatch } from "@/lib/store";
import { selectResult, type Turn } from "@/lib/store/slices/retrieve";
import { withViewTransition } from "@/lib/utils/viewTransition";
import { ItemThumb } from "../item/ItemThumb";
import { ConfidenceBadge } from "./ConfidenceBadge";

/** Medium band: up to three candidates for the user to pick from. */
export function ResultChoices({ turn }: { turn: Turn }) {
  const dispatch = useAppDispatch();
  const { results } = turn.response!;

  const choose = (itemId: string) => {
    withViewTransition(() => dispatch(selectResult({ turnId: turn.id, itemId })));
  };

  return (
    <ul className="flex flex-col gap-2">
      {results.map(({ item, score }, i) => (
        <li key={item.id} className="animate-fade-up" style={{ animationDelay: `${i * 60}ms` }}>
          <button
            type="button"
            onClick={() => choose(item.id)}
            className="flex w-full items-center gap-sm rounded-lg border border-tertiary bg-surface p-2 pr-3 text-left transition-colors hover:border-secondary"
          >
            <ItemThumb item={item} size={48} />
            <span className="min-w-0 flex-1 truncate text-body-sm font-medium text-on-surface">{item.title}</span>
            <ConfidenceBadge score={score} />
            <ChevronRight size={16} aria-hidden />
          </button>
        </li>
      ))}
    </ul>
  );
}
