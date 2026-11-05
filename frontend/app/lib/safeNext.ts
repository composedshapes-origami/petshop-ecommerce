/**
 * Where to go after login. Only same-site paths are allowed, so `?next=` can't be
 * used to bounce a freshly logged-in user to another site (open redirect).
 */
export function safeNext(next: string | null | undefined, fallback = "/akun"): string {
  if (!next) return fallback;
  if (!next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) return fallback;
  // Reject control characters (CR/LF etc.), which could smuggle headers.
  if ([...next].some((ch) => ch.charCodeAt(0) < 0x20)) return fallback;
  if (next.startsWith("/masuk") || next.startsWith("/admin/masuk")) return fallback;
  return next;
}
