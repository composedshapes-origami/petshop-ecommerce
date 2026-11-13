import { create } from "zustand";

import type { CartAdjustment } from "~/api/generated/api";

/**
 * What the post-login cart merge changed (D7), shown once on the cart and checkout
 * pages. UI state only, not persisted (D4).
 */
interface CartNoticeState {
  adjustments: CartAdjustment[];
  mergeFailed: boolean;
  set: (adjustments: CartAdjustment[], mergeFailed: boolean) => void;
  clear: () => void;
}

export const useCartNotice = create<CartNoticeState>()((set) => ({
  adjustments: [],
  mergeFailed: false,
  set: (adjustments, mergeFailed) => set({ adjustments, mergeFailed }),
  clear: () => set({ adjustments: [], mergeFailed: false }),
}));
