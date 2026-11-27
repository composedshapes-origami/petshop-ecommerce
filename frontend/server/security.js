// @ts-check
/**
 * Security headers, CSP and client IP for the SSR server (N2, D30, D39).
 *
 * Plain JS so `node server.js` runs it without a build step. Unit-tested in
 * tests/serverSecurity.test.ts. Only the production server uses it: Vite's dev
 * server injects inline scripts a strict CSP would block.
 */
import { randomBytes } from "node:crypto";
import { isIP } from "node:net";

/** The contact page's map (P12): only Google Maps embeds, not the rest of google.com. */
export const MAPS_EMBED_ORIGIN = "https://www.google.com/maps/";

/** Snap.js comes from here and opens its popup in an iframe from here (lib/snap.ts). */
export const MIDTRANS_ORIGINS = ["https://app.midtrans.com", "https://app.sandbox.midtrans.com"];

/**
 * GA4 (R26, D42), only when GA_MEASUREMENT_ID is set. gtag.js is added by our
 * own bundle after consent, never as an inline snippet, so it needs these
 * hosts but no nonce. `*.google-analytics.com` covers region1.google-analytics.com.
 */
export const GA_SCRIPT_ORIGINS = ["https://www.googletagmanager.com"];
export const GA_CONNECT_ORIGINS = [
  "https://*.google-analytics.com",
  "https://*.analytics.google.com",
  "https://www.googletagmanager.com",
];
export const GA_IMAGE_ORIGINS = [
  "https://*.google-analytics.com",
  "https://www.googletagmanager.com",
];

/** Whether the env holds a usable GA4 ID (same rule as the storefront's gaIdFrom()). */
export function analyticsEnabled(/** @type {string | undefined} */ raw) {
  return /^G-[A-Z0-9]{4,20}$/.test((raw ?? "").trim().toUpperCase());
}

/** 128 bits, base64: a fresh one for every document. */
export function newNonce() {
  return randomBytes(16).toString("base64");
}

/**
 * Space-separated origins for img-src (the S3 or CDN host, D18). Anything that
 * isn't a plain http(s) origin is dropped, so a typo can't widen the policy.
 * @param {string | undefined} raw
 * @returns {string[]}
 */
export function parseOrigins(raw) {
  /** @type {string[]} */
  const origins = [];
  for (const item of (raw ?? "").split(/\s+/)) {
    if (!item) continue;
    try {
      const url = new URL(item);
      if (url.protocol === "https:" || url.protocol === "http:") origins.push(url.origin);
    } catch {
      // ignored on purpose
    }
  }
  return [...new Set(origins)];
}

/**
 * The storefront and admin CSP (CLAUDE.md § XSS). GA4 joins script-src, img-src
 * and connect-src only with `analytics` (D42); Meta Pixel comes later (M4). Add
 * every third party deliberately.
 * @param {{ nonce: string, imageOrigins?: string[], https?: boolean, reportUri?: string, analytics?: boolean }} options
 */
export function contentSecurityPolicy({
  nonce,
  imageOrigins = [],
  https = false,
  reportUri,
  analytics = false,
}) {
  const ga = (/** @type {string[]} */ origins) => (analytics ? origins : []);
  const directives = [
    ["default-src", "'self'"],
    ["script-src", "'self'", `'nonce-${nonce}'`, ...MIDTRANS_ORIGINS, ...ga(GA_SCRIPT_ORIGINS)],
    // Brand colours and fonts are a validated inline <style> (D31); React sets style attributes.
    ["style-src", "'self'", "'unsafe-inline'"],
    ["img-src", "'self'", "data:", "blob:", ...imageOrigins, ...ga(GA_IMAGE_ORIGINS)],
    ["font-src", "'self'", "data:"],
    ["connect-src", "'self'", "https://*.midtrans.com", ...ga(GA_CONNECT_ORIGINS)],
    // The push service worker, /sw.js, and the web app manifest are ours only (D46).
    // Push services are called by the backend, so connect-src stays as it is.
    ["worker-src", "'self'"],
    ["manifest-src", "'self'"],
    ["frame-src", ...MIDTRANS_ORIGINS, MAPS_EMBED_ORIGIN],
    ["object-src", "'none'"],
    ["base-uri", "'self'"],
    ["form-action", "'self'"],
    ["frame-ancestors", "'none'"],
  ];
  if (https) directives.push(["upgrade-insecure-requests"]);
  if (reportUri) directives.push(["report-uri", reportUri]);
  return directives.map((d) => d.join(" ")).join("; ");
}

/** The push service worker (R27, D46): one file at the root, scope `/`. */
export const SERVICE_WORKER_FILE = "sw.js";

/**
 * Headers for files served from build/client. The service worker must never be
 * cached by the browser or a CDN, or an old one keeps running after a deploy (D46).
 * @param {string} filePath
 * @returns {Record<string, string>}
 */
export function staticFileHeaders(filePath) {
  const name = filePath.split(/[\\/]/).pop();
  if (name === SERVICE_WORKER_FILE) {
    return { "Cache-Control": "no-cache", "Service-Worker-Allowed": "/" };
  }
  return {};
}

/**
 * Every response's security headers. CSP is added separately (needs the nonce).
 * COOP is `same-origin-allow-popups`, not `same-origin`: some Snap payment
 * methods open a bank or e-wallet window that reports back to its opener (D39).
 * @param {{ https: boolean }} options
 * @returns {Record<string, string>}
 */
export function securityHeaders({ https }) {
  /** @type {Record<string, string>} */
  const headers = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin-allow-popups",
    "X-Frame-Options": "DENY",
  };
  if (https) headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains";
  return headers;
}

/**
 * The browser's IP, for the backend's per-IP limits (D39). `header` names a
 * header the edge overwrites on every request (Render: Cloudflare's
 * true-client-ip). Otherwise Express's `req.ip`, which honours X-Forwarded-For
 * only as far as `trust proxy` allows.
 * @param {{ headers: Record<string, string | string[] | undefined>, ip?: string }} req
 * @param {string | undefined} header
 * @returns {string | undefined}
 */
export function clientIp(req, header) {
  const raw = header ? req.headers[header.toLowerCase()] : req.ip;
  const value = (Array.isArray(raw) ? raw[0] : raw)?.trim().replace(/^::ffff:/, "");
  return value && isIP(value) ? value : undefined;
}
