import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { useGuestWishlist } from "~/stores/guestWishlist";
import { useSession } from "~/stores/session";

import { api } from "../client";
import type { ShopProductCard, WishlistRead } from "../generated/api";

export const wishlistKeys = {
  all: ["wishlist"] as const,
  ids: () => [...wishlistKeys.all, "ids"] as const,
  cards: (ids: string[]) => [...wishlistKeys.all, "cards", ids.join(",")] as const,
};

/**
 * One wishlist for the UI (P16, R7): the server's for a logged-in customer, the browser's for
 * a guest. Hearts and the header count both read from here.
 */
export function useWishlist() {
  const loggedIn = useSession((s) => s.status === "authenticated");
  const queryClient = useQueryClient();
  const guestIds = useGuestWishlist((s) => s.ids);
  const guestToggle = useGuestWishlist((s) => s.toggle);

  const server = useQuery({
    queryKey: wishlistKeys.ids(),
    queryFn: () => api.wishlist.wishlistListWishlist(),
    enabled: loggedIn,
    staleTime: 30_000,
  });
  const ids = loggedIn ? (server.data?.product_ids ?? []) : guestIds;

  const change = useMutation({
    mutationFn: ({ id, save }: { id: string; save: boolean }) =>
      save
        ? api.wishlist.wishlistAddItem({ productId: id })
        : api.wishlist.wishlistRemoveItem({ productId: id }),
    // Show the change at once; put it back if the server says no.
    onMutate: async ({ id, save }) => {
      await queryClient.cancelQueries({ queryKey: wishlistKeys.ids() });
      const before = queryClient.getQueryData<WishlistRead>(wishlistKeys.ids());
      queryClient.setQueryData<WishlistRead>(wishlistKeys.ids(), {
        product_ids: save
          ? [id, ...(before?.product_ids ?? []).filter((i) => i !== id)]
          : (before?.product_ids ?? []).filter((i) => i !== id),
      });
      return { before };
    },
    onError: (_err, _vars, ctx) => {
      if (ctx?.before) queryClient.setQueryData(wishlistKeys.ids(), ctx.before);
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: wishlistKeys.ids() }),
  });

  return {
    ids,
    count: ids.length,
    has: (id: string) => ids.includes(id),
    toggle: (id: string) => {
      if (!loggedIn) return guestToggle(id);
      change.mutate({ id, save: !ids.includes(id) });
    },
  };
}

/** Cards for the wishlist page, fetched in chunks of 60 (the endpoint's limit). */
export function useWishlistCards(ids: string[]) {
  return useQuery({
    queryKey: wishlistKeys.cards(ids),
    queryFn: async (): Promise<ShopProductCard[]> => {
      const chunks: string[][] = [];
      for (let i = 0; i < ids.length; i += 60) chunks.push(ids.slice(i, i + 60));
      const parts = await Promise.all(
        chunks.map((chunk) => api.catalog.catalogListProductsByIds({ ids: chunk })),
      );
      return parts.flat();
    },
    enabled: ids.length > 0,
    placeholderData: keepPreviousData,
  });
}

/**
 * After the login code is verified (R7): the guest's saved products go into the account, then
 * the browser copy is cleared. On failure it's kept, so nothing is lost.
 */
export async function mergeGuestWishlist(): Promise<void> {
  const { ids, clear } = useGuestWishlist.getState();
  if (ids.length === 0) return;
  try {
    await api.wishlist.wishlistMerge({ product_ids: ids });
    clear();
  } catch {
    // Kept in the browser; the next login tries again.
  }
}
