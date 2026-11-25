import { afterEach, beforeEach, describe, expect, it } from "vitest";

import {
  CONSENT_KEY,
  configureAnalytics,
  gaCookieDomain,
  gaIdFrom,
  isLoaded,
  pageLocation,
  readConsent,
  resetAnalyticsForTests,
  resetConsent,
  setConsent,
  track,
  trackPurchaseOnce,
} from "~/lib/analytics";
import {
  ATTRIBUTION_KEY,
  WINDOW_MS,
  captureAttribution,
  clearAttribution,
  currentAttribution,
  sessionTouch,
  tagsOf,
} from "~/lib/attribution";

const ID = "G-TEST1234";

function gtagScripts(): HTMLScriptElement[] {
  return [...document.querySelectorAll<HTMLScriptElement>("script[src*='googletagmanager']")];
}

/** gtag pushes `arguments` objects; turn them into arrays to inspect. */
function calls(): unknown[][] {
  return (window.dataLayer ?? []).map((a) => Array.from(a as ArrayLike<unknown>));
}

function events(name: string): Record<string, unknown>[] {
  return calls()
    .filter((c) => c[0] === "event" && c[1] === name)
    .map((c) => c[2] as Record<string, unknown>);
}

beforeEach(() => {
  resetAnalyticsForTests();
  localStorage.clear();
  sessionStorage.clear();
  delete window.dataLayer;
  delete window.gtag;
  for (const s of gtagScripts()) s.remove();
});

afterEach(() => {
  resetAnalyticsForTests();
});

describe("GA4 loading (R26, D42)", () => {
  it("accepts only a G- measurement ID from the env", () => {
    expect(gaIdFrom(" g-test1234 ")).toBe(ID);
    expect(gaIdFrom("")).toBeNull();
    expect(gaIdFrom(undefined)).toBeNull();
    expect(gaIdFrom("UA-123-1")).toBeNull();
    expect(gaIdFrom('G-1"><script>')).toBeNull();
  });

  it("loads nothing without an ID, even after Terima", () => {
    configureAnalytics(null);
    setConsent("granted");
    expect(isLoaded()).toBe(false);
    expect(gtagScripts()).toHaveLength(0);
    expect(window.dataLayer).toBeUndefined();
  });

  it("loads nothing without consent, and nothing after Tolak", () => {
    configureAnalytics(ID);
    expect(isLoaded()).toBe(false);
    expect(gtagScripts()).toHaveLength(0);
    track("view_item", { currency: "IDR", value: 1, items: [] });
    expect(window.dataLayer).toBeUndefined();

    setConsent("denied");
    expect(readConsent()).toBe("denied");
    expect(isLoaded()).toBe(false);
    expect(gtagScripts()).toHaveLength(0);
  });

  it("loads gtag.js after Terima with Consent Mode v2 defaults denied first", () => {
    configureAnalytics(ID);
    setConsent("granted");
    expect(isLoaded()).toBe(true);
    const [script] = gtagScripts();
    expect(script?.src).toBe(`https://www.googletagmanager.com/gtag/js?id=${ID}`);
    const c = calls();
    expect(c[0]).toEqual([
      "consent",
      "default",
      {
        ad_storage: "denied",
        ad_user_data: "denied",
        ad_personalization: "denied",
        analytics_storage: "denied",
      },
    ]);
    expect(c[1]?.[0]).toBe("consent");
    expect(c[1]?.[1]).toBe("update");
    expect(c[1]?.[2]).toMatchObject({ analytics_storage: "granted" });
    expect(c[1]?.[2]).not.toHaveProperty("ad_personalization");
    expect(c.find((x) => x[0] === "config")).toEqual([
      "config",
      ID,
      { send_page_view: false, cookie_domain: gaCookieDomain(window.location.hostname) },
    ]);
  });

  it("remembers Terima on the next page load, and Pengaturan cookie asks again", () => {
    localStorage.setItem(CONSENT_KEY, "granted");
    configureAnalytics(ID);
    expect(isLoaded()).toBe(true);
    resetConsent();
    expect(readConsent()).toBeNull();
  });

  it("sets GA cookies on the exact hostname, never on a public suffix like onrender.com", () => {
    expect(gaCookieDomain("petshop-frontend-ei1r.onrender.com")).toBe(
      "petshop-frontend-ei1r.onrender.com",
    );
    expect(gaCookieDomain("tokoanda.co.id")).toBe("tokoanda.co.id");
    expect(gaCookieDomain("localhost")).toBe("none");
    expect(gaCookieDomain("127.0.0.1")).toBe("none");
    expect(gaCookieDomain("::1")).toBe("none");
  });

  it("Tolak after Terima updates consent to denied and clears GA cookies", () => {
    configureAnalytics(ID);
    setConsent("granted");
    document.cookie = "_ga=GA1.1.1; path=/";
    document.cookie = "_ga_TEST1234=GS1; path=/";
    setConsent("denied");
    const last = calls()
      .filter((c) => c[0] === "consent")
      .at(-1);
    expect(last?.[2]).toMatchObject({ analytics_storage: "denied", ad_storage: "denied" });
    expect(document.cookie).not.toMatch(/_ga/);
  });

  it("never sends its own page_view: GA's enhanced measurement does, once per page", () => {
    localStorage.setItem(CONSENT_KEY, "granted");
    configureAnalytics(ID);
    track("view_item", { currency: "IDR", value: 1, items: [] });
    expect(events("page_view")).toHaveLength(0);
    expect(calls().find((x) => x[0] === "config")?.[2]).toMatchObject({ send_page_view: false });
  });

  it("a fresh Terima puts this tab's ad tags in the address bar before gtag.js loads", () => {
    captureAttribution("https://toko.test/?utm_source=TikTok&utm_campaign=promo&ttclid=E.C.P");
    window.history.replaceState(null, "", "/produk/biskuit");
    configureAnalytics(ID);
    let urlWhenScriptAdded = "";
    const append = document.head.appendChild.bind(document.head);
    document.head.appendChild = <T extends Node>(node: T): T => {
      urlWhenScriptAdded = window.location.href;
      return append(node);
    };
    try {
      setConsent("granted");
    } finally {
      document.head.appendChild = append;
    }
    const url = new URL(urlWhenScriptAdded);
    expect(url.pathname).toBe("/produk/biskuit");
    expect(url.searchParams.get("utm_source")).toBe("tiktok");
    expect(url.searchParams.get("utm_campaign")).toBe("promo");
    expect(url.searchParams.get("ttclid")).toBe("E.C.P");
    expect(events("page_view")).toHaveLength(0);
  });

  it("leaves the address bar alone with consent already stored, or without ad tags", () => {
    captureAttribution("https://toko.test/?utm_source=tiktok");
    window.history.replaceState(null, "", "/masuk");
    localStorage.setItem(CONSENT_KEY, "granted");
    configureAnalytics(ID);
    expect(window.location.search).toBe("");

    resetAnalyticsForTests();
    sessionStorage.clear();
    localStorage.clear();
    window.history.replaceState(null, "", "/keranjang");
    configureAnalytics(ID);
    setConsent("granted");
    expect(window.location.pathname + window.location.search).toBe("/keranjang");
  });

  it("doesn't add tags to a URL that already has its own", () => {
    const href = "https://toko.test/?utm_source=google";
    expect(pageLocation(href, { utm_source: "tiktok" })).toBe(href);
    expect(pageLocation("https://toko.test/", null)).toBe("https://toko.test/");
  });
});

