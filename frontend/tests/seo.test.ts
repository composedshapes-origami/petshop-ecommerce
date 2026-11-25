import { describe, expect, it } from "vitest";

import { robotsTxt, siteVerificationFrom, sitemapXml } from "~/lib/seo";

describe("Search Console verification tag (M3)", () => {
  it("takes the token, or the content of a pasted tag", () => {
    expect(siteVerificationFrom(" abcDEF_123-x ")).toBe("abcDEF_123-x");
    expect(siteVerificationFrom('<meta name="google-site-verification" content="abc_123" />')).toBe(
      "abc_123",
    );
  });

  it("renders nothing for empty or odd values", () => {
    expect(siteVerificationFrom("")).toBeNull();
    expect(siteVerificationFrom(null)).toBeNull();
    expect(siteVerificationFrom('x"><script>')).toBeNull();
    expect(siteVerificationFrom("a b")).toBeNull();
  });
});

describe("sitemap.xml (M1)", () => {
  const xml = sitemapXml("https://toko.id/", [
    { path: "/", lastmod: null },
    { path: "/produk/biskuit-ayam", lastmod: "2026-11-20T10:00:00Z" },
    { path: "/blog/tips & trik", lastmod: "not a date" },
    { path: "//evil.example/x", lastmod: null },
    { path: "https://evil.example", lastmod: null },
  ]);

  it("lists absolute URLs on our origin with dates", () => {
    expect(xml.startsWith('<?xml version="1.0" encoding="UTF-8"?>')).toBe(true);
    expect(xml).toContain('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">');
    expect(xml).toContain("<loc>https://toko.id/</loc>");
    expect(xml).toContain(
      "<loc>https://toko.id/produk/biskuit-ayam</loc>\n    <lastmod>2026-11-20</lastmod>",
    );
  });

  it("escapes and encodes paths, drops bad dates and foreign URLs", () => {
    expect(xml).toContain("<loc>https://toko.id/blog/tips%20&amp;%20trik</loc>\n  </url>");
    expect(xml).not.toContain("evil.example");
    expect(xml.match(/<url>/g)).toHaveLength(3);
  });
});

describe("robots.txt (M1)", () => {
  it("keeps private pages out and points at the sitemap", () => {
    const txt = robotsTxt("https://toko.id");
    expect(txt).toContain("User-agent: *");
    for (const p of ["/admin", "/akun", "/checkout", "/keranjang", "/masuk", "/api/"]) {
      expect(txt).toContain(`Disallow: ${p}\n`);
    }
    expect(txt).toContain("Sitemap: https://toko.id/sitemap.xml");
    expect(txt).not.toMatch(/Disallow: \/\n/);
  });
});
