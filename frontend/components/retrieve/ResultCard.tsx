import type { QueryResult } from "@/lib/api";
import { FieldList } from "../item/FieldList";
import { Bullets, Checklist } from "../item/ItemExtras";
import { ItemPreview } from "../item/ItemPreview";
import { ConfidenceBadge } from "./ConfidenceBadge";

/** Full result: original file plus extracted facts. */
export function ResultCard({ result }: { result: QueryResult }) {
  const { item, score } = result;

  return (
    <article className="card flex animate-fade-up flex-col gap-sm !p-4">
      <header className="flex items-start gap-2">
        <h3 className="flex-1 text-body-md font-semibold text-on-surface">{item.title}</h3>
        <ConfidenceBadge score={score} />
      </header>
      <ItemPreview item={item} />
      {item.checklist && <Checklist entries={item.checklist} />}
      {item.bullets && <Bullets items={item.bullets} />}
      {item.fields.length > 0 && <FieldList fields={item.fields} />}
    </article>
  );
}
