export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

/** Normalized error every API call throws. `code` matches backend `error` fields. */
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const FRIENDLY: Record<string, string> = {
  network: "Can't reach Tijori. Check your connection and try again.",
  file_too_large: "File is over 5 MB. Please compress and try again.",
  unsupported_type: "That file type isn't supported yet.",
  unclear_speech: "Didn't catch that. Please try again.",
  not_found: "That item no longer exists.",
  invalid_request: "Some details are missing or invalid.",
  rate_limited: "Too many requests. Please wait a moment and try again.",
  unknown: "Something went wrong. Please try again.",
};

export function friendlyMessage(code: string, fallback?: string) {
  return FRIENDLY[code] ?? fallback ?? FRIENDLY.unknown;
}

/** Converts anything thrown into a plain, serializable error for Redux. */
export function toApiError(err: unknown): { status: number; code: string; message: string } {
  if (err instanceof ApiError) return { status: err.status, code: err.code, message: err.message };
  return { status: 0, code: "unknown", message: friendlyMessage("unknown") };
}

type Options = Omit<RequestInit, "body"> & { body?: unknown; raw?: boolean };

/** JSON fetch wrapper for all /api calls. */
export async function request<T>(path: string, { body, raw, headers, ...init }: Options = {}): Promise<T> {
  const isForm = body instanceof FormData;
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api${path}`, {
      ...init,
      headers: isForm || body === undefined ? headers : { "Content-Type": "application/json", ...headers },
      body: isForm ? body : body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network", friendlyMessage("network"));
  }

  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    const code = data.error ?? (res.status === 404 ? "not_found" : "unknown");
    // Backend messages are written for users, so prefer them over our defaults.
    throw new ApiError(res.status, code, data.message ?? friendlyMessage(code));
  }

  if (raw) return res as T;
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}
