"use client";

import { useEffect, useRef } from "react";

const BAR_W = 3;
const GAP = 3;

/** Live mic level bars drawn from an AnalyserNode. Fills its container width. */
export function Waveform({ analyser }: { analyser: AnalyserNode | null }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx || !analyser) return;

    // Match the canvas buffer to its CSS size so bars stay crisp and never overflow.
    const resize = () => {
      const dpr = window.devicePixelRatio || 1;
      canvas.width = canvas.clientWidth * dpr;
      canvas.height = canvas.clientHeight * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(canvas);

    const data = new Uint8Array(analyser.frequencyBinCount);
    const color = getComputedStyle(canvas).color;
    let raf = 0;

    const draw = () => {
      const width = canvas.clientWidth;
      const height = canvas.clientHeight;
      const bars = Math.max(1, Math.floor((width + GAP) / (BAR_W + GAP)));
      analyser.getByteFrequencyData(data);
      ctx.clearRect(0, 0, width, height);
      ctx.fillStyle = color;
      for (let i = 0; i < bars; i++) {
        const v = data[Math.floor((i / bars) * data.length * 0.6)] / 255;
        const h = Math.max(BAR_W, v * height);
        ctx.beginPath();
        ctx.roundRect(i * (BAR_W + GAP), (height - h) / 2, BAR_W, h, BAR_W / 2);
        ctx.fill();
      }
      raf = requestAnimationFrame(draw);
    };
    draw();
    return () => {
      cancelAnimationFrame(raf);
      observer.disconnect();
    };
  }, [analyser]);

  return <canvas ref={ref} className="h-7 w-0 min-w-0 flex-1 text-primary" aria-hidden />;
}
