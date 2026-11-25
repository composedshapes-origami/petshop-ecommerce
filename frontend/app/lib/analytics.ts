/**
 * GA4 for the storefront (M2, R26, D42). Components call `track()` and friends,
 * never `gtag` directly (coding_style.md).
 *
 * - Nothing loads without a measurement ID (`GA_MEASUREMENT_ID`, read by the root
 *   loader) **and** the visitor's "Terima" in the cookie banner (UU PDP). Until
 *   then there is no gtag.js, no request to Google and no `_ga` cookie.
 * - Google Consent Mode v2: the defaults are pushed as *denied* before gtag.js
 *   loads, then updated to granted for analytics and ad measurement. Ad
 *   personalisation (remarketing) stays denied: the shop doesn't do it.
 * - No inline snippet: gtag.js is added from this bundle, so the CSP needs only
 *   googletagmanager.com in script-src, not a nonce (D42).
 * - Page views come from GA's own enhanced measurement (on load and on every
 *   history change), not from this file: sending our own as well counted every
 *   page twice. Enhanced measurement's page views, including "page changes based
 *   on browser history events", must stay on in the GA4 stream (D42).
 * - Events carry catalog data only: never names, emails, phones or addresses.
 */
import { sessionTouch, type Tags } from "./attribution";

export const GA_ID_PATTERN = /^G-[A-Z0-9]{4,20}$/;
export const CONSENT_KEY = "petshop.consent.v1";
export const PURCHASES_KEY = "petshop.ga.purchases.v1";
export const GTAG_ORIGIN = "https://www.googletagmanager.com";
/** A paid order older than this doesn't send `purchase` (another device, an old link). */
export const PURCHASE_MAX_AGE_MS = 24 * 60 * 60 * 1000;
const PURCHASES_KEPT = 50;
const PAID = new Set(["paid", "processing", "shipped", "delivered", "completed"]);

export type Consent = "granted" | "denied";

export type GaItem = {
  item_id: string;
  item_name: string;
  item_variant?: string;
  item_brand?: string;
  item_category?: string;
  price: number;
  quantity: number;
};

type Money = { currency: "IDR"; value: number; items: GaItem[] };
export type GaEvents = {
  view_item: Money;
  add_to_cart: Money;
  begin_checkout: Money & { coupon?: string };
  purchase: Money & { transaction_id: string; shipping: number; coupon?: string };
  search: { search_term: string };
};

type Gtag = (...args: unknown[]) => void;
declare global {
  interface Window {
    dataLayer?: unknown[];
    gtag?: Gtag;
  }
}

let measurementId: string | null = null;
let loaded = false;

/** The env value as the storefront may use it: a valid `G-…` ID, else null (nothing loads). */
export function gaIdFrom(raw: string | undefined | null): string | null {
  const id = (raw ?? "").trim().toUpperCase();
  return GA_ID_PATTERN.test(id) ? id : null;
}

function local(): Storage | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}

const CONSENT_EVENT = "petshop:consent";

/** For useSyncExternalStore: the banner re-renders when the choice changes or is reset. */
export function subscribeConsent(onChange: () => void): () => void {
  window.addEventListener(CONSENT_EVENT, onChange);
  window.addEventListener("storage", onChange);
  return () => {
    window.removeEventListener(CONSENT_EVENT, onChange);
    window.removeEventListener("storage", onChange);
  };
}

function consentChanged(): void {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(CONSENT_EVENT));
}

export function readConsent(): Consent | null {
  try {
    const v = local()?.getItem(CONSENT_KEY);
    return v === "granted" || v === "denied" ? v : null;
  } catch {
    return null;
  }
}

/** Whether gtag.js has been added to the page (consent given and an ID set). */
export function isLoaded(): boolean {
  return loaded;
}

function gtag(...args: unknown[]): void {
  window.gtag?.(...args);
}

