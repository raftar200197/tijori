"use client";

import { Send } from "lucide-react";
import { useCallback, useState } from "react";
import { useAsk } from "@/hooks/useAsk";
import { useRecorder } from "@/hooks/useRecorder";
import { api, type LanguageCode } from "@/lib/api";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { notify } from "@/lib/store/slices/ui";
import { MicButton } from "./MicButton";
import { TranscriptReview } from "./TranscriptReview";
import { Waveform } from "./Waveform";

type Phase = { name: "idle" } | { name: "transcribing" } | { name: "review"; transcript: string; language: LanguageCode | null };

/** Bottom input: big mic (voice flow) plus a text field. */
export function Composer() {
  const dispatch = useAppDispatch();
  const { voice_enabled, preferred_language } = useAppSelector((s) => s.settings.data);
  const busy = useAppSelector((s) => s.retrieve.turns.at(-1)?.status === "loading");
  const { ask, stopSpeaking } = useAsk();
  const [phase, setPhase] = useState<Phase>({ name: "idle" });
  const [text, setText] = useState("");

  // Flow 2, step 1: transcribe the recording.
  const onAudio = useCallback(
    async (audio: Blob) => {
      setPhase({ name: "transcribing" });
      try {
        const res = await api.voice.transcribe(audio, preferred_language);
        if (res.error || !res.transcript) {
          setPhase({ name: "idle" });
          ask("", "voice"); // backend answers with the "unclear_speech" reason
          return;
        }
        setPhase({ name: "review", transcript: res.transcript, language: res.language });
      } catch (e) {
        setPhase({ name: "idle" });
        dispatch(notify("error", e instanceof Error ? e.message : "Couldn't transcribe. Try again."));
      }
    },
    [ask, dispatch, preferred_language],
  );

  const onMicError = useCallback(
    (reason: "denied" | "unsupported") =>
      dispatch(
        notify("error", reason === "denied" ? "Mic access is blocked. Allow it in your browser settings." : "Voice isn't supported here. Type instead."),
      ),
    [dispatch],
  );

  const recorder = useRecorder({ onComplete: onAudio, onError: onMicError });

  const startListening = async () => {
    stopSpeaking();
    await recorder.start();
  };

  const submitTranscript = useCallback(
    (value: string) => {
      if (phase.name !== "review") return;
      setPhase({ name: "idle" });
      ask(value, "voice", phase.language);
    },
    [ask, phase],
  );

  if (phase.name === "review") {
    return <TranscriptReview transcript={phase.transcript} onSubmit={submitTranscript} onCancel={() => setPhase({ name: "idle" })} />;
  }

  const recording = recorder.state === "recording";

  return (
    <div className="flex items-center gap-sm">
      {recording ? (
        <div className="flex h-12 min-w-0 flex-1 animate-fade-up items-center gap-sm overflow-hidden rounded-full border border-tertiary bg-neutral px-4">
          <span className="eyebrow shrink-0 text-primary">Listening</span>
          <Waveform analyser={recorder.analyser} />
        </div>
      ) : (
        <form
          className="relative flex-1"
          onSubmit={(e) => {
            e.preventDefault();
            if (!text.trim() || busy) return;
            ask(text.trim(), "text");
            setText("");
          }}
        >
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={phase.name === "transcribing" ? "Transcribing…" : "Ask Tijori…"}
            aria-label="Ask a question"
            disabled={phase.name === "transcribing"}
            className="input h-12 pr-12"
          />
          <button
            type="submit"
            aria-label="Send"
            disabled={!text.trim() || busy}
            className="absolute right-1 top-1 flex size-10 items-center justify-center rounded-full bg-secondary text-on-secondary transition-opacity disabled:opacity-0"
          >
            <Send size={16} />
          </button>
        </form>
      )}
      {voice_enabled && (
        <MicButton
          state={phase.name === "transcribing" ? "busy" : recording ? "recording" : "idle"}
          onStart={startListening}
          onStop={recorder.stop}
        />
      )}
    </div>
  );
}
