import { beforeEach, describe, expect, it } from "vitest";

import { MAX_QTY_PER_LINE, selectGuestCartCount, useGuestCart } from "~/stores/guestCart";

const cart = () => useGuestCart.getState();

describe("guest cart (D7)", () => {
  beforeEach(() => {
    localStorage.clear();
    cart().clear();
  });

  it("adds a new line and increments an existing one", () => {
    cart().add("v1");
    cart().add("v1", 2);
    cart().add("v2");
    expect(cart().items).toEqual([
      { variantId: "v1", qty: 3 },
      { variantId: "v2", qty: 1 },
    ]);
    expect(selectGuestCartCount(cart())).toBe(4);
  });

  it("caps quantity per line", () => {
    cart().add("v1", 500);
    expect(cart().items[0]?.qty).toBe(MAX_QTY_PER_LINE);
  });

  it("removes a line when quantity is set to 0", () => {
    cart().add("v1", 2);
    cart().setQty("v1", 0);
    expect(cart().items).toEqual([]);
  });

  it("ignores adding zero", () => {
    cart().add("v1", 0);
    expect(cart().items).toEqual([]);
  });

  it("persists only items to localStorage, versioned", () => {
    cart().add("v1", 2);
    const saved = JSON.parse(localStorage.getItem("petshop-guest-cart") ?? "{}");
    expect(saved).toEqual({ state: { items: [{ variantId: "v1", qty: 2 }] }, version: 1 });
  });

  it("rehydrates from localStorage", async () => {
    localStorage.setItem(
      "petshop-guest-cart",
      JSON.stringify({ state: { items: [{ variantId: "v9", qty: 4 }] }, version: 1 }),
    );
    await useGuestCart.persist.rehydrate();
    expect(cart().items).toEqual([{ variantId: "v9", qty: 4 }]);
  });
});
