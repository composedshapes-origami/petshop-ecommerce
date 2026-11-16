import { useSession } from "~/stores/session";

import { Api, type ErrorResponse, type HttpResponse, type TokenRead } from "./generated/api";

/**
 * The only way to call the backend (coding_style.md). Never hand-write fetch to /api.
 *
 * - Browser: same-origin `/api/...` (Vite proxy in dev, Caddy in prod).
 * - SSR (Node): the internal service URL, e.g. http://backend:8000 in compose.
 */
const isServer = typeof window === "undefined";
const baseUrl = isServer ? (process.env.API_INTERNAL_URL ?? "http://localhost:8000") : "";

const REFRESH_PATH = "/api/v1/auth/refresh";

let refreshing: Promise<string | null> | null = null;

/**
 * Swap the refresh cookie for a new access token (D17). Single-flight: parallel
 * 401s share one refresh call, because a second call with the same cookie would
 * look like token reuse and revoke the session.
 */
export function refreshSession(): Promise<string | null> {
  if (isServer) return Promise.resolve(null);
  refreshing ??= (async () => {
    try {
      const res = await fetch(REFRESH_PATH, { method: "POST", credentials: "same-origin" });
      if (!res.ok) {
        useSession.getState().signOut();
        return null;
      }
      const body = (await res.json()) as TokenRead;
      useSession.getState().signIn(body.access_token);
      return body.access_token;
    } catch {
      useSession.getState().signOut();
      return null;
    } finally {
      refreshing = null;
    }
  })();
  return refreshing;
}

/**
 * SSR calls name themselves to the backend with the shared proxy secret, so its
 * per-IP limits don't count every page view against this server's one IP (D39).
 */
function withServerIdentity(init?: RequestInit): RequestInit | undefined {
  const secret = isServer ? process.env.PROXY_SECRET : undefined;
  if (!secret) return init;
  const headers = new Headers(init?.headers);
  headers.set("x-petshop-proxy-secret", secret);
  return { ...init, headers };
}

/** On a 401 from a protected call, refresh once and retry with the new token. */
async function fetchWithRefresh(
  input: RequestInfo | URL,
  rawInit?: RequestInit,
): Promise<Response> {
  const init = withServerIdentity(rawInit);
  const res = await fetch(input, { ...init, credentials: "same-origin" });
  const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
  if (res.status !== 401 || isServer || url.includes("/api/v1/auth/")) return res;

  const token = await refreshSession();
  if (!token) return res;
  const headers = new Headers(init?.headers);
  headers.set("Authorization", `Bearer ${token}`);
  return fetch(input, { ...init, headers, credentials: "same-origin" });
}

export const api = new Api({
  baseUrl,
  customFetch: fetchWithRefresh,
  securityWorker: () => {
    const token = useSession.getState().accessToken;
    return token ? { headers: { Authorization: `Bearer ${token}` } } : {};
  },
});

/** Narrow a thrown value to the generated client's failed response. */
export function isHttpResponse<T = unknown, E = unknown>(
  value: unknown,
): value is HttpResponse<T, E> {
  return typeof value === "object" && value !== null && "status" in value && "ok" in value;
}

/** The API's error `code` (coding_style.md: switch on code, never on message). */
export function apiErrorCode(err: unknown): string | null {
  if (!isHttpResponse<unknown, ErrorResponse>(err)) return null;
  return err.error?.error?.code ?? null;
}

export function apiErrorDetails(err: unknown): Record<string, unknown> {
  if (!isHttpResponse<unknown, ErrorResponse>(err)) return {};
  return (err.error?.error?.details as Record<string, unknown> | undefined) ?? {};
}
