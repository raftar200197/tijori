import type { Item } from "@/lib/api";
import { groupByDay } from "@/lib/utils/format";
import { ItemRow } from "./ItemRow";

export function ItemGroups({ items, onOpen }: { items: Item[]; onOpen: (id: string) => void }) {
  return (
    <div className="flex flex-col gap-md">
      {groupByDay(items).map((group) => (
        <section key={group.label} aria-label={group.label}>
          <h2 className="eyebrow mb-1 px-2">{group.label}</h2>
          <ul className="flex flex-col">
            {group.items.map((item) => (
              <ItemRow key={item.id} item={item} onOpen={onOpen} />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}

export function ItemListSkeleton() {
  return (
    <ul className="flex flex-col gap-2" aria-label="Loading items">
      {Array.from({ length: 6 }, (_, i) => (
        <li key={i} className="flex items-center gap-sm px-2 py-2.5">
          <span className="size-14 animate-pulse rounded-md bg-surface" />
          <span className="flex flex-1 flex-col gap-2">
            <span className="h-4 w-3/4 animate-pulse rounded bg-surface" />
            <span className="h-3 w-1/3 animate-pulse rounded bg-surface" />
          </span>
        </li>
      ))}
    </ul>
  );
}
