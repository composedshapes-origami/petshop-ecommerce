// @vitest-environment node
import { describe, expect, it } from "vitest";

import { jsonLdText } from "~/components/ui/JsonLd";
import {
  analyticsEnabled,
  clientIp,
  contentSecurityPolicy,
  newNonce,
  parseOrigins,
  securityHeaders,
  staticFileHeaders,
} from "../server/security.js";

function directives(csp: string): Map<string, string[]> {
  return new Map(
    csp.split("; ").map((d) => {
      const [name = "", ...values] = d.split(" ");
      return [name, values];
    }),
  );
}

describe("CSP (D30, D39)", () => {
  it("allows our nonce and Midtrans, nothing inline or eval", () => {
    const csp = directives(contentSecurityPolicy({ nonce: "abc" }));
    expect(csp.get("script-src")).toEqual([
      "'self'",
      "'nonce-abc'",
      "https://app.midtrans.com",
      "https://app.sandbox.midtrans.com",
    ]);
    expect(csp.get("frame-src")).toEqual([
      "https://app.midtrans.com",
      "https://app.sandbox.midtrans.com",
      "https://www.google.com/maps/",
    ]);
    expect(csp.get("connect-src")).toEqual(["'self'", "https://*.midtrans.com"]);
    expect(csp.get("object-src")).toEqual(["'none'"]);
    expect(csp.get("frame-ancestors")).toEqual(["'none'"]);
    expect(csp.get("base-uri")).toEqual(["'self'"]);
    expect(csp.get("form-action")).toEqual(["'self'"]);
    expect(csp.has("upgrade-insecure-requests")).toBe(false);
    const all = [...csp.values()].flat();
    expect(all).not.toContain("'unsafe-eval'");
    expect(csp.get("script-src")).not.toContain("'unsafe-inline'");
  });

  it("lets only our own service worker and manifest load (D46)", () => {
    for (const analytics of [false, true]) {
      const csp = directives(contentSecurityPolicy({ nonce: "abc", analytics }));
      expect(csp.get("worker-src")).toEqual(["'self'"]);
      expect(csp.get("manifest-src")).toEqual(["'self'"]);
    }
    // Push services are called by the backend, not the page.
    const csp = directives(contentSecurityPolicy({ nonce: "abc" }));
    expect(csp.get("connect-src")?.join(" ")).not.toMatch(/push|fcm|mozilla|apple|windows/);
  });

  it("serves the service worker uncached, everything else as before", () => {
    expect(staticFileHeaders("/app/build/client/sw.js")).toEqual({
      "Cache-Control": "no-cache",
      "Service-Worker-Allowed": "/",
    });
    expect(staticFileHeaders("C:\\app\\build\\client\\sw.js")["Cache-Control"]).toBe("no-cache");
    expect(staticFileHeaders("/app/build/client/favicon.ico")).toEqual({});
    expect(staticFileHeaders("/app/build/client/assets/sw.js.map")).toEqual({});
  });

  it("adds Google's GA4 hosts only when analytics is on, and no inline script (D42)", () => {
    const off = directives(contentSecurityPolicy({ nonce: "abc" }));
    // The contact page's map frame (P12) is the only Google entry without analytics.
    expect(
      [...off.values()].flat().join(" ").replace("https://www.google.com/maps/", ""),
    ).not.toMatch(/google/);
    const on = directives(contentSecurityPolicy({ nonce: "abc", analytics: true }));
    expect(on.get("script-src")).toEqual([
      "'self'",
      "'nonce-abc'",
      "https://app.midtrans.com",
      "https://app.sandbox.midtrans.com",
      "https://www.googletagmanager.com",
    ]);
    expect(on.get("connect-src")).toEqual([
      "'self'",
      "https://*.midtrans.com",
      "https://*.google-analytics.com",
      "https://*.analytics.google.com",
      "https://www.googletagmanager.com",
    ]);
    expect(on.get("img-src")).toEqual([
      "'self'",
      "data:",
      "blob:",
      "https://*.google-analytics.com",
      "https://www.googletagmanager.com",
    ]);
    expect(on.get("script-src")).not.toContain("'unsafe-inline'");
    // Everything else is the same as without analytics.
    for (const name of ["default-src", "style-src", "font-src", "frame-src", "object-src"]) {
      expect(on.get(name)).toEqual(off.get(name));
    }
    expect(analyticsEnabled(" g-test1234 ")).toBe(true);
    expect(analyticsEnabled("")).toBe(false);
    expect(analyticsEnabled(undefined)).toBe(false);
    expect(analyticsEnabled("UA-1-1")).toBe(false);
  });

  it("adds image hosts, https upgrades and the report endpoint", () => {
    const csp = directives(
      contentSecurityPolicy({
        nonce: "n",
        imageOrigins: ["https://cdn.toko.id"],
        https: true,
        reportUri: "/csp-report",
      }),
    );
    expect(csp.get("img-src")).toContain("https://cdn.toko.id");
    expect(csp.has("upgrade-insecure-requests")).toBe(true);
    expect(csp.get("report-uri")).toEqual(["/csp-report"]);
  });

  it("keeps only real origins from IMAGE_ORIGINS", () => {
    expect(
      parseOrigins(
        " https://cdn.toko.id/petshop  http://localhost:8011/media 'unsafe-inline' javascript:alert(1) * https://cdn.toko.id ",
      ),
    ).toEqual(["https://cdn.toko.id", "http://localhost:8011"]);
    expect(parseOrigins(undefined)).toEqual([]);
  });

  it("makes a new 128-bit nonce each time", () => {
    const a = newNonce();
    expect(Buffer.from(a, "base64")).toHaveLength(16);
    expect(newNonce()).not.toBe(a);
  });
});

describe("security headers", () => {
  it("sets HSTS only over https", () => {
    expect(securityHeaders({ https: false })).not.toHaveProperty("Strict-Transport-Security");
    expect(securityHeaders({ https: true })["Strict-Transport-Security"]).toBe(
      "max-age=31536000; includeSubDomains",
    );
    expect(securityHeaders({ https: true })).toMatchObject({
      "X-Content-Type-Options": "nosniff",
      "Referrer-Policy": "strict-origin-when-cross-origin",
      "X-Frame-Options": "DENY",
      "Cross-Origin-Opener-Policy": "same-origin-allow-popups",
    });
  });
});

describe("client IP", () => {
  it("reads the edge header when configured, else Express's req.ip", () => {
    const req = { headers: { "true-client-ip": "203.0.113.7" }, ip: "::ffff:10.0.0.1" };
    expect(clientIp(req, "True-Client-IP")).toBe("203.0.113.7");
    expect(clientIp(req, undefined)).toBe("10.0.0.1");
    expect(clientIp({ headers: { "true-client-ip": "evil" } }, "true-client-ip")).toBeUndefined();
  });
});

describe("JSON-LD", () => {
  it("can't close its script tag", () => {
    const text = jsonLdText({ name: "</script><script>alert(1)</script> & co" });
    expect(text).not.toMatch(/[<>&]/);
    expect(JSON.parse(text)).toEqual({ name: "</script><script>alert(1)</script> & co" });
  });
});
