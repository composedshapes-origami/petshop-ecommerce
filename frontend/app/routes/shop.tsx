import { dehydrate, HydrationBoundary, QueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";

import type { Route } from "./+types/shop";
import { categoriesQuery, facetsQuery, productsQuery, useProducts } from "~/api/queries/catalog";
import { useQuery } from "@tanstack/react-query";
import { PageHero } from "~/components/layout/PageHero";
import { ProductCard } from "~/components/product/ProductCard";
import { Pagination } from "~/components/ui/Pagination";
import { t } from "~/i18n/id";
import { api } from "~/api/client";
import { searchTermOf, track } from "~/lib/analytics";
import { storeNameFrom } from "~/lib/meta";
import { PAGE_SIZE, parseShopParams, SORTS, withParams } from "~/lib/shopParams";

/** P2 /shop, P4 /anjing, P5 /kucing: one page, the pet is fixed by the route. */
function fixedPet(pathname: string): "dog" | "cat" | undefined {
  if (pathname === "/anjing") return "dog";
  if (pathname === "/kucing") return "cat";
  return undefined;
}

const TITLES = { "/anjing": t.shop.dogTitle, "/kucing": t.shop.catTitle } as const;

export async function loader({ request }: Route.LoaderArgs) {
  const url = new URL(request.url);
  const pet = fixedPet(url.pathname);
  const query = parseShopParams(url.searchParams, pet);
  const queryClient = new QueryClient();
  await Promise.all([
    queryClient.prefetchQuery(productsQuery(query)),
    queryClient.prefetchQuery(facetsQuery(query.pet_type ?? null)),
    queryClient.prefetchQuery(categoriesQuery()),
  ]);
  return { dehydratedState: dehydrate(queryClient), path: url.pathname };
}

export function meta({ matches, data, location }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  const path = (data?.path ?? "/shop") as keyof typeof TITLES | "/shop";
  const title = path === "/shop" ? t.shop.title : TITLES[path];
  // Filtered and paged views point at the clean URL, so they don't compete in search (M1).
  return [
    { title: `${title} | ${store}` },
    { name: "description", content: `${title}: treats, snack dan perlengkapan anjing dan kucing.` },
    { property: "og:title", content: `${title} | ${store}` },
    { tagName: "link", rel: "canonical", href: `${location.pathname}` },
    ...(location.search ? [{ name: "robots", content: "noindex,follow" }] : []),
  ];
}

// The hooks live below the boundary: a useQuery beside it runs before it hydrates the
// prefetched data, so on the server it would render the page empty.
export default function Shop(props: Route.ComponentProps) {
  return (
    <HydrationBoundary state={props.loaderData.dehydratedState}>
      <ShopView {...props} />
    </HydrationBoundary>
  );
}

function ShopView({ loaderData }: Route.ComponentProps) {
  const path = loaderData.path;
  const pet = fixedPet(path);
  const [sp] = useSearchParams();
  const navigate = useNavigate();
  const query = parseShopParams(sp, pet);
  const [layout, setLayout] = useState<"grid" | "list">("grid");
  const [filtersOpen, setFiltersOpen] = useState(false);
  const { data, isError, isFetching, refetch } = useProducts(query);
  const facets = useQuery(facetsQuery(query.pet_type ?? null)).data;
  const title = path === "/shop" ? t.shop.title : TITLES[path as keyof typeof TITLES];

  // One `search` per submitted term (R26): to GA4 (with consent) and to our own anonymous
  // log for "Kata kunci populer" (A22). Paging, sorting or filtering the same term doesn't count.
  const searched = useRef<string | null>(null);
  useEffect(() => {
    const term = query.q ? searchTermOf(query.q) : null;
    if (!term || searched.current === term) return;
    searched.current = term;
    track("search", { search_term: term });
    api.catalog.catalogLogSearch({ term }).catch(() => undefined); // best effort
  }, [query.q]);

  const go = (patch: Parameters<typeof withParams>[1], keepPage = false) => {
    const qs = withParams(sp, patch, keepPage).toString();
    void navigate(qs ? `?${qs}` : "?", { preventScrollReset: true });
  };
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;
  const hasFilters = [...sp.keys()].some((k) => k !== "hal" && k !== "sort");

  const filters = (
    <div className="flex flex-col gap-6">
      <fieldset>
        <legend className="mb-2 font-semibold text-navy-900">{t.shop.category}</legend>
        <ul className="flex flex-col gap-1">
          <li>
            <FilterLink active={!query.category} onClick={() => go({ kategori: null })}>
              {t.shop.allCategories}
            </FilterLink>
          </li>
          {facets?.categories
            .filter((c) => c.product_count > 0)
            .map((c) => (
              <li key={c.id} className={c.parent_id ? "ml-4" : ""}>
                <FilterLink
                  active={query.category === c.slug}
                  onClick={() => go({ kategori: c.slug })}
                >
                  {c.name} <span className="text-muted">({c.product_count})</span>
                </FilterLink>
              </li>
            ))}
        </ul>
      </fieldset>
      {!pet ? (
        <fieldset>
          <legend className="mb-2 font-semibold text-navy-900">{t.shop.petType}</legend>
          <div className="flex gap-2">
            {([null, "dog", "cat"] as const).map((p) => (
              <Chip
                key={p ?? "all"}
                active={(query.pet_type ?? null) === p}
                onClick={() => go({ jenis: p })}
              >
                {p === "dog" ? t.nav.dog : p === "cat" ? t.nav.cat : t.shop.allPets}
              </Chip>
            ))}
          </div>
        </fieldset>
      ) : null}
      {facets && facets.brands.length > 0 ? (
        <div>
          <label htmlFor="brand" className="mb-2 block font-semibold text-navy-900">
            {t.shop.brand}
          </label>
          <select
            id="brand"
            value={query.brand ?? ""}
            onChange={(e) => go({ merek: e.target.value })}
            className="h-11 w-full rounded-lg border border-navy-700/40 bg-white px-3"
          >
            <option value="">{t.shop.allBrands}</option>
            {facets.brands.map((b) => (
              <option key={b} value={b}>
                {b}
              </option>
            ))}
          </select>
        </div>
      ) : null}
      <PriceRange
        key={`${query.min_price ?? ""}-${query.max_price ?? ""}`}
        min={query.min_price}
        max={query.max_price}
        onApply={(min, max) => go({ min, max })}
      />
      <label className="flex min-h-11 items-center gap-3">
        <input
          type="checkbox"
          checked={!!query.in_stock}
          onChange={(e) => go({ stok: e.target.checked })}
          className="size-5 accent-navy-900"
        />
        {t.shop.inStock}
      </label>
      <label className="flex min-h-11 items-center gap-3">
        <input
          type="checkbox"
          checked={!!query.on_sale}
          onChange={(e) => go({ diskon: e.target.checked })}
          className="size-5 accent-navy-900"
        />
        {t.shop.onSale}
      </label>
      {hasFilters ? (
        <button
          type="button"
          onClick={() => void navigate("?", { preventScrollReset: true })}
          className="min-h-11 rounded-full border border-navy-900 px-4 font-medium text-navy-900 hover:bg-card"
        >
          {t.shop.reset}
        </button>
      ) : null}
    </div>
  );

  return (
    <>
      <PageHero
        title={title}
        crumbs={
          path === "/shop"
            ? [{ label: t.shop.title }]
            : [{ label: t.shop.title, to: "/shop" }, { label: title }]
        }
      />
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-8 lg:grid-cols-[16rem_1fr]">
        <aside aria-label={t.shop.filters}>
          <button
            type="button"
            aria-expanded={filtersOpen}
            aria-controls="shop-filters"
            onClick={() => setFiltersOpen((o) => !o)}
            className="mb-4 min-h-11 w-full rounded-full border border-navy-900 px-4 font-medium text-navy-900 lg:hidden"
          >
            {filtersOpen ? t.shop.hideFilters : t.shop.showFilters}
          </button>
          <div id="shop-filters" className={`${filtersOpen ? "block" : "hidden"} lg:block`}>
            {filters}
          </div>
        </aside>
        <section aria-live="polite" aria-busy={isFetching}>
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
            <p className="text-muted">{data ? t.shop.results(data.total) : " "}</p>
            <div className="flex items-center gap-2">
              <label htmlFor="sort" className="sr-only">
                {t.shop.sort}
              </label>
              <select
                id="sort"
                value={query.sort}
                onChange={(e) => go({ sort: e.target.value })}
                className="h-11 rounded-full border border-navy-700/40 bg-white px-4"
              >
                {SORTS.map((s) => (
                  <option key={s} value={s}>
                    {t.shop.sorts[s]}
                  </option>
                ))}
              </select>
              <div role="group" aria-label={t.shop.view} className="flex rounded-full bg-card p-1">
                {(["grid", "list"] as const).map((l) => (
                  <button
                    key={l}
                    type="button"
                    aria-pressed={layout === l}
                    onClick={() => setLayout(l)}
                    className={`min-h-9 rounded-full px-3 text-sm ${layout === l ? "bg-navy-900 text-white" : ""}`}
                  >
                    {t.shop[l]}
                  </button>
                ))}
              </div>
            </div>
          </div>
          {isError ? (
            <div role="alert" className="rounded-card bg-card p-6">
              <p>{t.shop.loadError}</p>
              <button
                type="button"
                onClick={() => void refetch()}
                className="mt-3 min-h-11 underline"
              >
                {t.shop.retry}
              </button>
            </div>
          ) : data && data.items.length === 0 ? (
            <div className="rounded-card bg-card p-8 text-center">
              <p>{hasFilters ? t.shop.empty : t.shop.emptyShop}</p>
              {hasFilters ? (
                <Link to="?" className="mt-3 inline-block min-h-11 underline">
                  {t.shop.reset}
                </Link>
              ) : null}
            </div>
          ) : (
            <ul
              className={
                layout === "grid"
                  ? "grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-5"
                  : "flex flex-col gap-4"
              }
            >
              {data?.items.map((p) => (
                <li key={p.id}>
                  <ProductCard product={p} layout={layout} />
                </li>
              ))}
            </ul>
          )}
          <Pagination page={query.page ?? 1} pages={pages} params={sp} />
        </section>
      </div>
    </>
  );
}

function FilterLink({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`min-h-11 w-full rounded-lg px-3 text-left hover:bg-card ${active ? "bg-card font-semibold" : ""}`}
    >
      {children}
    </button>
  );
}

