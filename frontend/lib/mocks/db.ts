import type { Band, Item, Settings } from "../api/types";
import { buildSeedItems } from "./seed";

/** In-memory "database" for mock mode. Resets on page reload. */
export const db = {
  items: buildSeedItems(),
  settings: { voice_enabled: true, show_confidence: true, preferred_language: "hi-IN" } as Settings,
  /** file_key -> object URL of the file the user picked. */
  uploads: new Map<string, { url: string; file: File }>(),
  /** item id -> time it should finish "processing". */
  readyAt: new Map<string, number>(),
  /** session id -> last answer, so a follow-up like "Saturday" has context. */
  lastTurn: new Map<string, { band: Band; itemIds: string[] }>(),
};

export function resetDb() {
  db.items = buildSeedItems();
  db.readyAt.clear();
  db.lastTurn.clear();
}

export const delay = (ms = 400) => new Promise((r) => setTimeout(r, ms + Math.random() * 250));

let counter = 0;
export const uid = (prefix: string) => `${prefix}_${Date.now().toString(36)}${(counter++).toString(36)}`;

export const findItem = (id: string) => db.items.find((i) => i.id === id);

export function upsertItem(item: Item) {
  const idx = db.items.findIndex((i) => i.id === item.id);
  if (idx >= 0) db.items[idx] = item;
  else db.items.unshift(item);
}
