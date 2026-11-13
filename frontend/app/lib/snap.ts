/**
 * Midtrans Snap in the browser (R15, D8).
 *
 * snap.js comes from Midtrans (sandbox or production, as the API says) with our
 * client key. It opens the payment popup for a Snap token. Its callbacks only tell
 * us the popup closed; the order status always comes from our API, which only the
 * Midtrans webhook changes. CSP: script-src and frame-src allow app(.sandbox).midtrans.com.
 */

interface SnapCallbacks {
  onSuccess?: () => void;
  onPending?: () => void;
  onError?: () => void;
  onClose?: () => void;
}

interface SnapGlobal {
  pay: (token: string, callbacks: SnapCallbacks) => void;
}

declare global {
  interface Window {
    snap?: SnapGlobal;
  }
}

const SNAP_HOSTS = new Set(["app.midtrans.com", "app.sandbox.midtrans.com"]);

let loading: Promise<SnapGlobal> | null = null;

/** Loads snap.js once. Refuses any URL that isn't Midtrans' own. */
export function loadSnap(url: string, clientKey: string): Promise<SnapGlobal> {
  if (window.snap) return Promise.resolve(window.snap);
  let parsed: URL;
  try {
    parsed = new URL(url);
  } catch {
    return Promise.reject(new Error("bad snap url"));
  }
  if (parsed.protocol !== "https:" || !SNAP_HOSTS.has(parsed.host)) {
    return Promise.reject(new Error("unexpected snap host"));
  }
  loading ??= new Promise<SnapGlobal>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = parsed.href;
    script.async = true;
    script.dataset.clientKey = clientKey;
    script.onload = () => (window.snap ? resolve(window.snap) : reject(new Error("no snap")));
    script.onerror = () => {
      loading = null;
      script.remove();
      reject(new Error("snap.js failed to load"));
    };
    document.head.appendChild(script);
  });
  return loading;
}

/** Opens the popup. Resolves when it closes, whatever happened inside. */
export async function openSnap(url: string, clientKey: string, token: string): Promise<void> {
  const snap = await loadSnap(url, clientKey);
  await new Promise<void>((resolve) => {
    const done = () => resolve();
    snap.pay(token, { onSuccess: done, onPending: done, onError: done, onClose: done });
  });
}
