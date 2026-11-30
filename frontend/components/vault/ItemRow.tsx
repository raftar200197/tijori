import { AlertCircle } from "lucide-react";
import type { Item } from "@/lib/api";
import { shortTime } from "@/lib/utils/format";
import { ItemThumb } from "../item/ItemThumb";
import { Spinner } from "../ui/Spinner";
import { Tags } from "../ui/Tags";

function Status({ item }: { item: Item }) {
  if (item.status === "processing") {
    return (
      <span className="flex items-center gap-1.5 text-body-sm text-secondary">
        <Spinner size={12} label="Processing" /> Reading…
      </span>
    );
  }
  if (item.status === "failed") {
    return (
      <span className="flex items-center gap-1.5 text-body-sm text-error">
        <AlertCircle size={14} aria-hidden /> Couldn&apos;t read this item
      </span>
    );
  }
  return <Tags tags={item.tags} max={3} />;
}

export function ItemRow({ item, onOpen }: { item: Item; onOpen: (id: string) => void }) {
  return (
    <li style={{ viewTransitionName: `item-${item.id}` }}>
      <button
        type="button"
        onClick={() => onOpen(item.id)}
        className="flex w-full items-center gap-sm rounded-lg px-2 py-2.5 text-left transition-colors hover:bg-surface active:bg-surface"
      >
        <ItemThumb item={item} />
        <span className="flex min-w-0 flex-1 flex-col gap-1">
          <span className="flex items-baseline gap-2">
            <span className="truncate text-body-md font-medium text-on-surface">
              {item.title ?? (item.status === "processing" ? "New item" : "Untitled")}
            </span>
            <time dateTime={item.created_at} className="ml-auto shrink-0 font-mono text-label-sm text-secondary">
              {shortTime(item.created_at)}
            </time>
          </span>
          <Status item={item} />
        </span>
      </button>
    </li>
  );
}
