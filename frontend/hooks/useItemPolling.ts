"use client";

import { useEffect } from "react";
import { useAppDispatch, useAppSelector } from "@/lib/store";
import { itemSelectors, refreshItem } from "@/lib/store/slices/items";

const INTERVAL_MS = 2000;

/** Polls GET /items/{id} every 2 s for any item still processing. */
export function useItemPolling() {
  const dispatch = useAppDispatch();
  const processingIds = useAppSelector((s) =>
    itemSelectors
      .selectAll(s.items)
      .filter((i) => i.status === "processing")
      .map((i) => i.id)
      .join(","),
  );

  useEffect(() => {
    if (!processingIds) return;
    const ids = processingIds.split(",");
    const timer = setInterval(() => ids.forEach((id) => dispatch(refreshItem(id))), INTERVAL_MS);
    return () => clearInterval(timer);
  }, [processingIds, dispatch]);
}
