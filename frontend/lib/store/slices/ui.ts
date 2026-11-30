import { createSlice, nanoid, type PayloadAction } from "@reduxjs/toolkit";

export type Tab = "retrieve" | "vault";
export type ToastTone = "success" | "error" | "info";

export interface Toast {
  id: string;
  tone: ToastTone;
  message: string;
}

interface UiState {
  tab: Tab;
  toasts: Toast[];
}

const initialState: UiState = { tab: "retrieve", toasts: [] };

const uiSlice = createSlice({
  name: "ui",
  initialState,
  reducers: {
    setTab(state, action: PayloadAction<Tab>) {
      state.tab = action.payload;
    },
    notify: {
      reducer(state, action: PayloadAction<Toast>) {
        state.toasts = [...state.toasts.slice(-2), action.payload];
      },
      prepare(tone: ToastTone, message: string) {
        return { payload: { id: nanoid(), tone, message } };
      },
    },
    dismissToast(state, action: PayloadAction<string>) {
      state.toasts = state.toasts.filter((t) => t.id !== action.payload);
    },
  },
});

export const { setTab, notify, dismissToast } = uiSlice.actions;
export default uiSlice.reducer;
