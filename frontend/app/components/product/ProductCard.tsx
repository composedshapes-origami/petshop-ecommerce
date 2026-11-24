import { Link } from "react-router";

import type { ShopProductCard } from "~/api/generated/api";
import { t } from "~/i18n/id";

import { ProductImage } from "./Img";
import { Price } from "./Price";
import { WishlistButton } from "./WishlistButton";

export function ProductCard({
  product: p,
  layout = "grid",
}: {
  product: ShopProductCard;
  layout?: "grid" | "list";
}) {
  const row = layout === "list";
  return (
    <article
      className={`lift relative flex h-full overflow-hidden rounded-card bg-card ${row ? "gap-4 sm:items-stretch" : "flex-col"}`}
    >
      <Link
        to={`/produk/${p.slug}`}
        className={`block ${row ? "w-32 shrink-0 sm:w-48" : ""}`}
        tabIndex={-1}
        aria-hidden
      >
        <ProductImage
          image={p.cover}
          alt={p.name}
          sizes={row ? "192px" : "(min-width: 1024px) 25vw, (min-width: 640px) 33vw, 50vw"}
          className="size-full"
        />
      </Link>
      <div className="absolute top-2 left-2 flex flex-col gap-1">
        {p.discount_percent ? (
          <span className="rounded-full bg-sun-400 px-2 py-0.5 text-xs font-semibold text-navy-900">
            {t.shop.off(p.discount_percent)}
          </span>
        ) : p.on_sale ? (
          <span className="rounded-full bg-sun-400 px-2 py-0.5 text-xs font-semibold text-navy-900">
            {t.shop.sale}
          </span>
        ) : null}
        {!p.in_stock ? (
          <span className="rounded-full bg-navy-900 px-2 py-0.5 text-xs font-semibold text-white">
            {t.shop.soldOut}
          </span>
        ) : null}
      </div>
      <WishlistButton productId={p.id} className="absolute top-1 right-1" />
      <div className={`mt-auto flex flex-col gap-1 p-4 pt-3 ${row ? "flex-1 py-5" : ""}`}>
        {p.brand ? <p className="text-xs tracking-wide text-muted uppercase">{p.brand}</p> : null}
        <h3 className="text-base leading-snug font-semibold text-navy-900">
          <Link to={`/produk/${p.slug}`} className="after:absolute after:inset-0 hover:underline">
            {p.name}
          </Link>
        </h3>
        {row && p.short_description ? (
          <p className="hidden text-sm text-muted sm:block">{p.short_description}</p>
        ) : null}
        <Price min={p.min_price} max={p.max_price} compareAt={p.compare_at_price} />
      </div>
    </article>
  );
}
