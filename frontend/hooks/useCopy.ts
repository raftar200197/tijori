"use client";

import { useCallback, useState } from "react";

/** Copies text and flips `copied` to true for 1.5 s. */
export function useCopy() {
  const [copied, setCopied] = useState(false);

  const copy = useCallback(async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
      return true;
    } catch {
      return false;
    }
  }, []);

  return { copied, copy };
}
