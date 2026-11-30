import { createAsyncThunk, createSlice, nanoid, type PayloadAction } from "@reduxjs/toolkit";
import { api, toApiError, type LanguageCode, type QueryResponse } from "@/lib/api";
import type { RootState } from "../index";

export interface Turn {
  id: string;
  text: string;
  inputMode: "voice" | "text";
  status: "loading" | "done" | "error";
  response: QueryResponse | null;
  /** Item the user picked from a medium-band list. */
  selectedId: string | null;
  error: string | null;
}

interface RetrieveState {
  sessionId: string | null;
  turns: Turn[];
}

const initialState: RetrieveState = { sessionId: null, turns: [] };

export const askQuery = createAsyncThunk(
  "retrieve/ask",
  async (
    { text, inputMode, language }: { text: string; inputMode: "voice" | "text"; language?: LanguageCode | null; turnId: string },
    { getState, rejectWithValue },
  ) => {
    try {
      const state = getState() as RootState;
      return await api.query.ask({
        session_id: state.retrieve.sessionId,
        text,
        language: language ?? null,
        input_mode: inputMode,
      });
    } catch (e) {
      return rejectWithValue(toApiError(e));
    }
  },
);

const findTurn = (s: RetrieveState, id: string) => s.turns.find((t) => t.id === id);

const retrieveSlice = createSlice({
  name: "retrieve",
  initialState,
  reducers: {
    selectResult(s, a: PayloadAction<{ turnId: string; itemId: string }>) {
      const turn = findTurn(s, a.payload.turnId);
      if (turn) turn.selectedId = a.payload.itemId;
    },
    newSession(s) {
      s.sessionId = null;
      s.turns = [];
    },
  },
  extraReducers: (b) => {
    b.addCase(askQuery.pending, (s, a) => {
      const { text, inputMode, turnId } = a.meta.arg;
      s.turns.push({ id: turnId, text, inputMode, status: "loading", response: null, selectedId: null, error: null });
    });
    b.addCase(askQuery.fulfilled, (s, a) => {
      const turn = findTurn(s, a.meta.arg.turnId);
      s.sessionId = a.payload.session_id;
      if (turn) Object.assign(turn, { status: "done", response: a.payload });
    });
    b.addCase(askQuery.rejected, (s, a) => {
      const turn = findTurn(s, a.meta.arg.turnId);
      const msg = (a.payload as { message: string } | undefined)?.message ?? "Something went wrong.";
      if (turn) Object.assign(turn, { status: "error", error: msg });
    });
  },
});

export const newTurnId = () => nanoid();
export const { selectResult, newSession } = retrieveSlice.actions;
export default retrieveSlice.reducer;
