import { Api, type HttpResponse } from "./generated/api";

/**
 * The only way to call the backend (coding_style.md). Never hand-write fetch to /api.
 *
 * - Browser: same-origin `/api/...` (Vite proxy in dev, Caddy in prod).
 * - SSR (Node): the internal service URL, e.g. http://backend:8000 in compose.
 */
const baseUrl =
  typeof window === "undefined" ? (process.env.API_INTERNAL_URL ?? "http://localhost:8000") : "";

export const api = new Api({ baseUrl });

export interface ApiErrorBody {
  error: { code: string; message: string; details?: Record<string, unknown> };
}

/** Narrow a thrown value to the generated client's failed response. */
export function isHttpResponse<T = unknown, E = unknown>(
  value: unknown,
): value is HttpResponse<T, E> {
  return typeof value === "object" && value !== null && "status" in value && "ok" in value;
}
