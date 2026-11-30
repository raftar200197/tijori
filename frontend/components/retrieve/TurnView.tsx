"use client";

import { AlertCircle, Mic, SearchX } from "lucide-react";
import type { LowReason } from "@/lib/api";
import type { Turn } from "@/lib/store/slices/retrieve";
import { TypingDots } from "../ui/Spinner";
import { ResultCard } from "./ResultCard";
import { ResultChoices } from "./ResultChoices";

const REASON_HINT: Record<LowReason, string> = {
  no_items_of_type: "Nothing of this type is saved yet.",
  no_match: "Items exist, but none match those details.",
  still_processing: "A matching upload is still processing.",
  unclear_speech: "Speech was unclear. Try saying it again.",
};

function UserBubble({ turn }: { turn: Turn }) {
  return (
    <div className="flex animate-fade-up justify-end">
      <p className="flex max-w-[85%] items-center gap-2 rounded-xl rounded-br-sm bg-secondary px-4 py-2.5 text-body-md text-on-secondary">
        {turn.inputMode === "voice" && <Mic size={14} className="shrink-0 opacity-70" aria-label="Spoken" />}
        {turn.text || "…"}
      </p>
    </div>
  );
}

function Answer({ turn }: { turn: Turn }) {
  if (turn.status === "loading") {
    return (
      <div className="flex h-10 items-center px-1">
        <TypingDots />
      </div>
    );
  }
  if (turn.status === "error") {
    return (
      <p role="alert" className="flex items-center gap-2 text-body-sm text-error">
        <AlertCircle size={16} aria-hidden /> {turn.error}
      </p>
    );
  }

  const res = turn.response!;
  const selected = res.results.find((r) => r.item.id === turn.selectedId);

  return (
    <div className="flex flex-col gap-sm">
      <p className="animate-fade-up text-body-md text-on-surface" lang={res.language}>
        {res.answer_text}
      </p>
      {res.band === "high" && res.results[0] && <ResultCard result={res.results[0]} />}
      {res.band === "medium" && (selected ? <ResultCard result={selected} /> : <ResultChoices turn={turn} />)}
      {res.band === "low" && res.reason && (
        <p className="flex animate-fade-up items-center gap-2 rounded-md bg-surface px-3 py-2 text-body-sm text-secondary">
          <SearchX size={16} aria-hidden /> {REASON_HINT[res.reason]}
        </p>
      )}
    </div>
  );
}

export function TurnView({ turn }: { turn: Turn }) {
  return (
    <li className="flex flex-col gap-sm">
      <UserBubble turn={turn} />
      <Answer turn={turn} />
    </li>
  );
}
