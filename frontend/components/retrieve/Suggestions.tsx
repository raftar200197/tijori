const EXAMPLES = [
  "Is weekend ki movie ka ticket dikhao",
  "Mera PAN number kya hai",
  "Mom ne grocery mein kya bola tha",
  "Show me the whiteboard notes on the metric",
  "Kal ki flight ka boarding pass",
  "WiFi password kya hai",
  "Train ticket dikhao",
];

/** Empty-state intro with tappable example questions. */
export function Suggestions({ onPick }: { onPick: (text: string) => void }) {
  return (
    <div className="flex animate-fade-up flex-col gap-md pt-md">
      <div>
        <h1 className="font-display text-headline-app text-on-surface">
          Ask for anything<span className="text-primary">.</span>
        </h1>
        <p className="mt-2 text-body-md text-secondary">Tap the mic and speak in Hindi, English, Kannada, Telugu or a mix.</p>
      </div>
      <div className="flex flex-col gap-2">
        <p className="eyebrow">Try asking</p>
        <ul className="flex flex-wrap gap-2">
          {EXAMPLES.map((q) => (
            <li key={q}>
              <button
                type="button"
                onClick={() => onPick(q)}
                className="rounded-full border border-tertiary px-3 py-1.5 text-left text-body-sm text-secondary transition-colors hover:border-secondary hover:text-on-surface"
              >
                {q}
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
