/** Admin display helpers. Times are stored in UTC and shown in WIB (N7). */

const WIB = "Asia/Jakarta";

const dateTime = new Intl.DateTimeFormat("id-ID", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: WIB,
});
const dateOnly = new Intl.DateTimeFormat("id-ID", { dateStyle: "medium", timeZone: WIB });
const number = new Intl.NumberFormat("id-ID");

export const fmtDateTime = (iso: string | null | undefined) =>
  iso ? dateTime.format(new Date(iso)) : "–";
export const fmtDate = (iso: string | null | undefined) =>
  iso ? dateOnly.format(new Date(iso)) : "–";
export const fmtNumber = (n: number | null | undefined) => (n == null ? "–" : number.format(n));

/** Today's date in WIB as YYYY-MM-DD (for report date pickers). */
export function todayWib(now = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: WIB }).format(now);
}

export function addDays(ymd: string, days: number): string {
  const d = new Date(`${ymd}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** A WIB calendar day → the UTC instant of its midnight, for `date_from`/`date_to` filters. */
export function wibDayStartUtc(ymd: string): string {
  return new Date(`${ymd}T00:00:00+07:00`).toISOString();
}

/** `<input type="datetime-local">` value (WIB) ↔ ISO UTC. */
export function toLocalInput(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(new Date(iso).getTime() + 7 * 3600_000);
  return d.toISOString().slice(0, 16);
}
export function fromLocalInput(value: string): string | null {
  return value ? new Date(`${value}:00+07:00`).toISOString() : null;
}
