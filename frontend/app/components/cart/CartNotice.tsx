import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";

import { cartKeys, mergeGuestCart, useCartMode } from "~/api/queries/cart";
import { t } from "~/i18n/id";
import { useCartNotice } from "~/stores/cartNotice";
import { useGuestCart } from "~/stores/guestCart";

/**
 * Logged in but guest items still in this browser: the merge after login failed
 * (offline, server asleep). Try again, so nothing is lost (R12).
 */
export function useRetryMerge() {
  const mode = useCartMode();
  const pending = useGuestCart((s) => s.items.length > 0);
  const queryClient = useQueryClient();
  const setNotice = useCartNotice((s) => s.set);
  useEffect(() => {
    if (mode !== "server" || !pending) return;
    let live = true;
    void mergeGuestCart().then((res) => {
      if (!live) return;
      setNotice(res.adjustments, !res.ok);
      void queryClient.invalidateQueries({ queryKey: cartKeys.all });
    });
    return () => {
      live = false;
    };
  }, [mode, pending, queryClient, setNotice]);
}

/** What the post-login merge changed (D7). Shown until dismissed. */
export function CartNotice() {
  const adjustments = useCartNotice((s) => s.adjustments);
  const failed = useCartNotice((s) => s.mergeFailed);
  const clear = useCartNotice((s) => s.clear);
  if (adjustments.length === 0 && !failed) return null;
  const m = t.cart.adjusted;
  return (
    <div
      role="status"
      className="mb-6 rounded-card border border-sun-500 bg-sun-400/20 p-4 text-sm text-ink"
    >
      {failed ? <p>{t.cart.mergeFailed}</p> : <p className="font-semibold">{t.cart.merged}</p>}
      {adjustments.length > 0 ? (
        <ul className="mt-2 list-disc space-y-1 pl-5">
          {adjustments.map((a) => (
            <li key={a.variant_id}>
              {a.reason === "reduced"
                ? m.reduced(a.name, a.quantity)
                : a.reason === "out_of_stock"
                  ? m.out_of_stock(a.name)
                  : m.unavailable(a.name)}
            </li>
          ))}
        </ul>
      ) : null}
      <button
        type="button"
        onClick={clear}
        className="mt-2 min-h-11 font-semibold text-navy-900 underline"
      >
        {t.cart.dismiss}
      </button>
    </div>
  );
}
