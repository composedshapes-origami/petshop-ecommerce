/* Petshop push service worker (R27, D46).
 *
 * Handles `push` and `notificationclick` only. No `fetch` handler and no caching:
 * pages stay server-rendered and fresh (D2). Served at /sw.js with
 * Cache-Control: no-cache, scope `/`, for both the shop and the admin.
 *
 * Payload from the backend: { title, body, url, tag, icon, image? }. It never
 * carries a name, email, phone or address.
 */

self.addEventListener("install", () => {
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});

/** Only same-origin paths are opened, whatever the payload says. */
function safeUrl(raw) {
  try {
    const url = new URL(typeof raw === "string" ? raw : "/", self.location.origin);
    return url.origin === self.location.origin ? url.href : self.location.origin + "/";
  } catch {
    return self.location.origin + "/";
  }
}

self.addEventListener("push", (event) => {
  let data;
  try {
    data = event.data ? event.data.json() : {};
  } catch {
    data = { body: event.data ? event.data.text() : "" };
  }
  const title = typeof data.title === "string" && data.title ? data.title : "Notifikasi";
  const options = {
    body: typeof data.body === "string" ? data.body : "",
    icon: typeof data.icon === "string" ? data.icon : "/favicon.ico",
    badge: typeof data.icon === "string" ? data.icon : "/favicon.ico",
    tag: typeof data.tag === "string" ? data.tag : undefined,
    renotify: Boolean(data.tag),
    data: { url: safeUrl(data.url) },
    lang: "id",
  };
  if (typeof data.image === "string") options.image = data.image;
  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const target = safeUrl(event.notification.data && event.notification.data.url);
  event.waitUntil(
    (async () => {
      const windows = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
      for (const client of windows) {
        if (client.url === target && "focus" in client) return client.focus().catch(() => client);
      }
      for (const client of windows) {
        if (new URL(client.url).origin === self.location.origin && "navigate" in client) {
          // Focus can be refused (no user gesture); opening the page matters more.
          await client.focus().catch(() => undefined);
          const moved = await client.navigate(target).catch(() => null);
          if (moved) return moved;
        }
      }
      return self.clients.openWindow(target);
    })(),
  );
});
