import { ApiError, friendlyMessage } from "../api/client";
import type { TijoriApi } from "../api/endpoints";
import type { CreateItemRequest, Item, Settings } from "../api/types";
import { ALLOWED_TYPES, MAX_FILE_BYTES } from "../utils/files";
import { db, delay, findItem, resetDb, uid, upsertItem } from "./db";
import { detectLanguage, runQuery } from "./retrieve";

// Mock implementation of every endpoint in lib/api/endpoints.ts.

const PAGE = 30;
const PROCESSING_MS = 4000;

/** Demo phrases returned by the fake speech-to-text, in order. */
const DEMO_TRANSCRIPTS = [
  "Is weekend ki movie ka ticket dikhao",
  "Saturday ki movie ticket",
  "Mera PAN number kya hai",
  "Mom ne grocery mein kya bola tha",
  "Show me the whiteboard notes on the metric",
  "Kal ki flight ka boarding pass",
  "WiFi password kya hai",
  "Train ticket dikhao",
];
let transcriptIndex = 0;

function notFound(): never {
  throw new ApiError(404, "not_found", friendlyMessage("not_found"));
}

/** Pretend the worker finished: fill in a title and tags once processing time has passed. */
function settle(item: Item): Item {
  const readyAt = db.readyAt.get(item.id);
  if (item.status !== "processing" || !readyAt || Date.now() < readyAt) return item;
  db.readyAt.delete(item.id);
  const label = item.context || item.text?.slice(0, 40) || item.url || "Saved item";
  const ready: Item = {
    ...item,
    status: "ready",
    title: label.length > 48 ? `${label.slice(0, 45)}…` : label,
    summary: item.context ? `Saved with note: "${item.context}".` : "Saved from Tijori.",
    tags: [item.kind, item.source],
  };
  upsertItem(ready);
  return ready;
}

function kindFor(body: CreateItemRequest, mime: string | null): Item["kind"] {
  if (body.text) return "text";
  if (body.url) return "link";
  return mime === "application/pdf" ? "pdf" : "image";
}

export const mockApi: TijoriApi = {
  items: {
    async getUploadUrl({ filename, mime_type, size_bytes }) {
      await delay(200);
      if (size_bytes > MAX_FILE_BYTES) throw new ApiError(413, "file_too_large", friendlyMessage("file_too_large"));
      if (!ALLOWED_TYPES[mime_type]) throw new ApiError(415, "unsupported_type", friendlyMessage("unsupported_type"));
      const ext = filename.split(".").pop() ?? "bin";
      const file_key = `uploads/mock/${uid("f")}.${ext}`;
      return {
        file_key,
        upload_url: `mock://${file_key}`,
        expires_in: 600,
        method: "PUT",
        headers: { "Content-Type": mime_type },
      };
    },

    async uploadToStorage(uploadUrl, file) {
      await delay(500);
      db.uploads.set(uploadUrl.replace("mock://", ""), { url: URL.createObjectURL(file), file });
    },

    async uploadMultipart(file, source, contextText) {
      const { file_key, upload_url } = await mockApi.items.getUploadUrl({
        filename: file.name,
        mime_type: file.type,
        size_bytes: file.size,
      });
      await mockApi.items.uploadToStorage(upload_url, file);
      return mockApi.items.create({ file_key, source, context_text: contextText });
    },

    async create(body) {
      await delay(300);
      const upload = body.file_key ? db.uploads.get(body.file_key) : undefined;
      const mime = upload?.file.type ?? null;
      const kind = kindFor(body, mime);
      const item: Item = {
        id: uid("itm"),
        status: "processing",
        kind,
        mime_type: mime,
        size_bytes: upload?.file.size ?? null,
        source: body.source,
        context: body.context_text ?? null,
        created_at: new Date().toISOString(),
        doc_type: null,
        title: null,
        summary: null,
        tags: [],
        event_date: null,
        fields: [],
        checklist: null,
        bullets: null,
        supersedes_item_id: null,
        superseded_by: null,
        thumbnail_url: kind === "image" ? (upload?.url ?? null) : null,
        file_url: upload?.url ?? body.url ?? null,
        text: body.text ?? null,
        url: body.url ?? null,
        error: null,
      };
      upsertItem(item);
      db.readyAt.set(item.id, Date.now() + PROCESSING_MS);
      return { item };
    },

    async list(cursor = null, limit = PAGE) {
      await delay(450);
      const start = cursor ? Number(cursor) : 0;
      const page = db.items.slice(start, start + limit).map(settle);
      const next = start + limit < db.items.length ? String(start + limit) : null;
      return { items: page, next_cursor: next };
    },

    async get(id) {
      await delay(250);
      const item = findItem(id);
      if (!item) notFound();
      return settle(item);
    },

    fileUrl: (id) => findItem(id)?.file_url ?? "",

    async remove(id) {
      await delay(350);
      if (!findItem(id)) notFound();
      db.items = db.items.filter((i) => i.id !== id);
    },
  },

  voice: {
    async transcribe(audio) {
      await delay(700);
      if (audio.size < 1500) return { transcript: "", language: null, confidence: 0.12, error: "unclear_speech" };
      const transcript = DEMO_TRANSCRIPTS[transcriptIndex++ % DEMO_TRANSCRIPTS.length];
      return { transcript, language: detectLanguage(transcript), confidence: 0.91 };
    },
    // null tells the app to use the browser's built-in voice instead of an MP3.
    async speak() {
      return null;
    },
  },

  query: {
    async ask(body) {
      await delay(900);
      return runQuery(body);
    },
  },

  settings: {
    async get() {
      await delay(150);
      return { ...db.settings };
    },
    async update(patch: Partial<Settings>) {
      await delay(200);
      db.settings = { ...db.settings, ...patch };
      return { ...db.settings };
    },
  },

  dev: {
    async seed() {
      await delay(500);
      resetDb();
      return { created: db.items.length, item_ids: db.items.map((i) => i.id) };
    },
  },

  async health() {
    return { status: "ok (mock)" };
  },
};
