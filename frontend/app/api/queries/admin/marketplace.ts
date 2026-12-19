import { api } from "~/api/client";
import type {
  AdminMarketplaceDailySalesParams,
  BlibliCredentials,
  AdminMarketplaceListListingsParams,
  AdminMarketplaceListOrdersParams,
  AdminMarketplaceListStockParams,
  AdminMarketplacePricingListFeeSetsParams,
  AdminMarketplacePricingListParams,
  FakeOrderIn,
  FeeSetIn,
  MappingIn,
  MarketplaceSettingsIn,
  PriceQuoteIn,
  StockRowUpdate,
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

// ---------------------------------------------------------------- A19 channels and stock (R24)

export const channelKeys = {
  channels: () => adminKey("marketplace", "channels"),
  listings: (f: AdminMarketplaceListListingsParams) => adminKey("marketplace", "listings", f),
  stock: (f: AdminMarketplaceListStockParams) => adminKey("marketplace", "stock", f),
  settings: () => adminKey("marketplace", "settings"),
  daily: (f: AdminMarketplaceDailySalesParams) => adminKey("marketplace", "daily", f),
  orders: (f: AdminMarketplaceListOrdersParams) => adminKey("marketplace", "orders", f),
};

/** Stock, listings and sales all move after a sync or a mapping. */
const afterSync = {
  invalidate: [marketplaceKeys.all(), adminKey("inventory"), adminKey("reports", "dashboard")],
};

export const useChannels = () =>
  useAdminQuery(channelKeys.channels(), () => api.adminMarketplace.adminMarketplaceListChannels());

/** Step 1 of connecting (D44): where to send the browser, or "credentials" for Blibli. */
export const useStartConnect = () =>
  useAdminMutation(
    (platform: Platform) => api.adminMarketplace.adminMarketplaceConnect({ platform }),
    { ok: false },
  );

export const useDisconnect = () =>
  useAdminMutation(
    (platform: Platform) => api.adminMarketplace.adminMarketplaceDisconnect({ platform }),
    { invalidate: [marketplaceKeys.all()], ok: "Platform diputuskan." },
  );

/** Blibli: the seller's API key instead of a redirect. */
export const useConnectCredentials = () =>
  useAdminMutation(
    ({ platform, body }: { platform: Platform; body: BlibliCredentials }) =>
      api.adminMarketplace.adminMarketplaceConnectCredentials({ platform }, body),
    { fieldErrors: true, invalidate: [marketplaceKeys.all()], ok: "Platform terhubung." },
  );

export const useSync = () =>
  useAdminMutation(() => api.adminMarketplace.adminMarketplaceSync(), {
    ...afterSync,
    ok: (r) => {
      const failed = r.platforms.filter((p) => !p.ok).length;
      const sold = r.platforms.reduce((s, p) => s + (p.units_sold ?? 0), 0);
      return r.platforms.length === 0
        ? "Belum ada platform yang terhubung."
        : `Sinkron selesai: ${sold} unit terjual${failed ? `, ${failed} platform gagal` : ""}.`;
    },
  });

export const useListings = (f: AdminMarketplaceListListingsParams) =>
  useAdminQuery(channelKeys.listings(f), () =>
    api.adminMarketplace.adminMarketplaceListListings(clean(f)),
  );

export const useSetMapping = () =>
  useAdminMutation((body: MappingIn) => api.adminMarketplace.adminMarketplaceSetMapping(body), {
    ...afterSync,
    ok: "Pemetaan SKU disimpan.",
  });

export const useImportProducts = () =>
  useAdminMutation(
    (platform: Platform) => api.adminMarketplace.adminMarketplaceImportProducts({ platform }),
    {
      invalidate: [...afterSync.invalidate, adminKey("products")],
      ok: (r) =>
        r.products
          ? `${r.products} produk draf (${r.variants} SKU) dibuat dan dipetakan.`
          : "Tidak ada SKU yang bisa dibuat jadi produk.",
    },
  );

export const useStockRows = (f: AdminMarketplaceListStockParams) =>
  useAdminQuery(channelKeys.stock(f), () =>
    api.adminMarketplace.adminMarketplaceListStock(clean(f)),
  );

export const useUpdateStockRow = () =>
  useAdminMutation(
    ({ variantId, body }: { variantId: string; body: StockRowUpdate }) =>
      api.adminMarketplace.adminMarketplaceUpdateStockRow({ variantId }, body),
    { fieldErrors: true, invalidate: [marketplaceKeys.all(), adminKey("reports", "dashboard")] },
  );

export const useMarketplaceSettings = () =>
  useAdminQuery(channelKeys.settings(), () => api.adminMarketplace.adminMarketplaceGetSettings());

export const useUpdateMarketplaceSettings = () =>
  useAdminMutation(
    (body: MarketplaceSettingsIn) => api.adminMarketplace.adminMarketplaceUpdateSettings(body),
    { fieldErrors: true, invalidate: [marketplaceKeys.all(), adminKey("reports", "dashboard")] },
  );

export const useDailySales = (f: AdminMarketplaceDailySalesParams) =>
  useAdminQuery(channelKeys.daily(f), () =>
    api.adminMarketplace.adminMarketplaceDailySales(clean(f)),
  );

export const useMarketplaceOrders = (f: AdminMarketplaceListOrdersParams) =>
  useAdminQuery(channelKeys.orders(f), () =>
    api.adminMarketplace.adminMarketplaceListOrders(clean(f)),
  );

export const useFakeOrder = () =>
  useAdminMutation((body: FakeOrderIn) => api.adminMarketplace.adminMarketplaceFakeOrder(body), {
    ...afterSync,
    ok: "Pesanan uji dibuat dan disinkronkan.",
  });
