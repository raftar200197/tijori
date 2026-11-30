"use client";

import { Check, Copy } from "lucide-react";
import { useCopy } from "@/hooks/useCopy";

interface CopyButtonProps {
  value: string;
  label: string;
  onCopied?: () => void;
}

export function CopyButton({ value, label, onCopied }: CopyButtonProps) {
  const { copied, copy } = useCopy();

  return (
    <button
      type="button"
      aria-label={copied ? "Copied" : `Copy ${label}`}
      onClick={async () => (await copy(value)) && onCopied?.()}
      className={`inline-flex size-8 items-center justify-center rounded-full transition-colors hover:bg-tertiary ${copied ? "text-success" : "text-secondary"}`}
    >
      {copied ? <Check size={16} /> : <Copy size={16} />}
    </button>
  );
}
