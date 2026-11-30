import { FileText, Image as ImageIcon, Link2, StickyNote } from "lucide-react";
import type { Item } from "@/lib/api";

const KIND_ICON = { image: ImageIcon, pdf: FileText, text: StickyNote, link: Link2 };

/** Small square thumbnail, or an icon when there is no image. */
export function ItemThumb({ item, size = 56 }: { item: Item; size?: number }) {
  const Icon = KIND_ICON[item.kind];
  return (
    <span
      className="relative flex shrink-0 items-center justify-center overflow-hidden rounded-md border border-tertiary bg-surface text-secondary"
      style={{ width: size, height: size }}
    >
      {item.thumbnail_url ? (
        // eslint-disable-next-line @next/next/no-img-element -- data/object URLs from mocks and R2
        <img src={item.thumbnail_url} alt="" className="size-full object-cover" loading="lazy" />
      ) : (
        <Icon size={size * 0.4} aria-hidden />
      )}
    </span>
  );
}
