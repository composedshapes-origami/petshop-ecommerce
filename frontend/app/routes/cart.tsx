import { useState } from "react";
import { Link } from "react-router";

import type { Route } from "./+types/cart";
import { apiErrorCode, apiErrorDetails } from "~/api/client";
import type { CartLine } from "~/api/generated/api";
import { useCart, useCartActions } from "~/api/queries/cart";
import { CartNotice, useRetryMerge } from "~/components/cart/CartNotice";
import { PageHero } from "~/components/layout/PageHero";
import { ProductImage } from "~/components/product/Img";
import { t } from "~/i18n/id";
import { formatRupiah } from "~/lib/formatRupiah";
import { storeNameFrom } from "~/lib/meta";
import { MAX_QTY_PER_LINE, useGuestCart } from "~/stores/guestCart";

export function meta({ matches }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [{ title: `${t.cart.title} | ${store}` }, { name: "robots", content: "noindex" }];
}

/**
 * P6 (R8, R12, D7). Guests: the browser keeps variant IDs and quantities, and the
 * server's preview gives names, prices and stock. Logged in: the server cart.
 * Prices and stock are re-checked every time the page opens.
 */
export default function Cart() {
  const { mode, query, empty } = useCart();
  useRetryMerge();
  const cart = query.data;

  return (
    <>
      <PageHero title={t.cart.title} crumbs={[{ label: t.cart.title }]} />
      <section className="mx-auto max-w-4xl px-4 py-10">
        <CartNotice />
        {mode === "loading" || (!empty && query.isPending) ? (
          <p className="text-muted" role="status">
            {t.cart.loading}
          </p>
        ) : empty ? (
          <div>
            <p className="text-muted">{t.cart.empty}</p>
            <Link
              to="/belanja"
              className="mt-4 inline-flex min-h-11 items-center rounded-full bg-sun-400 px-6 font-semibold text-navy-900 hover:bg-sun-500"
            >
              {t.cart.continue}
            </Link>
          </div>
        ) : query.isError || !cart ? (
          <div role="alert">
            <p className="text-red-700">{t.cart.loadError}</p>
            <button
              type="button"
              onClick={() => void query.refetch()}
              className="mt-3 min-h-11 font-semibold text-navy-900 underline"
            >
              {t.cart.retry}
            </button>
          </div>
        ) : (
          <div className="grid gap-6 md:grid-cols-[1fr_18rem]">
            <div>
              <p className="mb-3 text-sm text-muted">{t.cart.items(cart.item_count)}</p>
              <ul className="divide-y divide-white rounded-card bg-card">
                {cart.lines.map((line) => (
                  <CartRow key={line.variant_id} line={line} />
                ))}
              </ul>
            </div>
            <aside className="h-fit rounded-card bg-card p-5" aria-label={t.cart.subtotal}>
              <div className="flex items-baseline justify-between">
                <span className="text-navy-700">{t.cart.subtotal}</span>
                <span className="text-xl font-bold text-navy-900">
                  {formatRupiah(cart.subtotal)}
                </span>
              </div>
              <p className="mt-2 text-sm text-muted">{t.cart.shippingLater}</p>
              {!cart.ready ? (
                <p className="mt-3 text-sm text-red-700" role="alert">
                  {t.cart.notReady}
                </p>
              ) : null}
              <Link
                to={mode === "server" ? "/checkout" : "/masuk?next=/checkout"}
                aria-disabled={!cart.ready}
                className="mt-4 inline-flex min-h-12 w-full items-center justify-center rounded-full bg-sun-400 px-6 font-semibold text-navy-900 hover:bg-sun-500 aria-disabled:pointer-events-none aria-disabled:opacity-50"
              >
                {mode === "server" ? t.cart.checkout : t.cart.loginToCheckout}
              </Link>
              <Link
                to="/belanja"
                className="mt-3 block text-center text-sm text-navy-700 underline"
              >
                {t.cart.continue}
              </Link>
            </aside>
          </div>
        )}
      </section>
    </>
  );
}

function statusText(line: CartLine): string | null {
  if (line.status === "reduced") return t.cart.status.reduced(line.stock);
  if (line.status === "out_of_stock") return t.cart.status.out_of_stock;
  if (line.status === "unavailable") return t.cart.status.unavailable;
  return null;
}

