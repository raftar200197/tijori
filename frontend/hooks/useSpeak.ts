"use client";

import { useCallback, useRef } from "react";
import { api, ApiError, type LanguageCode } from "@/lib/api";

/**
 * Speaks `speakable_text` (never `answer_text`, which may hold sensitive values).
 * Uses backend TTS audio when available, otherwise the browser's voice.
 */
export function useSpeak() {
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const cancel = useCallback(() => {
    audioRef.current?.pause();
    if (typeof speechSynthesis !== "undefined") speechSynthesis.cancel();
  }, []);

  const speak = useCallback(
    async (text: string, language: LanguageCode) => {
      if (!text) return;
      cancel();
      try {
        const audio = await api.voice.speak(text, language);
        if (audio) {
          const el = new Audio(URL.createObjectURL(audio));
          audioRef.current = el;
          await el.play();
          return;
        }
      } catch (err) {
        // 400 = the backend refused the text (e.g. it holds a PAN). Never read it out locally either.
        if (err instanceof ApiError && err.status === 400) return;
      }
      if (typeof speechSynthesis === "undefined") return;
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = language;
      speechSynthesis.speak(utter);
    },
    [cancel],
  );

  return { speak, cancel };
}