function loadGtag(id: string): void {
  if (loaded || typeof document === "undefined") return;
  loaded = true;
  const dataLayer = window.dataLayer ?? [];
  window.dataLayer = dataLayer;
  window.gtag = function gtagShim() {
    // gtag.js reads the `arguments` object itself, not an array.
    // eslint-disable-next-line prefer-rest-params
    dataLayer.push(arguments);
  };
  gtag("consent", "default", {
    ad_storage: "denied",
    ad_user_data: "denied",
    ad_personalization: "denied",
    analytics_storage: "denied",
  });
  gtag("consent", "update", {
    ad_storage: "granted",
    ad_user_data: "granted",
    analytics_storage: "granted",
  });
  gtag("js", new Date());
  gtag("config", id, {
    send_page_view: false,
    cookie_domain: gaCookieDomain(window.location.hostname),
  });
  const s = document.createElement("script");
  s.async = true;
  s.src = `${GTAG_ORIGIN}/gtag/js?id=${encodeURIComponent(id)}`;
  document.head.appendChild(s);
}

/** From the storefront layout. Loads gtag.js only with an ID and a stored "Terima". */
export function configureAnalytics(id: string | null): void {
  measurementId = id;
  if (id && readConsent() === "granted") loadGtag(id);
}

/** The banner's buttons. "Tolak" after an earlier "Terima" also removes GA's cookies. */
export function setConsent(choice: Consent): void {
  try {
    local()?.setItem(CONSENT_KEY, choice);
  } catch {
    // the choice holds for this page view at least
  }
  if (choice === "granted") {
    if (measurementId && !loaded) {
      tagAddressBar();
      loadGtag(measurementId);
    }
    consentChanged();
    return;
  }
  if (loaded) {
    gtag("consent", "update", {
      ad_storage: "denied",
      ad_user_data: "denied",
      analytics_storage: "denied",
    });
  }
  deleteGaCookies();
  consentChanged();
}

/** "Pengaturan cookie" in the footer: forget the choice so the banner asks again. */
export function resetConsent(): void {
  try {
    local()?.removeItem(CONSENT_KEY);
  } catch {
    // ignore
  }
  consentChanged();
}

/**
 * GA's `cookie_domain`: the exact hostname (`none` for localhost and IPs, where a
 * domain attribute fails). Best effort: the shop's real Google tag still probes the
 * top domain first, which on *.onrender.com is a public suffix, so Firefox logs one
 * harmless "rejected for invalid domain" per cookie there. On the shop's own domain
 * the first try succeeds and nothing is logged.
 */
export function gaCookieDomain(hostname: string): string {
  return hostname === "localhost" || /^[\d.]+$/.test(hostname) || hostname.includes(":")
    ? "none"
    : hostname;
}

/** "Tolak" after "Terima": GA's cookies live on the exact hostname (or host-only), nowhere else. */
function deleteGaCookies(): void {
  if (typeof document === "undefined") return;
  const host = window.location.hostname;
  const domains = gaCookieDomain(host) === "none" ? [""] : ["", host];
  for (const c of document.cookie.split(";")) {
    const name = c.split("=")[0]?.trim() ?? "";
    if (name !== "_ga" && !name.startsWith("_ga_") && name !== "_gid") continue;
    for (const d of domains) {
      // A dated-in-the-past Expires is dropped at once everywhere; Max-Age=0 can linger for a tick.
      document.cookie = `${name}=; Expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/${d ? `; domain=${d}` : ""}`;
    }
  }
}

/**
 * The current URL with the tags of the ad link that opened this tab, unless it
 * already has tags of its own (or there were none).
 */
export function pageLocation(href: string, touch: Tags | null): string {
  if (!touch) return href;
  const url = new URL(href);
  if ([...url.searchParams.keys()].some((k) => k.startsWith("utm_") || k.endsWith("clid"))) {
    return href;
  }
  for (const [k, v] of Object.entries(touch)) if (v) url.searchParams.set(k, v);
  return url.toString();
}

