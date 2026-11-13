import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { useGuestCart, selectGuestCartCount, type GuestCartItem } from "~/stores/guestCart";
import { useSession } from "~/stores/session";

import { api } from "../client";
import type { CartAdjustment, CartRead } from "../generated/api";

/**
 * One cart API for every page (R8, R12, D7):
 * - guests: the Zustand store holds `{variantId, qty}`; names, prices and stock come
 *   from POST /cart/preview, never from the store.
 * - logged in: the server cart, read and changed through React Query.
 */
export const cartKeys = {
  all: ["cart"] as const,
  server: () => [...cartKeys.all, "server"] as const,
  preview: (items: GuestCartItem[]) => [...cartKeys.all, "preview", items] as const,
};

const toApi = (items: GuestCartItem[]) => ({
  items: items.map((i) => ({ variant_id: i.variantId, quantity: i.qty })),
});

export type CartMode = "loading" | "guest" | "server";

export function useCartMode(): CartMode {
  const status = useSession((s) => s.status);
  return status === "unknown" ? "loading" : status === "authenticated" ? "server" : "guest";
}

export function useCart() {
  const mode = useCartMode();
  const items = useGuestCart((s) => s.items);
  const server = useQuery({
    queryKey: cartKeys.server(),
    queryFn: () => api.cart.cartGet(),
    enabled: mode === "server",
  });
  const preview = useQuery({
    queryKey: cartKeys.preview(items),
    queryFn: () => api.cart.cartPreview(toApi(items)),
    enabled: mode === "guest" && items.length > 0,
    placeholderData: keepPreviousData,
  });
  if (mode === "server") return { mode, query: server, empty: server.data?.lines.length === 0 };
  if (mode === "guest") return { mode, query: preview, empty: items.length === 0 };
  return { mode, query: server, empty: false };
}

/** Units in the cart, for the header badge. */
export function useCartCount(): number {
  const mode = useCartMode();
  const guest = useGuestCart(selectGuestCartCount);
  const server = useQuery({
    queryKey: cartKeys.server(),
    queryFn: () => api.cart.cartGet(),
    enabled: mode === "server",
    staleTime: 30_000,
  });
  if (mode === "server") return server.data?.item_count ?? 0;
  return mode === "guest" ? guest : 0;
}

/** Add, set and remove, wherever the cart lives. Server writes return the new cart. */
export function useCartActions() {
  const mode = useCartMode();
  const queryClient = useQueryClient();
  const guest = useGuestCart.getState;
  const put = (cart: CartRead) => queryClient.setQueryData(cartKeys.server(), cart);

  const add = useMutation({
    mutationFn: async ({ variantId, qty }: { variantId: string; qty: number }) => {
      if (mode === "server") put(await api.cart.cartAdd({ variant_id: variantId, quantity: qty }));
      else guest().add(variantId, qty);
    },
  });
  const setQty = useMutation({
    mutationFn: async ({ variantId, qty }: { variantId: string; qty: number }) => {
      if (mode === "server") {
        put(await api.cart.cartSetQuantity({ variantId }, { quantity: qty }));
      } else guest().setQty(variantId, qty);
    },
  });
  const remove = useMutation({
    mutationFn: async (variantId: string) => {
      if (mode === "server") put(await api.cart.cartRemove({ variantId }));
      else guest().remove(variantId);
    },
  });
  return { mode, add, setQty, remove };
}

/**
 * After the login code is verified (R12, D7): send the guest cart to the server, then
 * clear it. On failure the guest cart is kept, so nothing is lost, and it's tried again
 * next time the cart page opens.
 */
export async function mergeGuestCart(): Promise<{ ok: boolean; adjustments: CartAdjustment[] }> {
  const { items, clear } = useGuestCart.getState();
  if (items.length === 0) return { ok: true, adjustments: [] };
  try {
    const res = await api.cart.cartMerge(toApi(items));
    clear();
    return { ok: true, adjustments: res.adjustments };
  } catch {
    return { ok: false, adjustments: [] };
  }
}
