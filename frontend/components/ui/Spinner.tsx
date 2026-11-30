export function Spinner({ size = 18, label = "Loading" }: { size?: number; label?: string }) {
  return (
    <span
      role="status"
      aria-label={label}
      className="inline-block shrink-0 animate-spin rounded-full border-2 border-current border-t-transparent"
      style={{ width: size, height: size }}
    />
  );
}

/** Three bouncing dots, used while Tijori is "thinking". */
export function TypingDots() {
  return (
    <span role="status" aria-label="Searching" className="inline-flex gap-1">
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className="size-1.5 animate-bounce rounded-full bg-secondary"
          style={{ animationDelay: `${i * 120}ms` }}
        />
      ))}
    </span>
  );
}
