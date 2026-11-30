import { Mic, Square } from "lucide-react";
import { Spinner } from "../ui/Spinner";

interface MicButtonProps {
  state: "idle" | "recording" | "busy";
  onStart: () => void;
  onStop: () => void;
}

/** Large round mic. Pulses while recording; spinner while transcribing. */
export function MicButton({ state, onStart, onStop }: MicButtonProps) {
  const recording = state === "recording";
  return (
    <button
      type="button"
      onClick={recording ? onStop : onStart}
      disabled={state === "busy"}
      aria-label={recording ? "Stop listening" : "Ask by voice"}
      aria-pressed={recording}
      className={`flex size-14 shrink-0 items-center justify-center rounded-full text-on-secondary transition-all active:scale-95 disabled:opacity-80 ${
        recording ? "animate-pulse-ring bg-primary" : "bg-secondary hover:bg-on-surface"
      }`}
    >
      {state === "busy" ? <Spinner size={22} label="Transcribing" /> : recording ? <Square size={20} fill="currentColor" /> : <Mic size={24} />}
    </button>
  );
}
