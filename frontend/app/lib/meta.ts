import { DEFAULT_BRAND, type Brand } from "./brand";

interface RootMatch {
  id: string;
  data?: unknown;
}

/** The published store name inside a route's `meta` (root loader data, D31). */
export function storeNameFrom(matches: readonly (RootMatch | undefined)[]): string {
  const root = matches.find((m) => m?.id === "root")?.data as { brand?: Brand } | undefined;
  return root?.brand?.store_name ?? DEFAULT_BRAND.store_name;
}
