import { realApi, type TijoriApi } from "./endpoints";
import { mockApi } from "../mocks/api";

/**
 * Single entry point for all API calls.
 * Hits the real backend by default; set NEXT_PUBLIC_USE_MOCKS=true to use the in-memory mocks.
 */
export const USE_MOCKS = process.env.NEXT_PUBLIC_USE_MOCKS === "true";

export const api: TijoriApi = USE_MOCKS ? mockApi : realApi;

export * from "./types";
export { ApiError, friendlyMessage, toApiError } from "./client";
