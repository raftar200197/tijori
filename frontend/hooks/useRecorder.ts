"use client";

import { useCallback, useEffect, useRef, useState } from "react";

const SILENCE_MS = 1500;
const MAX_MS = 15_000;
const SILENCE_LEVEL = 0.02; // RMS below this counts as silence

interface Options {
  onComplete: (audio: Blob) => void;
  onError: (reason: "denied" | "unsupported") => void;
}

/**
 * Records from the mic. Stops after 1.5 s of silence (once the user has spoken)
 * or 15 s total. Exposes an AnalyserNode so a waveform can be drawn.
 */
export function useRecorder({ onComplete, onError }: Options) {
  const [state, setState] = useState<"idle" | "recording">("idle");
  const [analyser, setAnalyser] = useState<AnalyserNode | null>(null);
  const cleanupRef = useRef<() => void>(() => {});
  const recorderRef = useRef<MediaRecorder | null>(null);
  const onCompleteRef = useRef(onComplete);
  const onErrorRef = useRef(onError);
  useEffect(() => {
    onCompleteRef.current = onComplete;
    onErrorRef.current = onError;
  });

  const stop = useCallback(() => {
    if (recorderRef.current?.state === "recording") recorderRef.current.stop();
  }, []);

  const start = useCallback(async () => {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      onErrorRef.current("unsupported");
      return;
    }
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      onErrorRef.current("denied");
      return;
    }

    const ctx = new AudioContext();
    const node = ctx.createAnalyser();
    node.fftSize = 1024;
    ctx.createMediaStreamSource(stream).connect(node);

    const recorder = new MediaRecorder(stream);
    const chunks: Blob[] = [];
    recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    recorder.onstop = () => {
      cleanupRef.current();
      onCompleteRef.current(new Blob(chunks, { type: recorder.mimeType }));
    };

    // Silence detection loop
    const samples = new Float32Array(node.fftSize);
    const startedAt = performance.now();
    let lastSound = startedAt;
    let heardSpeech = false;
    let raf = 0;
    const tick = () => {
      node.getFloatTimeDomainData(samples);
      const rms = Math.sqrt(samples.reduce((sum, v) => sum + v * v, 0) / samples.length);
      const t = performance.now();
      if (rms > SILENCE_LEVEL) {
        lastSound = t;
        heardSpeech = true;
      }
      const silentTooLong = heardSpeech && t - lastSound > SILENCE_MS;
      if (silentTooLong || t - startedAt > MAX_MS) recorder.stop();
      else raf = requestAnimationFrame(tick);
    };

    cleanupRef.current = () => {
      cancelAnimationFrame(raf);
      stream.getTracks().forEach((tr) => tr.stop());
      ctx.close();
      setAnalyser(null);
      setState("idle");
      recorderRef.current = null;
    };

    recorderRef.current = recorder;
    recorder.start();
    setAnalyser(node);
    setState("recording");
    raf = requestAnimationFrame(tick);
  }, []);

  useEffect(() => () => cleanupRef.current(), []);

  return { state, analyser, start, stop };
}
