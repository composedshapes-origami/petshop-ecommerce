import { describe, expect, it } from "vitest";

import { pageWindow, parseShopParams, withParams } from "~/lib/shopParams";

describe("parseShopParams", () => {
  it("defaults", () => {
    expect(parseShopParams(new URLSearchParams())).toEqual({
      page: 1,
      page_size: 12,
      sort: "newest",
    });
  });
  it("reads every filter", () => {
    const q = parseShopParams(
      new URLSearchParams(
        "hal=3&sort=price_asc&jenis=cat&q=ayam&kategori=treats&merek=Meowy&min=1000&max=5000&stok=1&diskon=1",
      ),
    );
    expect(q).toMatchObject({
      page: 3,
      sort: "price_asc",
      pet_type: "cat",
      q: "ayam",
      category: "treats",
      brand: "Meowy",
      min_price: 1000,
      max_price: 5000,
      in_stock: true,
      on_sale: true,
    });
  });
  it("ignores junk instead of sending it to the API", () => {
    const q = parseShopParams(new URLSearchParams("hal=-2&sort=hack&jenis=bird&min=abc&max=1e9"));
    expect(q).toEqual({ page: 1, page_size: 12, sort: "newest" });
  });
  it("a category page can't be switched to the other pet", () => {
    expect(parseShopParams(new URLSearchParams("jenis=cat"), "dog").pet_type).toBe("dog");
  });
});

describe("withParams", () => {
  it("resets the page when a filter changes and drops defaults", () => {
    const next = withParams(new URLSearchParams("hal=4&stok=1"), { stok: false, sort: "newest" });
    expect(next.toString()).toBe("");
  });
  it("can keep the page for paging itself", () => {
    expect(withParams(new URLSearchParams("q=a"), { hal: 2 }, true).toString()).toBe("q=a&hal=2");
    expect(withParams(new URLSearchParams("q=a&hal=2"), { hal: 1 }, true).toString()).toBe("q=a");
  });
});

describe("pageWindow", () => {
  it("shows gaps", () => {
    expect(pageWindow(6, 20)).toEqual([1, "gap", 5, 6, 7, "gap", 20]);
    expect(pageWindow(1, 3)).toEqual([1, 2, 3]);
    expect(pageWindow(1, 1)).toEqual([1]);
  });
});
