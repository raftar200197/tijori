import { useAppSelector } from "@/lib/store";

/** "92% match" label. Hidden when the user turns it off in Settings. */
export function ConfidenceBadge({ score }: { score: number }) {
  const show = useAppSelector((s) => s.settings.data.show_confidence);
  if (!show) return null;
  const tone = score >= 80 ? "border-success/40 text-success" : "border-tertiary text-secondary";
  return (
    <span className={`shrink-0 rounded-full border px-2 py-0.5 font-mono text-label-sm uppercase ${tone}`}>
      {score}% match
    </span>
  );
}
