"use client";

import { Mic, Square } from "lucide-react";
import { useCallback, useState } from "react";
import { useRecorder } from "@/hooks/useRecorder";
import { api } from "@/lib/api";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { notify } from "@/lib/store/slices/ui";
import { Spinner } from "../ui/Spinner";

/** Small mic that speaks the context note: records, then fills in the transcript via /voice/transcribe. */
export function VoiceNoteButton({ onText }: { onText: (text: string) => void }) {
  const dispatch = useAppDispatch();
  const { voice_enabled, preferred_language } = useAppSelector((s) => s.settings.data);
  const [transcribing, setTranscribing] = useState(false);

  const onAudio = useCallback(
    async (audio: Blob) => {
      setTranscribing(true);
      try {
        const res = await api.voice.transcribe(audio, preferred_language);
        if (res.error || !res.transcript) dispatch(notify("error", "Didn't catch that. Please try again."));
        else onText(res.transcript);
      } catch (e) {
        dispatch(notify("error", e instanceof Error ? e.message : "Couldn't transcribe. Try again."));
      } finally {
        setTranscribing(false);
      }
    },
    [dispatch, onText, preferred_language],
  );

  const onError = useCallback(
    (reason: "denied" | "unsupported") =>
      dispatch(notify("error", reason === "denied" ? "Mic access is blocked. Allow it in settings." : "Voice isn't supported here.")),
    [dispatch],
  );

  const { state, start, stop } = useRecorder({ onComplete: onAudio, onError });
  if (!voice_enabled) return null;

  const recording = state === "recording";
  return (
    <button
      type="button"
      onClick={recording ? stop : start}
      disabled={transcribing}
      aria-label={recording ? "Stop recording note" : "Speak the note"}
      aria-pressed={recording}
      className={`flex size-11 shrink-0 items-center justify-center rounded-full transition-colors disabled:opacity-80 ${
        recording ? "animate-pulse-ring bg-primary text-on-secondary" : "bg-surface text-secondary hover:bg-tertiary"
      }`}
    >
      {transcribing ? <Spinner size={16} label="Transcribing" /> : recording ? <Square size={14} fill="currentColor" /> : <Mic size={18} />}
    </button>
  );
}
