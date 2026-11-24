import { beforeEach, describe, expect, it, vi } from "vitest";

const merge = vi.hoisted(() => vi.fn());
vi.mock("~/api/client", () => ({ api: { wishlist: { wishlistMerge: merge } } }));

import { mergeGuestWishlist } from "~/api/queries/wishlist";
import { useGuestWishlist } from "~/stores/guestWishlist";

beforeEach(() => {
  merge.mockReset();
  useGuestWishlist.setState({ ids: [] });
});

describe("mergeGuestWishlist (R7)", () => {
  it("does nothing for an empty guest wishlist", async () => {
    await mergeGuestWishlist();
    expect(merge).not.toHaveBeenCalled();
  });

  it("sends the saved ids, then clears the browser copy", async () => {
    useGuestWishlist.setState({ ids: ["a", "b"] });
    merge.mockResolvedValue({ product_ids: ["a", "b"] });
    await mergeGuestWishlist();
    expect(merge).toHaveBeenCalledWith({ product_ids: ["a", "b"] });
    expect(useGuestWishlist.getState().ids).toEqual([]);
  });

  it("keeps the browser copy when the server fails, so nothing is lost", async () => {
    useGuestWishlist.setState({ ids: ["a"] });
    merge.mockRejectedValue(new Error("offline"));
    await mergeGuestWishlist();
    expect(useGuestWishlist.getState().ids).toEqual(["a"]);
  });
});

describe("guest wishlist store", () => {
  it("toggles, newest first, and never duplicates", () => {
    const { toggle } = useGuestWishlist.getState();
    toggle("a");
    toggle("b");
    expect(useGuestWishlist.getState().ids).toEqual(["b", "a"]);
    toggle("a");
    expect(useGuestWishlist.getState().ids).toEqual(["b"]);
  });
});
