import type { AppLoadContext } from "react-router";

import type { Route } from "./+types/api-proxy";

/**
 * Forwards same-origin /api calls to FastAPI where no proxy sits in front of the
 * site, such as Render (D34). Cookies and the Origin check depend on the browser
 * seeing one origin. Vite in dev and Caddy in compose.prod answer /api first.
 */

const REQUEST_HEADERS_TO_DROP = [
  "connection",
  "content-length",
  "host",
  "keep-alive",
  "te",
  "transfer-encoding",
  "upgrade",
  // Only this proxy may set these (D39); a browser's copies are dropped.
  "x-petshop-client-ip",
  "x-petshop-proxy-secret",
];

/** Uploads are 10 MB plus multipart framing; the backend caps each route again (D39). */
export const MAX_BODY_BYTES = 10 * 1024 * 1024 + 64 * 1024;

class BodyTooLarge extends Error {}

/** Reads the body, refusing it as soon as it passes the cap. */
async function readCapped(request: Request): Promise<ArrayBuffer | undefined> {
  const declared = Number(request.headers.get("content-length") ?? 0);
  if (declared > MAX_BODY_BYTES) throw new BodyTooLarge();
  if (!request.body) return undefined;
  const chunks: Uint8Array[] = [];
  let size = 0;
  const reader = request.body.getReader();
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > MAX_BODY_BYTES) {
      void reader.cancel();
      throw new BodyTooLarge();
    }
    chunks.push(value);
  }
  const body = new Uint8Array(size);
  let offset = 0;
  for (const chunk of chunks) {
    body.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return body.buffer;
}
// fetch() has already decoded the body, so its old encoding and length no longer apply.
const RESPONSE_HEADERS_TO_DROP = [
  "connection",
  "content-encoding",
  "content-length",
  "keep-alive",
  "transfer-encoding",
];

/** A free Render service can take about a minute to wake from sleep. */
const WAKE_WAIT_MS = 75_000;
const RETRY_EVERY_MS = 3_000;

/**
 * True for the host's own "still starting" answer. FastAPI's errors are always
 * JSON, so its deliberate 503s (such as EMAIL_UNAVAILABLE) are never retried.
 */
function isHostStillStarting(res: Response): boolean {
  return (
    [502, 503, 504].includes(res.status) &&
    !res.headers.get("content-type")?.includes("application/json")
  );
}

async function fetchWaitingForWake(url: string, init: RequestInit): Promise<Response> {
  const deadline = Date.now() + WAKE_WAIT_MS;
  for (;;) {
    const canRetry = () => Date.now() < deadline && !init.signal?.aborted;
    try {
      const res = await fetch(url, init);
      if (!isHostStillStarting(res) || !canRetry()) return res;
    } catch (error) {
      if (!canRetry()) throw error;
    }
    await new Promise((resolve) => setTimeout(resolve, RETRY_EVERY_MS));
  }
}

async function forward(request: Request, context: AppLoadContext | undefined): Promise<Response> {
  const { pathname, search } = new URL(request.url);
  const target = process.env.API_INTERNAL_URL ?? "http://localhost:8000";
  const headers = new Headers(request.headers);
  for (const name of REQUEST_HEADERS_TO_DROP) headers.delete(name);
  // The backend trusts this IP only with the shared secret (D39). Behind Render's
  // edge it would otherwise see this server's IP for every shopper.
  const secret = process.env.PROXY_SECRET;
  if (secret && context?.clientIp) {
    headers.set("x-petshop-proxy-secret", secret);
    headers.set("x-petshop-client-ip", context.clientIp);
  }
  const hasBody = request.method !== "GET" && request.method !== "HEAD";

  let body: ArrayBuffer | undefined;
  try {
    // Buffered so a retry can send it again.
    body = hasBody ? await readCapped(request) : undefined;
  } catch (error) {
    if (!(error instanceof BodyTooLarge)) throw error;
    return Response.json(
      { error: { code: "BODY_TOO_LARGE", message: "Permintaan terlalu besar." } },
      { status: 413 },
    );
  }

  let upstream: Response;
  try {
    upstream = await fetchWaitingForWake(`${target}${pathname}${search}`, {
      method: request.method,
      headers,
      redirect: "manual",
      signal: request.signal,
      ...(body ? { body } : {}),
    });
  } catch (error) {
    console.error("API proxy could not reach the backend", error);
    return Response.json(
      {
        error: { code: "API_UNAVAILABLE", message: "The server is unavailable. Please try again." },
      },
      { status: 502 },
    );
  }

  const responseHeaders = new Headers(upstream.headers);
  for (const name of RESPONSE_HEADERS_TO_DROP) responseHeaders.delete(name);
  return new Response(upstream.body, { status: upstream.status, headers: responseHeaders });
}

export function loader({ request, context }: Route.LoaderArgs) {
  return forward(request, context);
}

export function action({ request, context }: Route.ActionArgs) {
  return forward(request, context);
}