function CartRow({ line }: { line: CartLine }) {
  const { mode, setQty, remove } = useCartActions();
  const [error, setError] = useState<string | null>(null);
  const max = Math.min(MAX_QTY_PER_LINE, Math.max(line.stock, 1));
  const busy = setQty.isPending || remove.isPending;
  const name = `${line.product_name}${line.variant_name ? ` · ${line.variant_name}` : ""}`;
  const note = statusText(line);
  // A reduced line shows what can be bought; changing it starts from there.
  const fromServer = line.status === "ok" ? line.quantity : line.requested_quantity;
  // Guests: the browser cart changes at once, the server preview a moment later, so
  // count from the browser cart or a quick second click would repeat the first.
  const guestQty = useGuestCart((s) => s.items.find((i) => i.variantId === line.variant_id)?.qty);
  const shown = mode === "server" ? fromServer : (guestQty ?? fromServer);

  const change = (qty: number) => {
    setError(null);
    setQty.mutate(
      { variantId: line.variant_id, qty },
      {
        onError: (err) => {
          const stock = apiErrorDetails(err).stock;
          setError(
            apiErrorCode(err) === "OUT_OF_STOCK" && typeof stock === "number"
              ? t.cart.stockLimit(stock)
              : t.cart.updateError,
          );
        },
      },
    );
  };

  return (
    <li className="flex gap-3 p-4">
      <div className="size-20 shrink-0 self-start overflow-hidden rounded-xl bg-white">
        <ProductImage image={line.image} alt={line.product_name} sizes="80px" />
      </div>
      <div className="min-w-0 flex-1">
        {line.product_slug ? (
          <Link
            to={`/produk/${line.product_slug}`}
            className="font-semibold text-navy-900 hover:underline"
          >
            {name}
          </Link>
        ) : (
          <span className="font-semibold text-muted">{name}</span>
        )}
        <p className="text-sm text-navy-700">{t.cart.unitPrice(formatRupiah(line.unit_price))}</p>
        {line.price_changed_from != null ? (
          <p className="text-sm text-navy-700">
            {t.cart.priceChanged(formatRupiah(line.price_changed_from))}
          </p>
        ) : null}
        {note ? (
          <p className="mt-1 text-sm text-red-700" role="alert">
            {note}
          </p>
        ) : null}
        <div className="mt-2 flex flex-wrap items-center gap-2">
          {line.status !== "unavailable" && line.status !== "out_of_stock" ? (
            <div className="flex items-center rounded-full border border-navy-700/40 bg-white">
              <button
                type="button"
                aria-label={t.cart.qtyMinus}
                disabled={busy || shown <= 1}
                onClick={() => change(Math.min(shown - 1, max))}
                className="size-11 rounded-full text-lg font-bold text-navy-900 disabled:opacity-40"
              >
                −
              </button>
              <label className="sr-only" htmlFor={`qty-${line.variant_id}`}>
                {t.cart.quantity}
              </label>
              <input
                id={`qty-${line.variant_id}`}
                type="number"
                inputMode="numeric"
                min={1}
                max={max}
                value={shown}
                disabled={busy}
                onChange={(e) => {
                  const qty = Math.floor(Number(e.target.value));
                  if (qty >= 1) change(Math.min(qty, max));
                }}
                className="h-11 w-12 bg-transparent text-center text-navy-900"
              />
              <button
                type="button"
                aria-label={t.cart.qtyPlus}
                disabled={busy || shown >= max}
                onClick={() => change(shown + 1)}
                className="size-11 rounded-full text-lg font-bold text-navy-900 disabled:opacity-40"
              >
                +
              </button>
            </div>
          ) : null}
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              remove.mutate(line.variant_id, { onError: () => setError(t.cart.updateError) })
            }
            className="min-h-11 rounded-full px-3 text-sm text-red-700 hover:bg-white"
          >
            {t.cart.remove}
          </button>
        </div>
        {error ? (
          <p className="mt-1 text-sm text-red-700" role="alert">
            {error}
          </p>
        ) : null}
      </div>
      <p className="shrink-0 font-semibold text-navy-900">{formatRupiah(line.line_total)}</p>
    </li>
  );
}
