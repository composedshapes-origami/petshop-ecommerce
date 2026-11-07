import { useRouteLoaderData, useSearchParams } from "react-router";

import { useAdminBrand } from "~/api/queries/brand";
import { useSession } from "~/stores/session";

import { logosOf, normalizeBrand, type Brand, type BrandLogos } from "./brand";

export const PREVIEW_PARAM = "brand_preview";

interface RootData {
  brand: Brand;
  logos: BrandLogos;
  brandVersion: string | null;
}

/** The published brand from the root loader (SSR). */
export function usePublishedBrand(): RootData {
  const data = useRouteLoaderData("root") as RootData | undefined;
  return data ?? { brand: normalizeBrand(null), logos: logosOf(null), brandVersion: null };
}

/**
 * The brand to show. `?brand_preview=1` shows the draft to logged-in staff
 * who may view branding (D31). For everyone else the parameter does nothing:
 * the admin endpoint answers 401/403 and we keep the published brand.
 */
export function useActiveBrand(): { brand: Brand; logos: BrandLogos; previewing: boolean } {
  const { brand, logos } = usePublishedBrand();
  const [params] = useSearchParams();
  const wantsPreview = params.has(PREVIEW_PARAM);
  const authed = useSession((s) => s.status === "authenticated");
  const admin = useAdminBrand(wantsPreview);
  const draft = admin.data?.draft;
  if (wantsPreview && authed && draft) {
    return { brand: normalizeBrand(draft.data), logos: logosOf(draft), previewing: true };
  }
  return { brand, logos, previewing: false };
}
