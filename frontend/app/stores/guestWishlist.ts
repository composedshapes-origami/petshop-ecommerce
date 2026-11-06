import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

/**
 * Guest wishlist (R7): product ids kept in the browser. After login they merge into
 * the server wishlist and this store is cleared. Never holds product data.
 */
interface GuestWishlistState {
  ids: string[];
  toggle: (productId: string) => void;
  remove: (productId: string) => void;
  clear: () => void;
}

export const MAX_WISHLIST = 200;

export const useGuestWishlist = create<GuestWishlistState>()(
  persist(
    (set) => ({
      ids: [],
      toggle: (productId) =>
        set((s) =>
          s.ids.includes(productId)
            ? { ids: s.ids.filter((i) => i !== productId) }
            : { ids: [productId, ...s.ids].slice(0, MAX_WISHLIST) },
        ),
      remove: (productId) => set((s) => ({ ids: s.ids.filter((i) => i !== productId) })),
      clear: () => set({ ids: [] }),
    }),
    {
      name: "petshop-guest-wishlist",
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ ids: s.ids }),
      skipHydration: true, // rehydrated in root.tsx after mount, like the cart
    },
  ),
);
