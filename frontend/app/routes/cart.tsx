import { Link } from "react-router";

import type { Route } from "./+types/cart";
import { t } from "~/i18n/id";
import { storeNameFrom } from "~/lib/meta";
import { MAX_QTY_PER_LINE, selectGuestCartCount, useGuestCart } from "~/stores/guestCart";

export function meta({ matches }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [{ title: `${t.cart.title} | ${store}` }, { name: "robots", content: "noindex" }];
}

/**
 * M0 shell of P6. Shows the guest cart (D7). In M4 this page calls
 * POST /cart/preview for names, prices and stock, and the button goes to
 * /masuk?next=/checkout for guests.
 */
export default function Cart() {
  const items = useGuestCart((s) => s.items);
  const count = useGuestCart(selectGuestCartCount);
  const setQty = useGuestCart((s) => s.setQty);
  const remove = useGuestCart((s) => s.remove);

  return (
    <>
      <section className="hero-wave pb-20 text-center">
        <h1 className="pt-14 text-4xl text-navy-900 md:text-5xl">{t.cart.title}</h1>
      </section>
      <section className="mx-auto max-w-3xl px-4 py-10">
        {items.length === 0 ? (
          <p className="text-muted">{t.cart.empty}</p>
        ) : (
          <>
            <p className="mb-4 text-sm text-muted">{t.cart.items(count)}</p>
            <ul className="divide-y divide-white rounded-card bg-card">
              {items.map((item) => (
                <li key={item.variantId} className="flex items-center gap-3 p-4">
                  <span className="flex-1 truncate font-mono text-sm">{item.variantId}</span>
                  <label className="sr-only" htmlFor={`qty-${item.variantId}`}>
                    Jumlah
                  </label>
                  <input
                    id={`qty-${item.variantId}`}
                    type="number"
                    min={0}
                    max={MAX_QTY_PER_LINE}
                    value={item.qty}
                    onChange={(e) => setQty(item.variantId, Number(e.target.value))}
                    className="h-11 w-20 rounded-lg border border-navy-700/40 bg-white px-2 text-center"
                  />
                  <button
                    type="button"
                    onClick={() => remove(item.variantId)}
                    className="min-h-11 rounded-full px-3 text-sm text-red-700 hover:bg-white"
                  >
                    Hapus
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
          <Link to="/" className="text-sm text-navy-700 underline">
            {t.cart.continue}
          </Link>
          <Link
            to="/masuk?next=/checkout"
            aria-disabled={items.length === 0}
            className="inline-flex min-h-11 items-center rounded-full bg-navy-900 px-6 font-semibold text-white aria-disabled:pointer-events-none aria-disabled:opacity-50"
          >
            {t.cart.loginToCheckout}
          </Link>
        </div>
      </section>
    </>
  );
}
