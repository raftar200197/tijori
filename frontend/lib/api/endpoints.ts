import { API_URL, ApiError, friendlyMessage, request } from "./client";
import type {
  CreateItemRequest,
  Item,
  ItemListResponse,
  LanguageCode,
  QueryRequest,
  QueryResponse,
  SeedResponse,
  Settings,
  TranscribeResponse,
  UploadUrlRequest,
  UploadUrlResponse,
} from "./types";

/**
 * Every backend call lives here. The mock implementation in lib/mocks
 * satisfies the same `TijoriApi` type, so swapping is a one-line change.
 */
export const realApi = {
  items: {
    getUploadUrl: (body: UploadUrlRequest) =>
      request<UploadUrlResponse>("/items/upload-url", { method: "POST", body }),

    /** PUT the file straight to R2 using the presigned URL. */
    uploadToStorage: async (uploadUrl: string, file: File, headers?: Record<string, string>) => {
      try {
        const res = await fetch(uploadUrl, {
          method: "PUT",
          body: file,
          headers: headers ?? { "Content-Type": file.type },
        });
        if (!res.ok) throw new ApiError(res.status, "upload_failed", "Upload failed. Please try again.");
      } catch (err) {
        if (err instanceof ApiError) throw err;
        throw new ApiError(0, "network", friendlyMessage("network"));
      }
    },

    /** One-call multipart upload. Vercel caps bodies at 4.5 MB, so it is the fallback only. */
    uploadMultipart: (file: File, source: string, contextText: string | null) => {
      const form = new FormData();
      form.append("file", file, file.name);
      form.append("source", source);
      if (contextText) form.append("context_text", contextText);
      return request<{ item: Item }>("/items/upload", { method: "POST", body: form });
    },

    create: (body: CreateItemRequest) => request<{ item: Item }>("/items", { method: "POST", body }),

    list: (cursor: string | null = null, limit = 30) =>
      request<ItemListResponse>(`/items?limit=${limit}${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ""}`),

    get: (id: string) => request<Item>(`/items/${id}`),

    /** The endpoint redirects (302) to the file, so we just hand back its URL. */
    fileUrl: (id: string) => `${API_URL}/api/items/${id}/file`,

    remove: (id: string) => request<void>(`/items/${id}`, { method: "DELETE" }),
  },

  voice: {
    transcribe: (audio: Blob, languageHint?: LanguageCode | null) => {
      const form = new FormData();
      form.append("audio", audio, "query.webm");
      if (languageHint) form.append("language_hint", languageHint);
      return request<TranscribeResponse>("/voice/transcribe", { method: "POST", body: form });
    },

    /** Returns MP3 bytes, or null when the client should fall back to the browser voice. */
    speak: async (text: string, language: LanguageCode): Promise<Blob | null> => {
      const res = await request<Response>("/voice/speak", { method: "POST", body: { text, language }, raw: true });
      return res.blob();
    },
  },

  query: {
    ask: (body: QueryRequest) => request<QueryResponse>("/query", { method: "POST", body }),
  },

  settings: {
    get: () => request<Settings>("/settings"),
    update: (patch: Partial<Settings>) => request<Settings>("/settings", { method: "PATCH", body: patch }),
  },

  dev: {
    /** Needs the X-Admin-Key header, so it only works in mock mode from the browser. */
    seed: (reset = true) =>
      request<SeedResponse>("/dev/seed", { method: "POST", body: { reset, process_with_ai: false } }),
  },

  health: () => request<{ status: string }>("/health"),
};

export type TijoriApi = typeof realApi;
