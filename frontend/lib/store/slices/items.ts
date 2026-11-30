import { createAsyncThunk, createEntityAdapter, createSlice } from "@reduxjs/toolkit";
import { api, ApiError, toApiError, type Item } from "@/lib/api";
import { notify } from "./ui";

const adapter = createEntityAdapter<Item>({
  sortComparer: (a, b) => b.created_at.localeCompare(a.created_at),
});

/** Vercel rejects request bodies above 4.5 MB. */
const MULTIPART_MAX_BYTES = 4.5 * 1024 * 1024;

type LoadStatus = "idle" | "loading" | "loadingMore" | "error";

const initialState = adapter.getInitialState({
  status: "idle" as LoadStatus,
  error: null as string | null,
  nextCursor: null as string | null,
  loadedOnce: false,
  saving: false,
  /** Saves in flight, shown as placeholder rows until the backend returns the item. */
  uploads: [] as { id: string; name: string }[],
});

/** Short label for a save in flight. */
function uploadName(input: SaveInput) {
  if (input.type === "file") return input.file.name;
  if (input.type === "link") return input.url;
  return input.text.slice(0, 60);
}

export const fetchItems = createAsyncThunk(
  "items/fetch",
  async (cursor: string | null = null, { rejectWithValue }) => {
    try {
      return await api.items.list(cursor);
    } catch (e) {
      return rejectWithValue(toApiError(e));
    }
  },
);

export const refreshItem = createAsyncThunk("items/refresh", async (id: string, { rejectWithValue }) => {
  try {
    return await api.items.get(id);
  } catch (e) {
    return rejectWithValue(toApiError(e));
  }
});

export type SaveInput = (
  | { type: "file"; file: File; context: string }
  | { type: "text"; text: string; context: string }
  | { type: "link"; url: string; context: string }
) & {
  /** Where the item came from; defaults to "app". */
  source?: string;
};

/** Flow 1: (presigned URL -> upload to storage ->) POST /items. */
export const saveItem = createAsyncThunk("items/save", async (input: SaveInput, { dispatch, rejectWithValue }) => {
  try {
    const common = { source: input.source ?? "app", context_text: input.context.trim() || null };
    let result: { item: Item };

    if (input.type === "file") {
      const { file } = input;
      const { file_key, upload_url, headers } = await api.items.getUploadUrl({
        filename: file.name,
        mime_type: file.type,
        size_bytes: file.size,
      });
      try {
        await api.items.uploadToStorage(upload_url, file, headers);
        result = await api.items.create({ ...common, file_key });
      } catch (err) {
        // A blocked direct upload (e.g. storage CORS) looks like a network error.
        // Fall back to the one-call multipart upload when the file fits Vercel's limit.
        if (!(err instanceof ApiError && err.code === "network") || file.size > MULTIPART_MAX_BYTES) throw err;
        result = await api.items.uploadMultipart(file, common.source, common.context_text);
      }
    } else if (input.type === "text") {
      result = await api.items.create({ ...common, text: input.text.trim() });
    } else {
      result = await api.items.create({ ...common, url: input.url.trim() });
    }

    dispatch(notify("success", "Saved. Tijori is reading it now."));
    return result.item;
  } catch (e) {
    const err = toApiError(e);
    dispatch(notify("error", err.message));
    return rejectWithValue(err);
  }
});

export const deleteItem = createAsyncThunk("items/delete", async (id: string, { dispatch, rejectWithValue }) => {
  try {
    await api.items.remove(id);
    dispatch(notify("success", "Deleted."));
    return id;
  } catch (e) {
    const err = toApiError(e);
    dispatch(notify("error", err.message));
    return rejectWithValue(err);
  }
});

const itemsSlice = createSlice({
  name: "items",
  initialState,
  reducers: {},
  extraReducers: (b) => {
    b.addCase(fetchItems.pending, (s, a) => {
      s.status = a.meta.arg ? "loadingMore" : "loading";
      s.error = null;
    });
    b.addCase(fetchItems.fulfilled, (s, a) => {
      if (!a.meta.arg) adapter.setAll(s, a.payload.items);
      else adapter.upsertMany(s, a.payload.items);
      s.nextCursor = a.payload.next_cursor;
      s.status = "idle";
      s.loadedOnce = true;
    });
    b.addCase(fetchItems.rejected, (s, a) => {
      s.status = "error";
      s.error = (a.payload as { message: string } | undefined)?.message ?? "Couldn't load your items.";
    });
    b.addCase(refreshItem.fulfilled, (s, a) => {
      adapter.upsertOne(s, a.payload);
    });
    b.addCase(saveItem.pending, (s, a) => {
      s.saving = true;
      s.uploads.push({ id: a.meta.requestId, name: uploadName(a.meta.arg) });
    });
    b.addCase(saveItem.fulfilled, (s, a) => {
      s.saving = false;
      s.uploads = s.uploads.filter((u) => u.id !== a.meta.requestId);
      adapter.upsertOne(s, a.payload);
    });
    b.addCase(saveItem.rejected, (s, a) => {
      s.saving = false;
      s.uploads = s.uploads.filter((u) => u.id !== a.meta.requestId);
    });
    b.addCase(deleteItem.fulfilled, (s, a) => {
      adapter.removeOne(s, a.payload);
    });
  },
});

export const itemSelectors = adapter.getSelectors();
export default itemsSlice.reducer;
