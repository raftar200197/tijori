export function Tags({ tags, max }: { tags: string[]; max?: number }) {
  const shown = max ? tags.slice(0, max) : tags;
  if (!shown.length) return null;
  return (
    <ul className="flex flex-wrap gap-1.5">
      {shown.map((t) => (
        <li key={t} className="rounded-full border border-tertiary px-2 py-0.5 font-mono text-label-sm uppercase text-secondary">
          {t}
        </li>
      ))}
    </ul>
  );
}