describe("purchase (R26)", () => {
  const paidAt = "2026-11-24T03:00:00Z";
  const now = new Date("2026-11-24T04:00:00Z");
  const order = {
    number: "PSH-261124-AB12",
    status: "paid",
    paid_at: paidAt,
    total: 106_000,
    shipping_cost: 11_000,
    shipping_discount: 0,
    voucher_code: "HEMAT10",
    items: [
      {
        sku: "CO-A",
        product_name: "Biskuit Ayam",
        variant_name: "500 g",
        unit_price: 40_000,
        quantity: 2,
      },
    ],
  };

  beforeEach(() => {
    configureAnalytics(ID);
    setConsent("granted");
  });

  it("fires once per order, not again on reload", () => {
    expect(trackPurchaseOnce(order, now)).toBe(true);
    expect(trackPurchaseOnce(order, now)).toBe(false);
    // a reload: module state is fresh, localStorage remembers
    resetAnalyticsForTests();
    configureAnalytics(ID);
    expect(trackPurchaseOnce(order, now)).toBe(false);
    const sent = events("purchase");
    expect(sent).toHaveLength(1);
    expect(sent[0]).toEqual({
      transaction_id: "PSH-261124-AB12",
      currency: "IDR",
      value: 106_000,
      shipping: 11_000,
      coupon: "HEMAT10",
      items: [
        {
          item_id: "CO-A",
          item_name: "Biskuit Ayam",
          item_variant: "500 g",
          price: 40_000,
          quantity: 2,
        },
      ],
    });
  });

  it("sends no personal data", () => {
    trackPurchaseOnce({ ...order, number: "PSH-261124-PII1" }, now);
    const keys = new Set<string>();
    const walk = (v: unknown): void => {
      if (Array.isArray(v)) v.forEach(walk);
      else if (v && typeof v === "object") {
        for (const [k, x] of Object.entries(v)) {
          keys.add(k);
          walk(x);
        }
      }
    };
    walk(events("purchase"));
    for (const pii of ["name", "recipient", "phone", "email", "street", "address", "user_id"]) {
      expect(keys.has(pii)).toBe(false);
    }
  });

  it("only for paid orders, within a day of payment, and only with consent", () => {
    expect(trackPurchaseOnce({ ...order, status: "pending_payment" }, now)).toBe(false);
    expect(trackPurchaseOnce({ ...order, status: "expired" }, now)).toBe(false);
    expect(trackPurchaseOnce({ ...order, paid_at: null }, now)).toBe(false);
    const later = new Date(Date.parse(paidAt) + 25 * 3600_000);
    expect(trackPurchaseOnce(order, later)).toBe(false);
    resetAnalyticsForTests();
    localStorage.removeItem(CONSENT_KEY);
    configureAnalytics(ID);
    expect(trackPurchaseOnce({ ...order, number: "PSH-261124-NOCO" }, now)).toBe(false);
    expect(events("purchase")).toHaveLength(0);
  });
});

