"use client";

import { Inbox, Plus, RotateCw } from "lucide-react";
import { useEffect, useState } from "react";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { fetchItems, itemSelectors } from "@/lib/store/slices/items";
import { EmptyState } from "../ui/EmptyState";
import { Spinner } from "../ui/Spinner";
import { AddItemSheet } from "./AddItemSheet";
import { ItemDetailSheet } from "./ItemDetailSheet";
import { ItemGroups, ItemListSkeleton } from "./ItemGroups";
import { UploadingRows } from "./UploadingRows";

export function VaultView() {
  const dispatch = useAppDispatch();
  const items = useAppSelector((s) => itemSelectors.selectAll(s.items));
  const { status, error, nextCursor, loadedOnce, uploads } = useAppSelector(
    (s) => s.items,
  );
  const [openId, setOpenId] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);

  useEffect(() => {
    if (!loadedOnce) dispatch(fetchItems(null));
  }, [dispatch, loadedOnce]);

  const body = () => {
    if (status === "loading" && !items.length) return <ItemListSkeleton />;
    if (uploads.length && !items.length) return null; // the uploading rows say enough
    if (status === "error" && !items.length) {
      return (
        <EmptyState
          icon={<RotateCw size={20} />}
          title="Couldn't load your vault"
          body={error ?? undefined}
          action={
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => dispatch(fetchItems(null))}
            >
              Try again
            </button>
          }
        />
      );
    }
    if (!items.length) {
      return (
        <EmptyState
          icon={<Inbox size={20} />}
          title="Nothing saved yet"
          body="Save tickets, IDs, notes and links. Ask for them later."
          action={
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => setAdding(true)}
            >
              <Plus size={16} /> Save something
            </button>
          }
        />
      );
    }
    return (
      <>
        <ItemGroups items={items} onOpen={setOpenId} />
        {nextCursor && (
          <div className="flex justify-center py-md">
            <button
              type="button"
              className="btn btn-secondary"
              disabled={status === "loadingMore"}
              onClick={() => dispatch(fetchItems(nextCursor))}
            >
              {status === "loadingMore" ? <Spinner size={16} /> : null} Load
              more
            </button>
          </div>
        )}
      </>
    );
  };

  return (
    <div className="flex flex-col gap-sm px-4 pb-28 pt-2">
      <div className="flex items-end justify-between px-2 pb-2">
        <div>
          <h1 className="font-display text-headline-app text-on-surface">
            Vault
          </h1>
          <p className="text-body-sm text-secondary">
            {/* The API has no total count, so show "30+" while more pages exist. */}
            {items.length
              ? `${items.length}${nextCursor ? "+" : ""} items saved`
              : "Your personal vault"}
          </p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => setAdding(true)}
        >
          <Plus size={16} /> Add
        </button>
      </div>
      <UploadingRows uploads={uploads} />
      {body()}
      <AddItemSheet open={adding} onClose={() => setAdding(false)} />
      <ItemDetailSheet id={openId} onClose={() => setOpenId(null)} />
    </div>
  );
}
