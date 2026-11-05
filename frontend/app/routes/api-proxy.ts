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
];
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

async function forward(request: Request): Promise<Response> {
  const { pathname, search } = new URL(request.url);
  const target = process.env.API_INTERNAL_URL ?? "http://localhost:8000";
  const headers = new Headers(request.headers);
  for (const name of REQUEST_HEADERS_TO_DROP) headers.delete(name);
  const hasBody = request.method !== "GET" && request.method !== "HEAD";

  let upstream: Response;
  try {
    // Buffered so a retry can send it again. Uploads are capped at 10 MB by the backend.
    const body = hasBody ? await request.arrayBuffer() : undefined;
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

export function loader({ request }: Route.LoaderArgs) {
  return forward(request);
}

export function action({ request }: Route.ActionArgs) {
  return forward(request);
}