describe("first-touch ad attribution (R26)", () => {
  const t0 = new Date("2026-11-01T00:00:00Z");

  it("reads UTM tags and click IDs, cleaned", () => {
    expect(
      tagsOf("/x?utm_source=%20Facebook%20&utm_medium=CPC&gclid=bad%3Cid&fbclid=IwAR_1&q=kucing"),
    ).toEqual({ utm_source: "facebook", utm_medium: "cpc", fbclid: "IwAR_1" });
    expect(tagsOf("/x?q=kucing")).toEqual({});
  });

  it("keeps the first touch and ignores later links inside 30 days", () => {
    captureAttribution("https://toko.test/produk/a?utm_source=instagram&utm_campaign=1212", t0);
    const later = new Date(t0.getTime() + 5 * 86_400_000);
    captureAttribution("https://toko.test/?utm_source=google&gclid=Cj0K", later);
    const a = currentAttribution(later);
    expect(a).toMatchObject({
      utm_source: "instagram",
      utm_campaign: "1212",
      landing_path: "/produk/a",
      first_seen_at: t0.toISOString(),
    });
    expect(a).not.toHaveProperty("gclid");
    // GA still sees the link that opened this tab
    expect(sessionTouch()).toEqual({ utm_source: "google", gclid: "Cj0K" });
  });

  it("a link without tags never replaces or clears the touch", () => {
    captureAttribution("https://toko.test/?utm_source=tiktok", t0);
    captureAttribution("https://toko.test/keranjang", new Date(t0.getTime() + 1000));
    expect(currentAttribution(new Date(t0.getTime() + 1000))?.utm_source).toBe("tiktok");
  });

  it("expires after 30 days, then a new link becomes the first touch", () => {
    captureAttribution("https://toko.test/?utm_source=tiktok", t0);
    const after = new Date(t0.getTime() + WINDOW_MS + 1);
    expect(currentAttribution(after)).toBeNull();
    expect(localStorage.getItem(ATTRIBUTION_KEY)).toBeNull();
    captureAttribution("https://toko.test/?utm_source=google&utm_medium=cpc", after);
    expect(currentAttribution(after)?.utm_source).toBe("google");
  });

  it("keeps no query string in the landing path, and clears after an order", () => {
    captureAttribution("https://toko.test/produk/a?utm_source=x&email=a@b.c", t0);
    const a = currentAttribution(t0);
    expect(a?.landing_path).toBe("/produk/a");
    expect(JSON.stringify(a)).not.toContain("a@b.c");
    clearAttribution();
    expect(currentAttribution(t0)).toBeNull();
  });

  it("survives broken storage", () => {
    localStorage.setItem(ATTRIBUTION_KEY, "{not json");
    expect(currentAttribution(t0)).toBeNull();
  });
});

describe("search terms (R26, A22)", () => {
  it("normalises and refuses personal-looking terms", async () => {
    const { searchTermOf } = await import("~/lib/analytics");
    expect(searchTermOf("  Snack   KUCING ")).toBe("snack kucing");
    expect(searchTermOf("x")).toBeNull();
    expect(searchTermOf("budi@example.com")).toBeNull();
    expect(searchTermOf("0812 3456 7890")).toBeNull();
    expect(searchTermOf("royal canin 2 kg")).toBe("royal canin 2 kg");
  });

  it("sends search to GA only with consent", () => {
    configureAnalytics(ID);
    track("search", { search_term: "snack kucing" });
    expect(window.dataLayer).toBeUndefined();
    setConsent("granted");
    track("search", { search_term: "snack kucing" });
    expect(events("search")).toEqual([{ search_term: "snack kucing" }]);
  });
});
