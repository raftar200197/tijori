"use client";

import { useCallback } from "react";
import type { LanguageCode } from "@/lib/api";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { askQuery, newTurnId } from "@/lib/store/slices/retrieve";
import { useSpeak } from "./useSpeak";

/** Sends a question and, for voice questions with voice on, speaks the safe answer. */
export function useAsk() {
  const dispatch = useAppDispatch();
  const voiceEnabled = useAppSelector((s) => s.settings.data.voice_enabled);
  const { speak, cancel } = useSpeak();

  const ask = useCallback(
    async (text: string, inputMode: "voice" | "text", language?: LanguageCode | null) => {
      cancel();
      const res = await dispatch(askQuery({ text, inputMode, language, turnId: newTurnId() }));
      if (askQuery.fulfilled.match(res) && voiceEnabled && inputMode === "voice") {
        // Only speakable_text goes to TTS: it never contains sensitive values.
        speak(res.payload.speakable_text, res.payload.language);
      }
    },
    [dispatch, voiceEnabled, speak, cancel],
  );

  return { ask, stopSpeaking: cancel };
}
