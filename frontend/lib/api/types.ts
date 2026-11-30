// Shapes mirror the backend API reference. Keep in sync with FastAPI models.

export type ItemStatus = "processing" | "ready" | "failed";
export type ItemKind = "image" | "pdf" | "text" | "link";
export type DocType =
  | "movie_ticket"
  | "pan_card"
  | "grocery_list"
  | "whiteboard"
  | "flight_ticket"
  | "boarding_pass"
  | "wifi"
  | "other"
  // The backend may add more types (e.g. train_ticket); keep autocomplete for known ones.
  | (string & {});

export type LanguageCode = "hi-IN" | "en-IN" | "kn-IN" | "te-IN";

export interface ItemField {
  key: string;
  label: string;
  value: string;
  sensitive: boolean;
  /** Backend-provided mask for sensitive values, e.g. "••••••234K". */
  masked_value: string | null;
}

export interface ChecklistEntry {
  text: string;
  done: boolean;
}

export interface Item {
  id: string;
  status: ItemStatus;
  kind: ItemKind;
  mime_type: string | null;
  size_bytes: number | null;
  source: string;
  context: string | null;
  created_at: string;
  doc_type: DocType | null;
  title: string | null;
  summary: string | null;
  tags: string[];
  event_date: string | null;
  fields: ItemField[];
  checklist: ChecklistEntry[] | null;
  bullets: string[] | null;
  supersedes_item_id: string | null;
  superseded_by: string | null;
  thumbnail_url: string | null;
  file_url: string | null;
  text: string | null;
  url: string | null;
  error: string | null;
}

// ---- Items (Vault tab) ----

export interface UploadUrlRequest {
  filename: string;
  mime_type: string;
  size_bytes: number;
}

export interface UploadUrlResponse {
  file_key: string;
  upload_url: string;
  expires_in: number;
  method?: "PUT";
  /** Headers to send with the PUT, e.g. Content-Type. */
  headers?: Record<string, string>;
}

/** Exactly one of file_key, text or url must be set. */
export interface CreateItemRequest {
  file_key?: string;
  text?: string;
  url?: string;
  source: string;
  context_text?: string | null;
  context_audio_key?: string | null;
}

export interface ItemListResponse {
  items: Item[];
  next_cursor: string | null;
}

// ---- Voice ----

export interface TranscribeResponse {
  transcript: string;
  language: LanguageCode | null;
  confidence: number | null;
  error?: "unclear_speech";
}

// ---- Retrieve ----

export type Band = "high" | "medium" | "low";
export type LowReason = "no_items_of_type" | "no_match" | "still_processing" | "unclear_speech";

export interface QueryRequest {
  session_id: string | null;
  text: string;
  language: LanguageCode | null;
  input_mode: "voice" | "text";
}

export interface QueryResult {
  item: Item;
  score: number;
  matched_fields?: string[];
}

export interface QueryResponse {
  query_id: string;
  session_id: string;
  band: Band;
  language: LanguageCode;
  normalized_query?: {
    text: string;
    doc_types?: DocType[];
    doc_type: DocType | null;
    entities?: string[];
    date_from: string | null;
    date_to: string | null;
  };
  results: QueryResult[];
  answer_text: string;
  speakable_text: string;
  reason: LowReason | null;
}

// ---- Settings ----

export interface Settings {
  voice_enabled: boolean;
  show_confidence: boolean;
  /** null = auto-detect. */
  preferred_language: LanguageCode | null;
}

export interface SeedResponse {
  created: number;
  item_ids: string[];
}
