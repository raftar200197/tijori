"use client";

import { useAsk } from "@/hooks/useAsk";
import { useAppSelector } from "@/lib/store";
import { Composer } from "./Composer";
import { Conversation } from "./Conversation";
import { Suggestions } from "./Suggestions";

export function RetrieveView() {
  const hasTurns = useAppSelector((s) => s.retrieve.turns.length > 0);
  const { ask } = useAsk();

  return (
    <div className="flex min-h-full flex-col">
      <div className="flex-1 px-4 pb-md pt-2">{hasTurns ? <Conversation /> : <Suggestions onPick={(q) => ask(q, "text")} />}</div>
      <div className="sticky bottom-0 bg-linear-to-t from-neutral from-75% to-transparent px-4 pb-3 pt-6">
        <Composer />
      </div>
    </div>
  );
}
