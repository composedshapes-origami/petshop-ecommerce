// @vitest-environment node
// The proxy runs on the Node server, where browser limits on headers do not apply.
import { afterEach, describe, expect, it, vi } from "vitest";

import { action, loader } from "~/routes/api-proxy";

type LoaderArgs = Parameters<typeof loader>[0];
type ActionArgs = Parameters<typeof action>[0];

function stubUpstream(response: Response) {
  const upstream = vi.fn<typeof fetch>().mockResolvedValue(response);
  vi.stubGlobal("fetch", upstream);
  return upstream;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("api proxy", () => {
  it("forwards path, query, method, body and the browser's headers", async () => {
    vi.stubEnv("API_INTERNAL_URL", "https://api.example");
    const upstream = stubUpstream(new Response("{}", { status: 202 }));
    const request = new Request("https://shop.example/api/v1/auth/request-code?a=1", {
      method: "POST",
      body: '{"email":"a@b.c"}',
      headers: {
        Origin: "https://shop.example",
        Cookie: "refresh=x",
        "X-Forwarded-For": "203.0.113.9",
      },
    });

    const res = await action({ request } as ActionArgs);

    expect(res.status).toBe(202);
    const [url, init] = upstream.mock.calls[0] ?? [];
    expect(url).toBe("https://api.example/api/v1/auth/request-code?a=1");
    expect(init?.method).toBe("POST");
    const sent = new Headers(init?.headers);
    expect(sent.get("origin")).toBe("https://shop.example");
    expect(sent.get("cookie")).toBe("refresh=x");
    expect(sent.get("x-forwarded-for")).toBe("203.0.113.9");
    expect(sent.has("host")).toBe(false);
    expect(await new Response(init?.body).text()).toBe('{"email":"a@b.c"}');
  });

  it("sends no body on GET", async () => {
    const upstream = stubUpstream(new Response("{}"));
    await loader({ request: new Request("https://shop.example/api/v1/brand") } as LoaderArgs);
    expect(upstream.mock.calls[0]?.[1]).not.toHaveProperty("body");
  });

  it("keeps every Set-Cookie and error status, and drops stale encoding headers", async () => {
    const headers = new Headers({ "Content-Encoding": "gzip", "Content-Length": "99" });
    headers.append("Set-Cookie", "a=1; Path=/");
    headers.append("Set-Cookie", "b=2; Path=/");
    stubUpstream(new Response('{"error":{}}', { status: 401, headers }));

    const res = await loader({
      request: new Request("https://shop.example/api/v1/me"),
    } as LoaderArgs);

    expect(res.status).toBe(401);
    expect(res.headers.getSetCookie()).toEqual(["a=1; Path=/", "b=2; Path=/"]);
    expect(res.headers.has("content-encoding")).toBe(false);
    expect(res.headers.has("content-length")).toBe(false);
  });

  it("answers 502 in the API's error shape when the backend is unreachable", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockRejectedValue(new TypeError("fetch failed")));

    const res = await loader({
      request: new Request("https://shop.example/api/v1/me"),
    } as LoaderArgs);

    expect(res.status).toBe(502);
    expect(await res.json()).toEqual({
      error: { code: "API_UNAVAILABLE", message: "The server is unavailable. Please try again." },
    });
  });
});
