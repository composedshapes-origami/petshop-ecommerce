// @vitest-environment node
// The proxy runs on the Node server, where browser limits on headers do not apply.
import { afterEach, describe, expect, it, vi } from "vitest";

import { action, loader, MAX_BODY_BYTES } from "~/routes/api-proxy";

type LoaderArgs = Parameters<typeof loader>[0];
type ActionArgs = Parameters<typeof action>[0];

function stubUpstream(response: Response) {
  const upstream = vi.fn<typeof fetch>().mockResolvedValue(response);
  vi.stubGlobal("fetch", upstream);
  return upstream;
}

afterEach(() => {
  vi.useRealTimers();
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

  it("waits for a sleeping backend, then resends the body", async () => {
    vi.useFakeTimers();
    const upstream = vi
      .fn<typeof fetch>()
      .mockRejectedValueOnce(new TypeError("fetch failed"))
      .mockResolvedValueOnce(new Response("starting", { status: 502 }))
      .mockResolvedValueOnce(new Response("{}", { status: 201 }));
    vi.stubGlobal("fetch", upstream);
    const request = new Request("https://shop.example/api/v1/admin/media", {
      method: "POST",
      body: "image-bytes",
    });

    const pending = action({ request } as ActionArgs);
    await vi.advanceTimersByTimeAsync(6_000);
    const res = await pending;

    expect(res.status).toBe(201);
    expect(upstream).toHaveBeenCalledTimes(3);
    expect(await new Response(upstream.mock.calls[2]?.[1]?.body).text()).toBe("image-bytes");
  });

  it("doesn't retry FastAPI's own 503", async () => {
    const upstream = stubUpstream(
      Response.json({ error: { code: "EMAIL_UNAVAILABLE", message: "x" } }, { status: 503 }),
    );

    const res = await loader({
      request: new Request("https://shop.example/api/v1/x"),
    } as LoaderArgs);

    expect(res.status).toBe(503);
    expect(upstream).toHaveBeenCalledTimes(1);
  });

  it("answers 502 in the API's error shape once the wait runs out", async () => {
    vi.useFakeTimers();
    vi.spyOn(console, "error").mockImplementation(() => {});
    vi.stubGlobal("fetch", vi.fn<typeof fetch>().mockRejectedValue(new TypeError("fetch failed")));

    const pending = loader({
      request: new Request("https://shop.example/api/v1/me"),
    } as LoaderArgs);
    await vi.advanceTimersByTimeAsync(80_000);
    const res = await pending;

    expect(res.status).toBe(502);
    expect(await res.json()).toEqual({
      error: { code: "API_UNAVAILABLE", message: "The server is unavailable. Please try again." },
    });
  });

  it("sends the trusted client IP with the proxy secret and drops forged copies", async () => {
    vi.stubEnv("PROXY_SECRET", "s".repeat(40));
    const upstream = stubUpstream(new Response("{}"));
    const request = new Request("https://shop.example/api/v1/cart", {
      headers: { "X-Petshop-Client-IP": "6.6.6.6", "X-Petshop-Proxy-Secret": "guess" },
    });

    await loader({ request, context: { clientIp: "203.0.113.7" } } as unknown as LoaderArgs);

    const sent = new Headers(upstream.mock.calls[0]?.[1]?.headers);
    expect(sent.get("x-petshop-client-ip")).toBe("203.0.113.7");
    expect(sent.get("x-petshop-proxy-secret")).toBe("s".repeat(40));
  });

  it("forwards no proxy headers without a secret", async () => {
    const upstream = stubUpstream(new Response("{}"));
    const request = new Request("https://shop.example/api/v1/cart", {
      headers: { "X-Petshop-Client-IP": "6.6.6.6", "X-Petshop-Proxy-Secret": "guess" },
    });

    await loader({ request, context: { clientIp: "203.0.113.7" } } as unknown as LoaderArgs);

    const sent = new Headers(upstream.mock.calls[0]?.[1]?.headers);
    expect(sent.has("x-petshop-client-ip")).toBe(false);
    expect(sent.has("x-petshop-proxy-secret")).toBe(false);
  });

  it("refuses bodies over the cap without calling the backend", async () => {
    const upstream = stubUpstream(new Response("{}"));
    const big = new Uint8Array(MAX_BODY_BYTES + 1);
    const declared = await action({
      request: new Request("https://shop.example/api/v1/admin/media", {
        method: "POST",
        body: big,
      }),
    } as ActionArgs);
    const streamed = await action({
      request: new Request("https://shop.example/api/v1/admin/media", {
        method: "POST",
        body: new ReadableStream({
          start(controller) {
            controller.enqueue(big);
            controller.close();
          },
        }),
        duplex: "half",
      } as RequestInit),
    } as ActionArgs);

    expect(declared.status).toBe(413);
    expect(streamed.status).toBe(413);
    expect(((await streamed.json()) as { error: { code: string } }).error.code).toBe(
      "BODY_TOO_LARGE",
    );
    expect(upstream).not.toHaveBeenCalled();
  });
});
