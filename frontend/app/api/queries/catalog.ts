import { keepPreviousData, queryOptions, useQuery } from "@tanstack/react-query";

import { api } from "../client";
import type { CatalogListProductsParams } from "../generated/api";

export type ShopQuery = CatalogListProductsParams;

export const catalogKeys = {
  all: ["catalog"] as const,
  list: (q: ShopQuery) => [...catalogKeys.all, "list", q] as const,
  detail: (slug: string) => [...catalogKeys.all, "detail", slug] as const,
  related: (slug: string) => [...catalogKeys.all, "related", slug] as const,
  categories: () => [...catalogKeys.all, "categories"] as const,
  facets: (petType: string | null) => [...catalogKeys.all, "facets", petType] as const,
  suggest: (q: string) => [...catalogKeys.all, "suggest", q] as const,
};

export const productsQuery = (q: ShopQuery) =>
  queryOptions({
    queryKey: catalogKeys.list(q),
    queryFn: () => api.catalog.catalogListProducts(q),
  });

export const productQuery = (slug: string) =>
  queryOptions({
    queryKey: catalogKeys.detail(slug),
    queryFn: () => api.catalog.catalogGetProduct({ slug }),
  });

export const relatedQuery = (slug: string) =>
  queryOptions({
    queryKey: catalogKeys.related(slug),
    queryFn: () => api.catalog.catalogListRelated({ slug }),
  });

export const categoriesQuery = () =>
  queryOptions({
    queryKey: catalogKeys.categories(),
    queryFn: () => api.catalog.catalogListCategories(),
  });

export const facetsQuery = (petType: "dog" | "cat" | null) =>
  queryOptions({
    queryKey: catalogKeys.facets(petType),
    queryFn: () => api.catalog.catalogGetFacets(petType ? { pet_type: petType } : {}),
  });

/** Keeps the old page on screen while the next filter result loads. */
export const useProducts = (q: ShopQuery) =>
  useQuery({ ...productsQuery(q), placeholderData: keepPreviousData });

export const useRelated = (slug: string) => useQuery(relatedQuery(slug));

/** P19: the search overlay. Off until there are 2+ characters. */
export function useSuggestions(term: string) {
  const q = term.trim();
  return useQuery({
    queryKey: catalogKeys.suggest(q),
    queryFn: () => api.catalog.catalogListProducts({ q, page_size: 6, sort: "best_selling" }),
    enabled: q.length >= 2,
    staleTime: 30_000,
  });
}
