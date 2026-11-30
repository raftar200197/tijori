"use client";

import { ExternalLink, Share2, Trash2 } from "lucide-react";
import { useState } from "react";
import { api, type Item } from "@/lib/api";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { deleteItem, itemSelectors } from "@/lib/store/slices/items";
import { notify } from "@/lib/store/slices/ui";
import { fullDate, SOURCE_LABEL } from "@/lib/utils/format";
import { FieldList } from "../item/FieldList";
import { Bullets, Checklist } from "../item/ItemExtras";
import { ItemPreview } from "../item/ItemPreview";
import { Sheet } from "../ui/Sheet";
import { Spinner } from "../ui/Spinner";
import { Tags } from "../ui/Tags";

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-2">
      <h2 className="eyebrow">{title}</h2>
      {children}
    </section>
  );
}

function Meta({ item }: { item: Item }) {
  const rows = [
    ["Source", SOURCE_LABEL[item.source] ?? item.source],
    ["Saved", fullDate(item.created_at)],
    ...(item.event_date ? [["Happens", fullDate(item.event_date)]] : []),
  ];
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-md gap-y-1 text-body-sm">
      {rows.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-secondary">{k}</dt>
          <dd className="text-on-surface">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

async function shareItem(item: Item) {
  const url = item.file_url ?? item.url ?? api.items.fileUrl(item.id);
  if (navigator.share) {
    await navigator.share({ title: item.title ?? "Tijori item", url }).catch(() => undefined);
    return "shared";
  }
  await navigator.clipboard.writeText(url);
  return "copied";
}

export function ItemDetailSheet({ id, onClose }: { id: string | null; onClose: () => void }) {
  const dispatch = useAppDispatch();
  const item = useAppSelector((s) => (id ? itemSelectors.selectById(s.items, id) : undefined));
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const close = () => {
    setConfirming(false);
    onClose();
  };

  const onDelete = async () => {
    if (!item) return;
    setDeleting(true);
    const res = await dispatch(deleteItem(item.id));
    setDeleting(false);
    if (deleteItem.fulfilled.match(res)) close();
  };

  const onShare = async () => {
    if (!item) return;
    const how = await shareItem(item);
    if (how === "copied") dispatch(notify("info", "Link copied to clipboard."));
  };

  const footer = item && (
    <>
      {confirming ? (
        <>
          <p className="w-full text-body-sm text-on-surface">Delete this item for good? This can&apos;t be undone.</p>
          <button type="button" className="btn btn-secondary flex-1" onClick={() => setConfirming(false)} autoFocus>
            Keep
          </button>
          <button type="button" className="btn btn-danger flex-1" onClick={onDelete} disabled={deleting}>
            {deleting ? <Spinner size={16} label="Deleting" /> : <Trash2 size={16} />} Delete
          </button>
        </>
      ) : (
        <>
          <a
            href={item.file_url ?? item.url ?? api.items.fileUrl(item.id)}
            target="_blank"
            rel="noreferrer"
            className="btn btn-primary flex-1"
          >
            <ExternalLink size={16} /> Open
          </a>
          <button type="button" className="btn btn-secondary flex-1" onClick={onShare}>
            <Share2 size={16} /> Share
          </button>
          <button type="button" className="btn btn-secondary text-error" onClick={() => setConfirming(true)} aria-label="Delete">
            <Trash2 size={16} />
          </button>
        </>
      )}
    </>
  );

  return (
    <Sheet open={!!item} onClose={close} title={item?.title ?? "Item"} footer={footer}>
      {item && (
        <div className="flex flex-col gap-md">
          {item.status === "processing" && (
            <p className="flex items-center gap-2 rounded-md bg-surface px-3 py-2 text-body-sm">
              <Spinner size={14} /> Tijori is still reading this item…
            </p>
          )}
          {item.status === "failed" && (
            <p className="rounded-md bg-surface px-3 py-2 text-body-sm text-error">
              {item.error ?? "We couldn't read this item. The original is still saved."}
            </p>
          )}
          <ItemPreview item={item} />
          {item.summary && <p className="text-body-md text-on-surface">{item.summary}</p>}
          {item.context && (
            <Section title="Your note">
              <p className="text-body-md italic">“{item.context}”</p>
            </Section>
          )}
          {item.fields.length > 0 && (
            <Section title="Details">
              <FieldList fields={item.fields} />
            </Section>
          )}
          {item.checklist && (
            <Section title="Checklist">
              <Checklist entries={item.checklist} />
            </Section>
          )}
          {item.bullets && (
            <Section title="Summary">
              <Bullets items={item.bullets} />
            </Section>
          )}
          {item.tags.length > 0 && (
            <Section title="Tags">
              <Tags tags={item.tags} />
            </Section>
          )}
          <Meta item={item} />
        </div>
      )}
    </Sheet>
  );
}
