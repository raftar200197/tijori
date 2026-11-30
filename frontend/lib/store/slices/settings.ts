import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { api, toApiError, type Settings } from "@/lib/api";
import { notify } from "./ui";

interface SettingsState {
  data: Settings;
  /** Snapshot taken before an optimistic update, restored if it fails. */
  previous: Settings | null;
  loaded: boolean;
}

const initialState: SettingsState = {
  data: { voice_enabled: true, show_confidence: true, preferred_language: null },
  previous: null,
  loaded: false,
};

export const fetchSettings = createAsyncThunk("settings/fetch", async (_, { rejectWithValue }) => {
  try {
    return await api.settings.get();
  } catch (e) {
    return rejectWithValue(toApiError(e));
  }
});

/** Optimistic: the toggle flips immediately and rolls back if the request fails. */
export const updateSettings = createAsyncThunk(
  "settings/update",
  async (patch: Partial<Settings>, { dispatch, rejectWithValue }) => {
    try {
      return await api.settings.update(patch);
    } catch (e) {
      dispatch(notify("error", "Couldn't save that setting."));
      return rejectWithValue(toApiError(e));
    }
  },
);

const settingsSlice = createSlice({
  name: "settings",
  initialState,
  reducers: {},
  extraReducers: (b) => {
    b.addCase(fetchSettings.fulfilled, (s, a) => {
      s.data = a.payload;
      s.loaded = true;
    });
    b.addCase(fetchSettings.rejected, (s) => {
      s.loaded = true;
    });
    b.addCase(updateSettings.pending, (s, a) => {
      s.previous = s.data;
      s.data = { ...s.data, ...a.meta.arg };
    });
    b.addCase(updateSettings.fulfilled, (s, a) => {
      s.data = a.payload;
    });
    b.addCase(updateSettings.rejected, (s) => {
      if (s.previous) s.data = s.previous;
    });
  },
});

export default settingsSlice.reducer;
