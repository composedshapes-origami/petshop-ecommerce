/**
 * Search engine files (M1, M3): the sitemap, robots.txt and the Search Console
 * verification tag. Pure functions, so they're unit-tested without a server.
 */
import type { SitemapEntry } from "~/api/generated/api";

/** Google's HTML-tag token, as the backend accepts it (letters, digits, - and _). */
const VERIFICATION = /^[A-Za-z0-9_-]{1,100}$/;

/**
 * The value for `<meta name="google-site-verification">`, from the A11 setting.
 * Staff often paste the whole tag, so the `content="…"` value is taken from it.
 * Null when empty or not a plain token, so nothing odd ever reaches the HTML.
 */
export function siteVerificationFrom(raw: string | null | undefined): string | null {
  const text = (raw ?? "").trim();
  const value = /content=["']([^"']*)["']/.exec(text)?.[1]?.trim() ?? text;
  return VERIFICATION.test(value) ? value : null;
}

const XML_ESCAPES: Record<string, string> = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&apos;",
};

function xml(text: string): string {
  return text.replace(/[&<>"']/g, (c) => XML_ESCAPES[c] ?? c);
}

/** A sitemap.xml (sitemaps.org 0.9) for `origin`, e.g. https://tokoanda.id. */
export function sitemapXml(origin: string, entries: SitemapEntry[]): string {
  const base = origin.replace(/\/+$/, "");
  const urls = entries
    .filter((e) => e.path.startsWith("/") && !e.path.startsWith("//"))
    .map((e) => {
      const loc = `    <loc>${xml(base + encodeURI(e.path))}</loc>`;
      const date = e.lastmod ? new Date(e.lastmod) : null;
      const lastmod =
        date && !Number.isNaN(date.getTime())
          ? `\n    <lastmod>${date.toISOString().slice(0, 10)}</lastmod>`
          : "";
      return `  <url>\n${loc}${lastmod}\n  </url>`;
    });
  return [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ...urls,
    "</urlset>",
    "",
  ].join("\n");
}

/** Pages search engines shouldn't crawl: private, per-visitor or the API. */
export const ROBOTS_DISALLOW = ["/admin", "/akun", "/checkout", "/keranjang", "/masuk", "/api/"];

export function robotsTxt(origin: string): string {
  return [
    "User-agent: *",
    ...ROBOTS_DISALLOW.map((p) => `Disallow: ${p}`),
    "",
    `Sitemap: ${origin.replace(/\/+$/, "")}/sitemap.xml`,
    "",
  ].join("\n");
}
