/** Marketplace helpers (R23, R24): platform and fee labels, percent ↔ basis points. */
import type { FeeLineIn } from "~/api/generated/api";

export const PLATFORMS = ["tiktok_shop", "shopee", "tokopedia", "blibli", "lazada"] as const;
export type Platform = (typeof PLATFORMS)[number];

export const PLATFORM_LABELS: Record<Platform, string> = {
  tiktok_shop: "TikTok Shop",
  shopee: "Shopee",
  tokopedia: "Tokopedia",
  blibli: "Blibli",
  lazada: "Lazada",
};

export const isPlatform = (v: string): v is Platform =>
  (PLATFORMS as readonly string[]).includes(v);

export type FeeGroup = FeeLineIn["fee_group"];

/** In the order the platforms list them (requirements R23). */
export const FEE_GROUPS: { value: FeeGroup; label: string; example: string }[] = [
  { value: "promo", label: "Biaya promosi", example: "Biaya Layanan Promo XTRA+" },
  { value: "shipping", label: "Ongkos kirim (net)", example: "Estimasi Subtotal Ongkos Kirim" },
  { value: "free_shipping", label: "Gratis ongkir", example: "Biaya Gratis Ongkir XTRA" },
  { value: "platform", label: "Biaya platform", example: "Biaya Administrasi" },
  { value: "misc", label: "Biaya lainnya", example: "Biaya Lainnya" },
  { value: "tax", label: "Pajak", example: "PPh 22" },
  {
    value: "additional_services",
    label: "Layanan tambahan",
    example: "Subtotal Biaya Layanan Tambahan",
  },
];

export const feeGroupLabel = (g: string) => FEE_GROUPS.find((x) => x.value === g)?.label ?? g;

/** 950 → "9,5". Basis points keep money maths in integers (D16). */
export function bpToPercent(bp: number): string {
  return (bp / 100).toLocaleString("id-ID", { maximumFractionDigits: 2 });
}

/** "9,5" or "9.5" → 950. Null when it isn't a percentage with at most 2 decimals. */
export function percentToBp(text: string): number | null {
  const t = text.trim().replace(",", ".");
  if (t === "") return 0;
  if (!/^\d{1,3}(\.\d{1,2})?$/.test(t)) return null;
  const [whole = "0", frac = ""] = t.split(".");
  return Number(whole) * 100 + Number(frac.padEnd(2, "0"));
}

export const fmtPercentBp = (bp: number | null | undefined) =>
  bp == null ? "–" : `${bpToPercent(bp)}%`;
