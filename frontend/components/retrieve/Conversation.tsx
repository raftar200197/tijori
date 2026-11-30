"use client";

import { useEffect, useRef } from "react";
import { useAppSelector } from "@/lib/store";
import { TurnView } from "./TurnView";

/** Scrolling list of question/answer turns; keeps the newest in view. */
export function Conversation() {
  const turns = useAppSelector((s) => s.retrieve.turns);
  const endRef = useRef<HTMLDivElement>(null);
  const last = turns.at(-1);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns.length, last?.status, last?.selectedId, last?.response?.query_id]);

  return (
    <>
      <ol className="flex flex-col gap-md pb-6" aria-live="polite">
        {turns.map((t) => (
          <TurnView key={t.id} turn={t} />
        ))}
      </ol>
      {/* Scroll margin keeps the newest turn clear of the sticky composer and its fade. */}
      <div ref={endRef} className="scroll-mb-28" />
    </>
  );
}
