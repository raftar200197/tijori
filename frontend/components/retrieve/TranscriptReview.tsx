"use client";

import { Send, X } from "lucide-react";
import { useEffect, useState } from "react";

const AUTO_SUBMIT_MS = 2000;

interface TranscriptReviewProps {
  transcript: string;
  onSubmit: (text: string) => void;
  onCancel: () => void;
}

/** Shows the transcript as editable text and sends it after 2 s unless the user edits it. */
export function TranscriptReview({ transcript, onSubmit, onCancel }: TranscriptReviewProps) {
  const [text, setText] = useState(transcript);
  const [edited, setEdited] = useState(false);

  useEffect(() => {
    if (edited) return;
    const timer = setTimeout(() => onSubmit(transcript), AUTO_SUBMIT_MS);
    return () => clearTimeout(timer);
  }, [edited, transcript, onSubmit]);

  return (
    <form
      className="flex animate-fade-up flex-col gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        if (text.trim()) onSubmit(text.trim());
      }}
    >
      <div className="relative overflow-hidden rounded-full">
        <input
          value={text}
          onChange={(e) => {
            setText(e.target.value);
            setEdited(true);
          }}
          aria-label="Edit what you said"
          className="input h-12 pr-24"
        />
        {!edited && (
          <span
            className="absolute bottom-0 left-0 h-0.5 bg-primary"
            style={{ animation: `grow ${AUTO_SUBMIT_MS}ms linear forwards` }}
            aria-hidden
          />
        )}
        <div className="absolute inset-y-0 right-1 flex items-center gap-1">
          <button type="button" onClick={onCancel} aria-label="Discard" className="rounded-full p-2 text-secondary hover:bg-surface">
            <X size={18} />
          </button>
          <button type="submit" aria-label="Send now" className="rounded-full bg-secondary p-2 text-on-secondary">
            <Send size={16} />
          </button>
        </div>
      </div>
      <p className="px-4 text-caption text-secondary">{edited ? "Edit and press send" : "Sending… tap the text to edit"}</p>
      <style>{`@keyframes grow { from { width: 0 } to { width: 100% } }`}</style>
    </form>
  );
}
