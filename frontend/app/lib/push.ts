/**
 * Web Push in the browser (R27, D46): support, permission, subscribe, unsubscribe.
 *
 * Rules:
 * - `Notification.requestPermission()` only runs inside `subscribe()`, and
 *   `subscribe()` is only called from a click on our own button. Nothing here
 *   runs on page load except reading state.
 * - iOS/iPadOS only has Web Push in a Home Screen app (16.4+). In Safari outside
 *   it, explain "Tambah ke Layar Utama" instead of asking.
 * - One service worker, `/sw.js`, scope `/`, for the shop and the admin.
 */

export const SERVICE_WORKER_URL = "/sw.js";

export type PushSupport = "ready" | "ios-home-screen" | "unsupported";
export type PushPermission = NotificationPermission | "unsupported";

export interface BrowserEnv {
  userAgent: string;
  platform: string;
  maxTouchPoints: number;
  standalone: boolean;
  hasServiceWorker: boolean;
  hasPushManager: boolean;
  hasNotification: boolean;
}

export function browserEnv(): BrowserEnv | null {
  if (typeof window === "undefined" || typeof navigator === "undefined") return null;
  const nav = navigator as Navigator & { standalone?: boolean };
  return {
    userAgent: nav.userAgent,
    platform: nav.platform ?? "",
    maxTouchPoints: nav.maxTouchPoints ?? 0,
    standalone:
      nav.standalone === true ||
      (typeof window.matchMedia === "function" &&
        window.matchMedia("(display-mode: standalone)").matches),
    hasServiceWorker: "serviceWorker" in nav,
    hasPushManager: "PushManager" in window,
    hasNotification: "Notification" in window,
  };
}

/** iPhone, iPod, iPad, and iPadOS 13+ which reports itself as a Mac with touch. */
export function isIos(env: Pick<BrowserEnv, "userAgent" | "platform" | "maxTouchPoints">): boolean {
  if (/iPhone|iPad|iPod/i.test(env.userAgent)) return true;
  return env.platform === "MacIntel" && env.maxTouchPoints > 1;
}

export function pushSupport(env: BrowserEnv | null = browserEnv()): PushSupport {
  if (!env) return "unsupported";
  if (isIos(env) && !env.standalone) return "ios-home-screen";
  if (!env.hasServiceWorker || !env.hasPushManager || !env.hasNotification) return "unsupported";
  return "ready";
}

export function permissionState(): PushPermission {
  if (typeof window === "undefined" || !("Notification" in window)) return "unsupported";
  return Notification.permission;
}

/** VAPID public key (base64url) → the bytes `applicationServerKey` wants. */
export function urlBase64ToUint8Array(base64url: string): Uint8Array<ArrayBuffer> {
  const padding = "=".repeat((4 - (base64url.length % 4)) % 4);
  const base64 = (base64url + padding).replace(/-/g, "+").replace(/_/g, "/");
  const raw = atob(base64);
  const out = new Uint8Array(new ArrayBuffer(raw.length));
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out;
}

function sameKey(a: ArrayBuffer | null | undefined, b: Uint8Array): boolean {
  if (!a) return false;
  const x = new Uint8Array(a);
  return x.length === b.length && x.every((v, i) => v === b[i]);
}

/** The registration if the worker was ever registered here. Never registers, never prompts. */
async function existingRegistration(): Promise<ServiceWorkerRegistration | undefined> {
  if (typeof navigator === "undefined" || !("serviceWorker" in navigator)) return undefined;
  return navigator.serviceWorker.getRegistration("/");
}

export async function currentSubscription(): Promise<PushSubscription | null> {
  const reg = await existingRegistration();
  return reg ? reg.pushManager.getSubscription() : null;
}

export class PushBlockedError extends Error {
  constructor() {
    super("denied");
  }
}

/**
 * Ask for permission (click only!), register `/sw.js` and subscribe. Returns what
 * `POST /api/v1/push/subscriptions` needs. Throws PushBlockedError on "Block".
 */
export async function subscribe(publicKey: string): Promise<{
  endpoint: string;
  keys: { p256dh: string; auth: string };
}> {
  // First thing in the click handler, so browsers see the user gesture.
  const permission = await Notification.requestPermission();
  if (permission !== "granted") throw new PushBlockedError();
  await navigator.serviceWorker.register(SERVICE_WORKER_URL, { scope: "/" });
  const reg = await navigator.serviceWorker.ready;
  const key = urlBase64ToUint8Array(publicKey);
  let sub = await reg.pushManager.getSubscription();
  if (sub && !sameKey(sub.options.applicationServerKey, key)) {
    await sub.unsubscribe(); // the shop's VAPID keys changed
    sub = null;
  }
  sub ??= await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: key });
  const json = sub.toJSON();
  const p256dh = json.keys?.p256dh;
  const auth = json.keys?.auth;
  if (!json.endpoint || !p256dh || !auth) throw new Error("subscription without keys");
  return { endpoint: json.endpoint, keys: { p256dh, auth } };
}

/** Stop push in this browser. Returns the endpoint so the server row can go too. */
export async function unsubscribe(): Promise<string | null> {
  const sub = await currentSubscription();
  if (!sub) return null;
  const endpoint = sub.endpoint;
  await sub.unsubscribe();
  return endpoint;
}

/** Same as the backend's `device_key`: sha256(endpoint), first 24 hex chars. */
export async function deviceKey(endpoint: string): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(endpoint));
  return [...new Uint8Array(digest)]
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("")
    .slice(0, 24);
}

/** "Chrome di Android", "Safari di iPhone": shown in the device list, no fingerprinting. */
export function deviceLabel(userAgent: string): string {
  const browser = /Edg\//.test(userAgent)
    ? "Edge"
    : /OPR\/|Opera/.test(userAgent)
      ? "Opera"
      : /SamsungBrowser/.test(userAgent)
        ? "Samsung Internet"
        : /Firefox\//.test(userAgent)
          ? "Firefox"
          : /Chrome\//.test(userAgent)
            ? "Chrome"
            : /Safari\//.test(userAgent)
              ? "Safari"
              : "Browser";
  const os = /iPhone/.test(userAgent)
    ? "iPhone"
    : /iPad/.test(userAgent)
      ? "iPad"
      : /Android/.test(userAgent)
        ? "Android"
        : /Windows/.test(userAgent)
          ? "Windows"
          : /Mac OS X|Macintosh/.test(userAgent)
            ? "Mac"
            : /Linux/.test(userAgent)
              ? "Linux"
              : "perangkat";
  return `${browser} di ${os}`;
}