/**
 * Right before gtag.js loads on a fresh "Terima": put this tab's ad tags back in
 * the address bar, so GA's first (automatic) page view credits the campaign even
 * when the visitor accepted a few pages after landing. GA's automatic page view
 * reads only the real URL; `page_location` and `campaign_*` in the config are
 * ignored for it (checked against the live tag, 2026-11-25). It runs before GA's
 * history listener exists, so it adds no page view; the next navigation drops the
 * tags again. With consent already stored, GA saw the landing URL itself.
 */
export function tagAddressBar(): void {
  if (typeof window === "undefined") return;
  const href = window.location.href;
  const tagged = pageLocation(href, sessionTouch());
  if (tagged === href) return;
  try {
    window.history.replaceState(window.history.state, "", tagged);
  } catch {
    // best effort: GA then credits the page without the campaign
  }
}

export function track<E extends keyof GaEvents>(name: E, params: GaEvents[E]): void {
  if (!loaded) return;
  gtag("event", name, params);
}

const EMAIL = /\S+@\S+/;
const LONG_NUMBER = /\d[\d\s().+-]{6,}\d/;
// eslint-disable-next-line no-control-regex
const CONTROL = /[\u0000-\u001f\u007f]/g;

/**
 * A search term as it may leave the browser (GA4 and our own log): trimmed,
 * lowercased, single spaces, at most 100 chars. Null when it looks like personal
 * data (an email, a phone or any long number), so it's sent nowhere. Same rule
 * as the backend's `search_log.normalize()`.
 */
export function searchTermOf(raw: string): string | null {
  const term = raw
    .replace(CONTROL, " ")
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase()
    .slice(0, 100)
    .trim();
  if (term.length < 2 || EMAIL.test(term) || LONG_NUMBER.test(term)) return null;
  return term;
}

type PaidOrder = {
  number: string;
  status: string;
  paid_at?: string | null;
  total: number;
  shipping_cost: number;
  shipping_discount: number;
  voucher_code?: string | null;
  items: {
    sku: string;
    product_name: string;
    variant_name: string;
    unit_price: number;
    quantity: number;
  }[];
};

function sentPurchases(): string[] {
  try {
    const v: unknown = JSON.parse(local()?.getItem(PURCHASES_KEY) ?? "[]");
    return Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : [];
  } catch {
    return [];
  }
}

/**
 * `purchase` for the confirmation page: only for a paid order, only within a day
 * of payment, and once per order in this browser (a reload or a second visit
 * sends nothing). Returns whether it was sent.
 */
export function trackPurchaseOnce(order: PaidOrder, now = new Date()): boolean {
  if (!loaded || !PAID.has(order.status) || !order.paid_at) return false;
  const paid = Date.parse(order.paid_at);
  if (!Number.isFinite(paid) || now.getTime() - paid > PURCHASE_MAX_AGE_MS) return false;
  const sent = sentPurchases();
  if (sent.includes(order.number)) return false;
  try {
    local()?.setItem(PURCHASES_KEY, JSON.stringify([...sent, order.number].slice(-PURCHASES_KEPT)));
  } catch {
    return false; // can't remember it, so don't risk a duplicate on reload
  }
  track("purchase", {
    transaction_id: order.number,
    currency: "IDR",
    value: order.total,
    shipping: order.shipping_cost - order.shipping_discount,
    ...(order.voucher_code ? { coupon: order.voucher_code } : {}),
    items: order.items.map((i) => ({
      item_id: i.sku,
      item_name: i.product_name,
      item_variant: i.variant_name,
      price: i.unit_price,
      quantity: i.quantity,
    })),
  });
  return true;
}

/** For tests: forget that gtag.js was loaded. */
export function resetAnalyticsForTests(): void {
  measurementId = null;
  loaded = false;
}
