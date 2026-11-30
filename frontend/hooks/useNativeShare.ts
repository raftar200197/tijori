"use client";

import { useEffect } from "react";
import { useAppDispatch } from "@/lib/store";
import { saveItem } from "@/lib/store/slices/items";
import { notify, setTab } from "@/lib/store/slices/ui";
import { validateFile } from "@/lib/utils/files";

/** What the Android app hands over when something is shared into Tijori. */
type SharedItem =
  | { kind: "file"; name: string; type: string; base64: string }
  | { kind: "text"; text: string };

declare global {
  interface Window {
    /** Injected by the Android WebView only. */
    TijoriNative?: { takeSharedItem(): string | null };
  }
}

/** Fired by the Android app when a share arrives while Tijori is already open. */
const SHARE_EVENT = "tijori:share";

function toFile({ name, type, base64 }: { name: string; type: string; base64: string }) {
  const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
  return new File([bytes], name, { type });
}

/**
 * Picks up items shared from other apps (Android share sheet) and saves them
 * through the normal upload flow, then shows the Vault.
 */
export function useNativeShare() {
  const dispatch = useAppDispatch();

  useEffect(() => {
    const native = window.TijoriNative;
    if (!native) return;

    const take = () => {
      const raw = native.takeSharedItem();
      if (!raw) return;
      const shared = JSON.parse(raw) as SharedItem;
      dispatch(setTab("vault"));

      if (shared.kind === "file") {
        const file = toFile(shared);
        const problem = validateFile(file);
        if (problem) {
          dispatch(notify("error", problem));
          return;
        }
        dispatch(saveItem({ type: "file", file, context: "", source: "share" }));
        return;
      }

      const text = shared.text.trim();
      const isLink = /^https?:\/\/\S+$/i.test(text);
      dispatch(
        saveItem(
          isLink
            ? { type: "link", url: text, context: "", source: "share" }
            : { type: "text", text, context: "", source: "share" },
        ),
      );
    };

    take(); // app was opened by the share
    window.addEventListener(SHARE_EVENT, take);
    return () => window.removeEventListener(SHARE_EVENT, take);
  }, [dispatch]);
}
