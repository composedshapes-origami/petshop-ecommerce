import { Link } from "react-router";

import type { Route } from "./+types/wishlist";
import { useWishlist, useWishlistCards } from "~/api/queries/wishlist";
import { PageHero } from "~/components/layout/PageHero";
import { ProductCard } from "~/components/product/ProductCard";
import { t } from "~/i18n/id";
import { storeNameFrom } from "~/lib/meta";
import { useSession } from "~/stores/session";

export function meta({ matches }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [{ title: `${t.wishlist.title} | ${store}` }, { name: "robots", content: "noindex" }];
}

/** P16. Personal, so it renders in the browser and is kept out of search. */
export default function Wishlist() {
  const { ids } = useWishlist();
  const status = useSession((s) => s.status);
  const { data, isError, refetch } = useWishlistCards(ids);
  // Show only what's still saved (a heart tapped here drops its card at once) and still on sale.
  const cards = (data ?? []).filter((c) => ids.includes(c.id));
  const order = new Map(ids.map((id, i) => [id, i]));
  cards.sort((a, b) => (order.get(a.id) ?? 0) - (order.get(b.id) ?? 0));

  return (
    <>
      <PageHero title={t.wishlist.title} crumbs={[{ label: t.wishlist.title }]} />
      <div className="mx-auto max-w-6xl px-4 py-10 md:py-16">
        {status === "anonymous" && ids.length > 0 ? (
          <p className="mb-6 rounded-card bg-card p-4 text-navy-700">
            {t.wishlist.guestHint}{" "}
            <Link to="/masuk?next=/wishlist" className="font-semibold underline">
              {t.wishlist.login}
            </Link>
          </p>
        ) : null}
        {isError ? (
          <div role="alert" className="rounded-card bg-card p-8 text-center">
            <p>{t.wishlist.loadError}</p>
            <button
              type="button"
              onClick={() => void refetch()}
              className="mt-3 min-h-11 underline"
            >
              {t.wishlist.retry}
            </button>
          </div>
        ) : ids.length === 0 || (data && cards.length === 0) ? (
          <div className="rounded-card bg-card p-10 text-center">
            <p className="font-display text-2xl text-navy-900">{t.wishlist.empty}</p>
            <p className="mt-2 text-muted">{t.wishlist.emptyHint}</p>
            <Link
              to="/belanja"
              className="mt-6 inline-flex min-h-12 items-center rounded-full bg-sun-400 px-7 font-semibold text-navy-900 hover:bg-sun-500"
            >
              {t.wishlist.browse}
            </Link>
          </div>
        ) : (
          <>
            <p className="mb-5 text-muted">{t.wishlist.count(cards.length)}</p>
            <ul className="grid grid-cols-2 gap-3 sm:gap-5 md:grid-cols-3 lg:grid-cols-4">
              {cards.map((p) => (
                <li key={p.id}>
                  <ProductCard product={p} />
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </>
  );
}
