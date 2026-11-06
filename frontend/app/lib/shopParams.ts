import type { ShopQuery } from "~/api/queries/catalog";

/** URL ↔ filters for P2/P4/P5. Page and filters live in the URL so links work and share (R5). */
export const SORTS = ["newest", "price_asc", "price_desc", "best_selling"] as const;
export type Sort = (typeof SORTS)[number];
export const PAGE_SIZE = 12;

const toInt = (v: string | null): number | undefined => {
  if (v === null || !/^\d{1,10}$/.test(v)) return undefined;
  return Number(v);
};

export function parseShopParams(sp: URLSearchParams, fixedPet?: "dog" | "cat"): ShopQuery {
  const sort = sp.get("sort");
  const pet = sp.get("jenis");
  const q: ShopQuery = {
    page: Math.max(1, toInt(sp.get("hal")) ?? 1),
    page_size: PAGE_SIZE,
    sort: SORTS.includes(sort as Sort) ? (sort as Sort) : "newest",
  };
  const pt = fixedPet ?? (pet === "dog" || pet === "cat" ? pet : undefined);
  if (pt) q.pet_type = pt;
  const text = sp.get("q")?.trim();
  if (text) q.q = text.slice(0, 100);
  const category = sp.get("kategori");
  if (category) q.category = category;
  const brand = sp.get("merek");
  if (brand) q.brand = brand;
  const min = toInt(sp.get("min"));
  if (min !== undefined) q.min_price = min;
  const max = toInt(sp.get("max"));
  if (max !== undefined) q.max_price = max;
  if (sp.get("stok") === "1") q.in_stock = true;
  if (sp.get("diskon") === "1") q.on_sale = true;
  return q;
}

/** Only non-default values are written, so `/shop` stays clean. Changing a filter resets the page. */
export function withParams(
  sp: URLSearchParams,
  patch: Record<string, string | number | boolean | null | undefined>,
  keepPage = false,
): URLSearchParams {
  const next = new URLSearchParams(sp);
  for (const [k, v] of Object.entries(patch)) {
    if (v === null || v === undefined || v === "" || v === false) next.delete(k);
    else next.set(k, v === true ? "1" : String(v));
  }
  if (!keepPage) next.delete("hal");
  if (next.get("hal") === "1") next.delete("hal");
  if (next.get("sort") === "newest") next.delete("sort");
  return next;
}

/** Page numbers to show with gaps: 1 … 4 5 [6] 7 8 … 20 */
export function pageWindow(current: number, last: number): (number | "gap")[] {
  const keep = new Set([1, last, current - 1, current, current + 1]);
  const nums = [...keep].filter((n) => n >= 1 && n <= last).sort((a, b) => a - b);
  const out: (number | "gap")[] = [];
  nums.forEach((n, i) => {
    const prev = nums[i - 1];
    if (prev !== undefined && n - prev > 1) out.push("gap");
    out.push(n);
  });
  return out;
}