function Chip({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`min-h-11 rounded-full px-4 ${active ? "bg-navy-900 text-white" : "bg-card hover:bg-aqua-100"}`}
    >
      {children}
    </button>
  );
}

function PriceRange({
  min,
  max,
  onApply,
}: {
  min: number | null | undefined;
  max: number | null | undefined;
  onApply: (min: string, max: string) => void;
}) {
  const [lo, setLo] = useState(min?.toString() ?? "");
  const [hi, setHi] = useState(max?.toString() ?? "");
  const bad = lo !== "" && hi !== "" && Number(lo) > Number(hi);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (!bad) onApply(lo, hi);
      }}
    >
      <p className="mb-2 font-semibold text-navy-900">{t.shop.price}</p>
      <div className="flex items-center gap-2">
        <input
          inputMode="numeric"
          pattern="[0-9]*"
          aria-label={t.shop.minPrice}
          placeholder="Rp min"
          value={lo}
          onChange={(e) => setLo(e.target.value.replace(/\D/g, ""))}
          className="h-11 w-full min-w-0 rounded-lg border border-navy-700/40 px-3"
        />
        <span aria-hidden>–</span>
        <input
          inputMode="numeric"
          pattern="[0-9]*"
          aria-label={t.shop.maxPrice}
          placeholder="Rp maks"
          value={hi}
          onChange={(e) => setHi(e.target.value.replace(/\D/g, ""))}
          className="h-11 w-full min-w-0 rounded-lg border border-navy-700/40 px-3"
        />
      </div>
      {bad ? (
        <p role="alert" className="mt-1 text-sm text-red-700">
          {t.validation.min(t.shop.maxPrice, Number(lo))}
        </p>
      ) : null}
      <button
        type="submit"
        className="mt-2 min-h-11 rounded-full bg-navy-900 px-5 font-medium text-white"
      >
        {t.shop.applyPrice}
      </button>
    </form>
  );
}
