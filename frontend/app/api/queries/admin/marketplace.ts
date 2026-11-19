import { api } from "~/api/client";
import type {
  AdminMarketplacePricingListFeeSetsParams,
  AdminMarketplacePricingListParams,
  FeeSetIn,
  PriceQuoteIn,
} from "~/api/generated/api";
import { clean } from "~/lib/admin/filters";
import type { Platform } from "~/lib/admin/marketplace";

import { adminKey, useAdminMutation, useAdminQuery } from "./common";

export const marketplaceKeys = {
  all: () => adminKey("marketplace"),
  pricing: (f: AdminMarketplacePricingListParams) => adminKey("marketplace", "pricing", f),
  feeSets: (f: AdminMarketplacePricingListFeeSetsParams) => adminKey("marketplace", "fee-sets", f),
  quote: (body: PriceQuoteIn) => adminKey("marketplace", "quote", body),
};

// ---------------------------------------------------------------- A18 pricing (R23)

export const usePricing = (f: AdminMarketplacePricingListParams) =>
  useAdminQuery(marketplaceKeys.pricing(f), () =>
    api.adminMarketplacePricing.adminMarketplacePricingList(clean(f)),
  );

export const useQuote = (body: PriceQuoteIn | null) =>
  useAdminQuery(
    marketplaceKeys.quote(body ?? ({} as PriceQuoteIn)),
    () => api.adminMarketplacePricing.adminMarketplacePricingQuote(body as PriceQuoteIn),
    body !== null,
  );

export const useSetListedPrice = () =>
  useAdminMutation(
    ({
      variantId,
      platform,
      price,
    }: {
      variantId: string;
      platform: Platform;
      price: number | null;
    }) =>
      api.adminMarketplacePricing.adminMarketplacePricingSetListedPrice(
        { variantId, platform },
        { listed_price: price },
      ),
    { invalidate: [marketplaceKeys.all()], ok: "Harga tayang disimpan." },
  );

export const useFeeSets = (f: AdminMarketplacePricingListFeeSetsParams) =>
  useAdminQuery(marketplaceKeys.feeSets(f), () =>
    api.adminMarketplacePricing.adminMarketplacePricingListFeeSets(clean(f)),
  );

export const useSaveFeeSet = (id: string | null) =>
  useAdminMutation(
    (body: FeeSetIn) =>
      id
        ? api.adminMarketplacePricing.adminMarketplacePricingUpdateFeeSet({ feeSetId: id }, body)
        : api.adminMarketplacePricing.adminMarketplacePricingCreateFeeSet(body),
    { fieldErrors: true, invalidate: [marketplaceKeys.all()], ok: "Tarif disimpan." },
  );

export const useDeleteFeeSet = () =>
  useAdminMutation(
    (id: string) =>
      api.adminMarketplacePricing.adminMarketplacePricingDeleteFeeSet({ feeSetId: id }),
    { invalidate: [marketplaceKeys.all()], ok: "Tarif dihapus." },
  );
