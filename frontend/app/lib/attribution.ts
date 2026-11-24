/**
 * First-party ad attribution (R26, D42). On landing we keep the UTM tags and ad
 * click IDs in this browser, **first touch wins for 30 days**, and send them with
 * checkout so the order remembers which ad brought the customer. Ad blockers
 * can't hide this from the owner's report, unlike GA4.
 *
 * It needs no cookie consent: it stays in this browser until checkout, is stored
 * on the order only, and is never used to profile anyone (D42). No personal data:
 * only the link's tags and the landing path (no query string).
 */

export const ATTRIBUTION_KEY = "petshop.attribution.v1";
/** The tags of the link that opened this tab, for GA4's first page view after consent. */
export const SESSION_TOUCH_KEY = "petshop.touch.v1";
export const WINDOW_MS = 30 * 24 * 60 * 60 * 1000;

export const UTM_PARAMS = [
  "utm_source",
  "utm_medium",
  "utm_campaign",
  "utm_term",
  "utm_content",
] as const;
export const CLICK_ID_PARAMS = ["gclid", "fbclid", "ttclid"] as const;
export const ATTRIBUTION_PARAMS = [...UTM_PARAMS, ...CLICK_ID_PARAMS] as const;
export type AttributionParam = (typeof ATTRIBUTION_PARAMS)[number];

export type Tags = Partial<Record<AttributionParam, string>>;
export type Attribution = Tags & { landing_path: string; first_seen_at: string };

const MAX_UTM = 100;
const MAX_CLICK_ID = 255;
const CLICK_ID = /^[A-Za-z0-9_.-]+$/;
// eslint-disable-next-line no-control-regex
const CONTROL = /[\u0000-\u001f\u007f]/g;

/** localStorage / sessionStorage that never throws (private mode, blocked storage, SSR). */
function store(kind: "local" | "session"): Storage | null {
  try {
    if (typeof window === "undefined") return null;
    return kind === "local" ? window.localStorage : window.sessionStorage;
  } catch {
    return null;
  }
}

function readJson<T>(s: Storage | null, key: string): T | null {
  try {
    const raw = s?.getItem(key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}

function writeJson(s: Storage | null, key: string, value: unknown): void {
  try {
    s?.setItem(key, JSON.stringify(value));
  } catch {
    // full or blocked: attribution is best effort
  }
}

/** The tags in a URL, cleaned like the backend does. Empty when the link had none. */
export function tagsOf(href: string): Tags {
  let params: URLSearchParams;
  try {
    params = new URL(href, "https://x.invalid").searchParams;
  } catch {
    return {};
  }
  const out: Tags = {};
  for (const key of UTM_PARAMS) {
    let v = (params.get(key) ?? "").replace(CONTROL, "").trim().slice(0, MAX_UTM).trim();
    if (key === "utm_source" || key === "utm_medium") v = v.toLowerCase();
    if (v) out[key] = v;
  }
  for (const key of CLICK_ID_PARAMS) {
    const v = (params.get(key) ?? "").trim();
    if (v && v.length <= MAX_CLICK_ID && CLICK_ID.test(v)) out[key] = v;
  }
  return out;
}

function hasTags(t: Tags): boolean {
  return ATTRIBUTION_PARAMS.some((k) => !!t[k]);
}

function fresh(a: Attribution | null, now: Date): a is Attribution {
  if (!a || typeof a.first_seen_at !== "string") return false;
  const seen = Date.parse(a.first_seen_at);
  return (
    Number.isFinite(seen) && now.getTime() - seen < WINDOW_MS && seen <= now.getTime() + 600_000
  );
}

/** The stored first touch, if it is still inside the 30-day window (else it's removed). */
export function currentAttribution(now = new Date()): Attribution | null {
  const s = store("local");
  const a = readJson<Attribution>(s, ATTRIBUTION_KEY);
  if (fresh(a, now)) return a;
  if (a) clearAttribution();
  return null;
}

/**
 * Call on every storefront navigation. A link with tags is kept only when no
 * first touch is stored yet (or the old one is past 30 days): first touch wins.
 * Returns what is stored after the call.
 */
export function captureAttribution(href: string, now = new Date()): Attribution | null {
  const tags = tagsOf(href);
  const existing = currentAttribution(now);
  if (!hasTags(tags)) return existing;
  writeJson(store("session"), SESSION_TOUCH_KEY, tags);
  if (existing) return existing;
  let path = "/";
  try {
    path = new URL(href, "https://x.invalid").pathname.slice(0, 200);
  } catch {
    // keep "/"
  }
  const a: Attribution = { ...tags, landing_path: path, first_seen_at: now.toISOString() };
  writeJson(store("local"), ATTRIBUTION_KEY, a);
  return a;
}

/** After an order is placed: the touch has done its job, the next order starts fresh. */
export function clearAttribution(): void {
  try {
    store("local")?.removeItem(ATTRIBUTION_KEY);
  } catch {
    // ignore
  }
}

/** The tags the link that opened this tab carried, if any (for GA4, not stored on orders). */
export function sessionTouch(): Tags | null {
  const t = readJson<Tags>(store("session"), SESSION_TOUCH_KEY);
  return t && hasTags(t) ? t : null;
}
