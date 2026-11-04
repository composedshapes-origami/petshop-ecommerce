import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

/**
 * Guest cart (R12, D7). Browser-only state: variant ids and quantities, never
 * prices or stock (those always come fresh from the API). On login the items are
 * sent to POST /api/v1/cart/merge and this store is cleared.
 */
export interface GuestCartItem {
  variantId: string;
  qty: number;
}

interface GuestCartState {
  items: GuestCartItem[];
  add: (variantId: string, qty?: number) => void;
  setQty: (variantId: string, qty: number) => void;
  remove: (variantId: string) => void;
  clear: () => void;
}

export const MAX_QTY_PER_LINE = 99;

const clampQty = (qty: number) => Math.min(MAX_QTY_PER_LINE, Math.max(0, Math.floor(qty)));

export const useGuestCart = create<GuestCartState>()(
  persist(
    (set) => ({
      items: [],
      add: (variantId, qty = 1) =>
        set((s) => {
          const existing = s.items.find((i) => i.variantId === variantId);
          if (existing) {
            return {
              items: s.items.map((i) =>
                i.variantId === variantId ? { ...i, qty: clampQty(i.qty + qty) } : i,
              ),
            };
          }
          const next = clampQty(qty);
          return next > 0 ? { items: [...s.items, { variantId, qty: next }] } : s;
        }),
      setQty: (variantId, qty) =>
        set((s) => {
          const next = clampQty(qty);
          return {
            items:
              next === 0
                ? s.items.filter((i) => i.variantId !== variantId)
                : s.items.map((i) => (i.variantId === variantId ? { ...i, qty: next } : i)),
          };
        }),
      remove: (variantId) =>
        set((s) => ({ items: s.items.filter((i) => i.variantId !== variantId) })),
      clear: () => set({ items: [] }),
    }),
    {
      name: "petshop-guest-cart",
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ items: s.items }),
      // SSR renders an empty cart; root.tsx rehydrates after mount so server
      // and client HTML match.
      skipHydration: true,
    },
  ),
);

/** Total units, for the header badge. */
export const selectGuestCartCount = (s: GuestCartState) =>
  s.items.reduce((sum, i) => sum + i.qty, 0);
