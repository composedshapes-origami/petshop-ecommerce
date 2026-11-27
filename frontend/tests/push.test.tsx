import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { PushOptInCard } from "~/components/push/PushOptInCard";
import {
  deviceLabel,
  isIos,
  pushSupport,
  urlBase64ToUint8Array,
  type BrowserEnv,
} from "~/lib/push";
import { broadcastErrors, wibToIso, type BroadcastForm } from "~/routes/admin/content/push";
import { useSession } from "~/stores/session";

const CHROME =
  "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36";
const IPHONE =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1";

function env(over: Partial<BrowserEnv> = {}): BrowserEnv {
  return {
    userAgent: CHROME,
    platform: "Linux armv8l",
    maxTouchPoints: 5,
    standalone: false,
    hasServiceWorker: true,
    hasPushManager: true,
    hasNotification: true,
    ...over,
  };
}

describe("push support (R27, D46)", () => {
  it("is ready where the Push API exists", () => {
    expect(pushSupport(env())).toBe("ready");
    expect(pushSupport(env({ hasPushManager: false }))).toBe("unsupported");
    expect(pushSupport(null)).toBe("unsupported");
  });

  it("explains Add to Home Screen on iOS Safari instead of asking", () => {
    expect(pushSupport(env({ userAgent: IPHONE, platform: "iPhone" }))).toBe("ios-home-screen");
    // Even when the browser exposes PushManager, Safari only delivers to Home Screen apps.
    expect(pushSupport(env({ userAgent: IPHONE, platform: "iPhone", hasPushManager: true }))).toBe(
      "ios-home-screen",
    );
    expect(pushSupport(env({ userAgent: IPHONE, platform: "iPhone", standalone: true }))).toBe(
      "ready",
    );
  });

  it("spots iPadOS, which calls itself a Mac", () => {
    expect(isIos({ userAgent: "Macintosh", platform: "MacIntel", maxTouchPoints: 5 })).toBe(true);
    expect(isIos({ userAgent: "Macintosh", platform: "MacIntel", maxTouchPoints: 0 })).toBe(false);
  });

  it("decodes the VAPID public key", () => {
    expect([...urlBase64ToUint8Array("AQID-_8")]).toEqual([1, 2, 3, 251, 255]);
  });

  it("labels devices without fingerprinting", () => {
    expect(deviceLabel(CHROME)).toBe("Chrome di Android");
    expect(deviceLabel(IPHONE)).toBe("Safari di iPhone");
  });
});

// ---------------------------------------------------------------- P8 card

const fetchMock = vi.fn<typeof fetch>();

function wrap(children: ReactNode) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return (
    <QueryClientProvider client={qc}>
      <MemoryRouter>{children}</MemoryRouter>
    </QueryClientProvider>
  );
}

function json(body: unknown) {
  return new Response(JSON.stringify(body), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

describe("P8 opt-in card", () => {
  // Like a real browser: "Block" leaves Notification.permission at "denied".
  const NotificationStub = Object.assign(function Notification() {}, {
    permission: "default" as NotificationPermission,
    requestPermission: () => Promise.resolve<NotificationPermission>("default"),
  });
  const requestPermission = vi.fn(() => {
    NotificationStub.permission = "denied";
    return Promise.resolve<NotificationPermission>("denied");
  });

  beforeEach(() => {
    useSession.setState({ status: "authenticated", accessToken: "t" });
    fetchMock.mockImplementation((input) => {
      const url = String(input instanceof Request ? input.url : input);
      if (url.includes("/push/config"))
        return Promise.resolve(
          json({
            enabled: true,
            public_key: "BPub",
            broadcasts_enabled: true,
            customer_categories: [{ key: "orders", label: "Update pesanan", default: true }],
          }),
        );
      if (url.includes("/push/subscriptions")) return Promise.resolve(json([]));
      return Promise.resolve(json({}));
    });
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("PushManager", function PushManager() {});
    NotificationStub.permission = "default";
    NotificationStub.requestPermission = requestPermission;
    vi.stubGlobal("Notification", NotificationStub);
    Object.defineProperty(navigator, "serviceWorker", {
      configurable: true,
      value: { getRegistration: () => Promise.resolve(undefined) },
    });
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    requestPermission.mockClear();
  });

  it("never asks on load, only after the click, and shows Diblokir when blocked", async () => {
    render(wrap(<PushOptInCard />));
    const button = await screen.findByRole("button", { name: "Aktifkan notifikasi" });
    expect(requestPermission).not.toHaveBeenCalled();
    fireEvent.click(button);
    await waitFor(() => expect(requestPermission).toHaveBeenCalledTimes(1));
    expect(await screen.findByText("Diblokir di browser")).toBeTruthy();
  });

  it("shows nothing when push is off on the server", async () => {
    fetchMock.mockImplementation(() =>
      Promise.resolve(
        json({
          enabled: false,
          public_key: null,
          broadcasts_enabled: false,
          customer_categories: [],
        }),
      ),
    );
    const { container } = render(wrap(<PushOptInCard />));
    await waitFor(() => expect(fetchMock).toHaveBeenCalled());
    expect(container.textContent).toBe("");
  });
});

// ---------------------------------------------------------------- A24 form

describe("A24 broadcast form", () => {
  const base: BroadcastForm = {
    title: "Promo akhir tahun",
    body: "Diskon 20% semua makanan kucing.",
    url: "/shop",
    image_url: "",
    when: "now",
    at: "",
  };

  it("reads the schedule as WIB", () => {
    expect(wibToIso("2026-12-01T09:30")).toBe("2026-12-01T02:30:00.000Z");
    expect(wibToIso("besok")).toBeNull();
  });

  it("accepts a good broadcast and refuses outside links and past times", () => {
    const now = new Date("2026-11-25T00:00:00Z");
    expect(Object.values(broadcastErrors(base, now)).filter(Boolean)).toEqual([]);
    expect(broadcastErrors({ ...base, url: "https://evil.example" }, now).url).toBeTruthy();
    expect(broadcastErrors({ ...base, url: "//evil.example" }, now).url).toBeTruthy();
    expect(broadcastErrors({ ...base, image_url: "http://x/y.png" }, now).image_url).toBeTruthy();
    expect(
      broadcastErrors({ ...base, when: "later", at: "2026-11-24T10:00" }, now).send_at,
    ).toBeTruthy();
    expect(
      broadcastErrors({ ...base, when: "later", at: "2026-11-26T10:00" }, now).send_at,
    ).toBeUndefined();
  });
});
