import { ExternalLink, FileText } from "lucide-react";
import type { Item } from "@/lib/api";

/** Large preview of the original: image, PDF placeholder, text note or link. */
export function ItemPreview({ item, onOpen }: { item: Item; onOpen?: () => void }) {
  if (item.kind === "image" && item.file_url) {
    return (
      <a href={item.file_url} target="_blank" rel="noreferrer" onClick={onOpen} className="block">
        {/* eslint-disable-next-line @next/next/no-img-element -- data/object URLs from mocks and R2 */}
        <img
          src={item.file_url}
          alt={item.title ?? "Saved image"}
          className="aspect-3/4 max-h-105 w-full rounded-lg border border-tertiary bg-surface object-contain"
        />
      </a>
    );
  }

  if (item.kind === "pdf") {
    return (
      <a
        href={item.file_url ?? "#"}
        target="_blank"
        rel="noreferrer"
        onClick={onOpen}
        className="flex items-center gap-sm rounded-lg border border-tertiary bg-surface p-4 hover:border-secondary"
      >
        <FileText className="text-primary" aria-hidden />
        <span className="flex-1 truncate text-body-md text-on-surface">{item.title ?? "PDF document"}</span>
        <ExternalLink size={16} aria-hidden />
      </a>
    );
  }

  if (item.kind === "link" && item.url) {
    return (
      <a href={item.url} target="_blank" rel="noreferrer" onClick={onOpen} className="btn-link break-all text-body-sm">
        {item.url}
      </a>
    );
  }

  if (item.text) {
    return <p className="whitespace-pre-wrap rounded-lg bg-surface p-4 text-body-md text-on-surface">{item.text}</p>;
  }

  return null;
}
