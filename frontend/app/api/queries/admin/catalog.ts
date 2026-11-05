import { api } from "~/api/client";
import type {
  AdminInventoryListMovementsParams,
  AdminInventoryListParams,
  AdminProductsListParams,
  BodyAdminMediaCreate,
  CategoryCreate,
  CategoryUpdate,
  ProductCreate,
  ProductImageIn,
  ProductUpdate,
  Restock,
  StockSet,
  VariantCreate,
  VariantUpdate,
} from "~/api/generated/api";
import { clean } from "~/lib/admin/filters";

import { adminKey, useAdminMutation, useAdminQuery } from "./common";

export const catalogKeys = {
  categories: () => adminKey("categories"),
  products: () => adminKey("products"),
  productList: (f: AdminProductsListParams) => adminKey("products", "list", f),
  product: (id: string) => adminKey("products", "detail", id),
  inventory: () => adminKey("inventory"),
  inventoryList: (f: AdminInventoryListParams) => adminKey("inventory", "list", f),
  movements: (f: AdminInventoryListMovementsParams) => adminKey("inventory", "movements", f),
  media: (purpose?: string) => adminKey("media", purpose ?? "all"),
};

// ---------------------------------------------------------------- categories

export const useCategories = () =>
  useAdminQuery(catalogKeys.categories(), () => api.adminCategories.adminCategoriesList());

export const useCreateCategory = () =>
  useAdminMutation((body: CategoryCreate) => api.adminCategories.adminCategoriesCreate(body), {
    fieldErrors: true,
    invalidate: [catalogKeys.categories()],
  });

export const useUpdateCategory = () =>
  useAdminMutation(
    ({ id, body }: { id: string; body: CategoryUpdate }) =>
      api.adminCategories.adminCategoriesUpdate({ categoryId: id }, body),
    { fieldErrors: true, invalidate: [catalogKeys.categories()] },
  );

export const useDeleteCategory = () =>
  useAdminMutation((id: string) => api.adminCategories.adminCategoriesDelete({ categoryId: id }), {
    invalidate: [catalogKeys.categories()],
    ok: "Kategori dihapus.",
  });

// ---------------------------------------------------------------- products

export const useProducts = (f: AdminProductsListParams) =>
  useAdminQuery(catalogKeys.productList(f), () => api.adminProducts.adminProductsList(clean(f)));

export const useProduct = (id: string | undefined) =>
  useAdminQuery(
    catalogKeys.product(id ?? ""),
    () => api.adminProducts.adminProductsGet({ productId: id ?? "" }),
    !!id,
  );

const productWrites = { invalidate: [catalogKeys.products(), catalogKeys.inventory()] };

export const useCreateProduct = () =>
  useAdminMutation((body: ProductCreate) => api.adminProducts.adminProductsCreate(body), {
    fieldErrors: true,
    ...productWrites,
    ok: "Produk dibuat.",
  });

export const useUpdateProduct = (id: string) =>
  useAdminMutation(
    (body: ProductUpdate) => api.adminProducts.adminProductsUpdate({ productId: id }, body),
    { fieldErrors: true, ...productWrites },
  );

export const useDeleteProduct = () =>
  useAdminMutation((id: string) => api.adminProducts.adminProductsDelete({ productId: id }), {
    ...productWrites,
    ok: "Produk dihapus.",
  });

export const useBulkActive = () =>
  useAdminMutation(
    (body: { ids: string[]; is_active: boolean }) =>
      api.adminProducts.adminProductsBulkActive(body),
    { ...productWrites, ok: (r) => `${r.updated} produk diperbarui.` },
  );

export const useDuplicateProduct = () =>
  useAdminMutation((id: string) => api.adminProducts.adminProductsDuplicate({ productId: id }), {
    ...productWrites,
    ok: "Salinan dibuat sebagai draf.",
  });

export const useSetImages = (id: string) =>
  useAdminMutation(
    (images: ProductImageIn[]) =>
      api.adminProducts.adminProductsSetImages({ productId: id }, { images }),
    { invalidate: [catalogKeys.product(id), catalogKeys.products()], ok: "Gambar disimpan." },
  );

export const useCreateVariant = (productId: string) =>
  useAdminMutation(
    (body: VariantCreate) => api.adminProducts.adminProductsCreateVariant({ productId }, body),
    {
      fieldErrors: true,
      ...productWrites,
      ok: "Varian ditambahkan.",
    },
  );

export const useUpdateVariant = () =>
  useAdminMutation(
    ({ id, body }: { id: string; body: VariantUpdate }) =>
      api.adminProducts.adminProductsUpdateVariant({ variantId: id }, body),
    { fieldErrors: true, ...productWrites },
  );

export const useDeleteVariant = () =>
  useAdminMutation(
    (id: string) => api.adminProducts.adminProductsDeleteVariant({ variantId: id }),
    {
      ...productWrites,
      ok: "Varian dihapus.",
    },
  );

// ---------------------------------------------------------------- inventory

export const useInventory = (f: AdminInventoryListParams) =>
  useAdminQuery(catalogKeys.inventoryList(f), () =>
    api.adminInventory.adminInventoryList(clean(f)),
  );

export const useMovements = (f: AdminInventoryListMovementsParams, enabled = true) =>
  useAdminQuery(
    catalogKeys.movements(f),
    () => api.adminInventory.adminInventoryListMovements(clean(f)),
    enabled,
  );

const stockWrites = { invalidate: [catalogKeys.inventory(), catalogKeys.products()] };

export const useSetStock = () =>
  useAdminMutation(
    ({ id, body }: { id: string; body: StockSet }) =>
      api.adminInventory.adminInventoryUpdate({ variantId: id }, body),
    { fieldErrors: true, ...stockWrites, ok: "Stok diperbarui." },
  );

export const useRestock = () =>
  useAdminMutation(
    ({ id, body }: { id: string; body: Restock }) =>
      api.adminInventory.adminInventoryRestock({ variantId: id }, body),
    { fieldErrors: true, ...stockWrites, ok: "Stok ditambahkan." },
  );

// ---------------------------------------------------------------- media

export const useUploadMedia = () =>
  useAdminMutation((body: BodyAdminMediaCreate) => api.adminMedia.adminMediaCreate(body), {
    silentErrors: true,
    ok: false,
  });
