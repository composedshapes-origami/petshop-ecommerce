import { dehydrate, HydrationBoundary, QueryClient, useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { data, Link } from "react-router";

import type { Route } from "./+types/product";
import type { api } from "~/api/client";
import type { ShopProduct, ShopVariant } from "~/api/generated/api";
import { isHttpResponse } from "~/api/client";
import { productQuery, relatedQuery, useRelated } from "~/api/queries/catalog";
import { PageHero } from "~/components/layout/PageHero";
import { ProductImage } from "~/components/product/Img";
import { Price } from "~/components/product/Price";
import { ProductCard } from "~/components/product/ProductCard";
import { WishlistButton } from "~/components/product/WishlistButton";
import { JsonLd } from "~/components/ui/JsonLd";
import { t } from "~/i18n/id";
import { track, type GaItem } from "~/lib/analytics";
import { formatRupiah } from "~/lib/formatRupiah";
import { storeNameFrom } from "~/lib/meta";
import { useCartActions } from "~/api/queries/cart";
import { MAX_QTY_PER_LINE } from "~/stores/guestCart";
import { RichHtml } from "~/components/ui/RichHtml";

export async function loader({ params, request }: Route.LoaderArgs) {
  const queryClient = new QueryClient();
  try {
    await queryClient.fetchQuery(productQuery(params.slug));
  } catch (err) {
    if (isHttpResponse(err) && err.status === 404) throw data(null, { status: 404 });
    throw err;
  }
  await queryClient.prefetchQuery(relatedQuery(params.slug));
  return { dehydratedState: dehydrate(queryClient), origin: new URL(request.url).origin };
}

export function meta({ matches, loaderData, params }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  const product = loaderData?.dehydratedState.queries.find((q) => q.queryKey[1] === "detail")?.state
    .data as Awaited<ReturnType<typeof api.catalog.catalogGetProduct>> | undefined;
  if (!product) return [{ title: `${t.product.notFound} | ${store}` }];
  const title = product.seo_title || product.name;
  const description = product.meta_description || product.short_description || product.name;
  return [
    { title: `${title} | ${store}` },
    { name: "description", content: description },
    { tagName: "link", rel: "canonical", href: `${loaderData?.origin}/produk/${params.slug}` },
    { property: "og:type", content: "product" },
    { property: "og:title", content: title },
    { property: "og:description", content: description },
    ...(product.cover ? [{ property: "og:image", content: product.cover.src }] : []),
  ];
}

/**
 * `key` resets the picker (variant, qty, photo) when client navigation moves to another product.
 * The hooks live below the boundary: a useQuery beside it runs before it hydrates the
 * prefetched data, so on the server it would render the page empty.
 */
export default function Product(props: Route.ComponentProps) {
  return (
    <HydrationBoundary state={props.loaderData.dehydratedState}>
      <ProductView key={props.params.slug} slug={props.params.slug} />
    </HydrationBoundary>
  );
}

function ProductView({ slug }: { slug: string }) {
  const { data: p } = useQuery(productQuery(slug));
  const related = useRelated(slug).data;
  const { add } = useCartActions();
  const [variantId, setVariantId] = useState<string | null>(null);
  const [qty, setQty] = useState(1);
  const [imageIdx, setImageIdx] = useState(0);
  const [justAdded, setJustAdded] = useState(false);

  // GA4 view_item once per product shown (M2, R26); a no-op without consent.
  const viewed = useRef<string | null>(null);
  useEffect(() => {
    if (!p || viewed.current === p.id) return;
    viewed.current = p.id;
    const v = p.variants.find((x) => x.in_stock) ?? p.variants[0];
    if (v) track("view_item", { currency: "IDR", value: v.price, items: [gaItem(p, v, 1)] });
  }, [p]);

  if (!p) return null;
  const variant =
    p.variants.find((v) => v.id === variantId) ??
    p.variants.find((v) => v.in_stock) ??
    p.variants[0];
  const gallery =
    variant?.image && !p.images.some((i) => i.media_id === variant.image?.media_id)
      ? [variant.image, ...p.images]
      : p.images;
  const shown = gallery[imageIdx] ?? gallery[0] ?? null;
  const max = variant ? Math.min(variant.stock, MAX_QTY_PER_LINE) : 0;
  const canBuy = !!variant && variant.in_stock;

  const addToCart = () => {
    if (!variant || !canBuy) return;
    const n = Math.min(qty, max);
    add.mutate(
      { variantId: variant.id, qty: n },
      {
        onSuccess: () => {
          setJustAdded(true);
          track("add_to_cart", {
            currency: "IDR",
            value: variant.price * n,
            items: [gaItem(p, variant, n)],
          });
        },
      },
    );
  };

  return (
    <>
      <JsonLd
        data={{
          "@context": "https://schema.org",
          "@type": "Product",
          name: p.name,
          description: p.short_description || undefined,
          image: gallery.map((i) => i.src),
          sku: variant?.sku,
          brand: p.brand ? { "@type": "Brand", name: p.brand } : undefined,
          offers: {
            "@type": "AggregateOffer",
            priceCurrency: "IDR",
            lowPrice: p.min_price,
            highPrice: p.max_price,
            offerCount: p.variants.length,
            availability: p.in_stock
              ? "https://schema.org/InStock"
              : "https://schema.org/OutOfStock",
          },
        }}
      />
      <PageHero
        title={p.name}
        crumbs={[
          { label: t.shop.title, to: "/belanja" },
          ...(p.category_name && p.category_slug
            ? [{ label: p.category_name, to: `/belanja?kategori=${p.category_slug}` }]
            : []),
          { label: p.name },
        ]}
      />
      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-8 pb-28 md:grid-cols-2 md:pb-8">
        <section aria-label={t.product.gallery}>
          <div className="relative overflow-hidden rounded-card bg-card">
            <ProductImage
              image={shown}
              alt={p.name}
              sizes="(min-width: 768px) 50vw, 100vw"
              priority
              className="w-full"
            />
            <WishlistButton productId={p.id} className="absolute top-3 right-3" />
          </div>
          {gallery.length > 1 ? (
            <ul className="mt-3 flex gap-2 overflow-x-auto">
              {gallery.map((img, i) => (
                <li key={img.media_id} className="shrink-0">
                  <button
                    type="button"
                    onClick={() => setImageIdx(i)}
                    aria-label={t.product.imageN(i + 1)}
                    aria-current={i === imageIdx}
                    className={`size-16 overflow-hidden rounded-lg border-2 ${i === imageIdx ? "border-navy-900" : "border-transparent"}`}
                  >
                    <ProductImage image={img} alt={p.name} sizes="64px" className="size-full" />
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </section>

        <section>
          {p.brand ? <p className="text-sm tracking-wide text-muted uppercase">{p.brand}</p> : null}
          <div className="mt-1 flex items-baseline gap-3">
            {variant ? (
              <p className="font-display text-3xl text-navy-900">{formatRupiah(variant.price)}</p>
            ) : (
              <Price min={p.min_price} max={p.max_price} />
            )}
            {variant?.compare_at_price ? (
              <>
                <s className="text-muted">{formatRupiah(variant.compare_at_price)}</s>
                <span className="rounded-full bg-sun-400 px-2 py-0.5 text-sm font-semibold">
                  {t.shop.off(variant.discount_percent ?? 0)}
                </span>
              </>
            ) : null}
          </div>
          {p.short_description ? <p className="mt-3 text-navy-700">{p.short_description}</p> : null}

          {p.variants.length > 1 ? (
            <fieldset className="mt-6">
              <legend className="mb-2 font-semibold text-navy-900">{t.product.variant}</legend>
              <div className="flex flex-wrap gap-2">
                {p.variants.map((v) => (
                  <label
                    key={v.id}
                    className={`inline-flex min-h-11 cursor-pointer items-center rounded-full border-2 px-4 has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-navy-900 ${
                      v.id === variant?.id ? "border-navy-900 bg-card" : "border-navy-900/20"
                    } ${v.in_stock ? "" : "text-muted line-through"}`}
                  >
                    <input
                      type="radio"
                      name="variant"
                      value={v.id}
                      checked={v.id === variant?.id}
                      onChange={() => {
                        setVariantId(v.id);
                        setQty(1);
                        setJustAdded(false);
                        const at = gallery.findIndex((g) => g.media_id === v.image?.media_id);
                        if (at >= 0) setImageIdx(at);
                      }}
                      className="sr-only"
                    />
                    {v.name}
                  </label>
                ))}
              </div>
            </fieldset>
          ) : null}

          {variant ? (
            <p className="mt-4 text-sm text-muted">
              {canBuy
                ? variant.stock <= 5
                  ? t.product.stockLeft(variant.stock)
                  : t.product.inStock
                : t.product.outOfStock}
              {" · "}
              {t.product.sku} {variant.sku} · {t.product.weight(variant.weight_grams)}
            </p>
          ) : null}

          <div className="mt-6 hidden items-center gap-3 md:flex">
            <QtyStepper qty={qty} max={max} onChange={setQty} disabled={!canBuy} />
            <AddButton canBuy={canBuy} onClick={addToCart} />
          </div>
          <div aria-live="polite" className="mt-3 min-h-6 text-sm">
            {justAdded ? (
              <span className="text-green-800">
                {t.product.added}.{" "}
                <Link to="/keranjang" className="font-semibold underline">
                  {t.product.viewCart}
                </Link>
              </span>
            ) : add.isError ? (
              <span role="alert" className="text-red-700">
                {t.cart.updateError}
              </span>
            ) : null}
          </div>

          {p.description ? (
            <div className="mt-8">
              <h2 className="mb-2 text-xl text-navy-900">{t.product.description}</h2>
              <RichHtml className="prose-petshop text-navy-700" html={p.description} />
            </div>
          ) : null}
          {p.tags.length > 0 ? (
            <ul className="mt-6 flex flex-wrap gap-2" aria-label={t.product.tags}>
              {p.tags.map((tag) => (
                <li key={tag}>
                  <Link
                    to={`/belanja?q=${encodeURIComponent(tag)}`}
                    className="rounded-full bg-card px-3 py-1 text-sm hover:bg-aqua-100"
                  >
                    #{tag}
                  </Link>
                </li>
              ))}
            </ul>
          ) : null}
        </section>
      </div>

      {/* V7: sticky add-to-cart on phones */}
      <div className="fixed inset-x-0 bottom-0 z-30 flex items-center gap-3 border-t border-navy-900/10 bg-white p-3 md:hidden">
        <QtyStepper qty={qty} max={max} onChange={setQty} disabled={!canBuy} />
        <AddButton canBuy={canBuy} onClick={addToCart} />
      </div>

      {related && related.length > 0 ? (
        <section className="mx-auto max-w-6xl px-4 py-10">
          <h2 className="mb-5 text-2xl text-navy-900">{t.product.related}</h2>
          <ul className="grid grid-cols-2 gap-3 sm:gap-5 md:grid-cols-4">
            {related.map((r) => (
              <li key={r.id}>
                <ProductCard product={r} />
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </>
  );
}

function AddButton({ canBuy, onClick }: { canBuy: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={!canBuy}
      className="min-h-11 flex-1 rounded-full bg-sun-400 px-6 font-semibold text-navy-900 hover:bg-sun-500 disabled:cursor-not-allowed disabled:bg-navy-900/10 disabled:text-muted md:flex-none"
    >
      {canBuy ? t.product.addToCart : t.product.outOfStock}
    </button>
  );
}

function QtyStepper({
  qty,
  max,
  onChange,
  disabled,
}: {
  qty: number;
  max: number;
  onChange: (n: number) => void;
  disabled: boolean;
}) {
  const clamp = (n: number) => Math.max(1, Math.min(max || 1, n));
  return (
    <div className="inline-flex items-center rounded-full border border-navy-700/40">
      <button
        type="button"
        aria-label={t.product.qtyMinus}
        disabled={disabled || qty <= 1}
        onClick={() => onChange(clamp(qty - 1))}
        className="size-11 rounded-full text-xl disabled:opacity-40"
      >
        −
      </button>
      <input
        aria-label={t.product.quantity}
        inputMode="numeric"
        value={qty}
        disabled={disabled}
        onChange={(e) => onChange(clamp(Number(e.target.value.replace(/\D/g, "")) || 1))}
        className="w-10 bg-transparent text-center"
      />
      <button
        type="button"
        aria-label={t.product.qtyPlus}
        disabled={disabled || qty >= max}
        onClick={() => onChange(clamp(qty + 1))}
        className="size-11 rounded-full text-xl disabled:opacity-40"
      >
        +
      </button>
    </div>
  );
}

/** Catalog data only (no personal data) for GA4 items. */
function gaItem(p: ShopProduct, v: ShopVariant, quantity: number): GaItem {
  return {
    item_id: v.sku,
    item_name: p.name,
    item_variant: v.name,
    ...(p.brand ? { item_brand: p.brand } : {}),
    ...(p.category_name ? { item_category: p.category_name } : {}),
    price: v.price,
    quantity,
  };
}
