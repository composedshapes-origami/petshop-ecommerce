import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "~/api/client";
import { mergeGuestCart } from "~/api/queries/cart";
import {
  addressBody,
  addressErrors,
  emptyAddress,
  normalizePhone,
  voucherMessage,
} from "~/lib/checkoutRules";
import { loadSnap } from "~/lib/snap";
import { t } from "~/i18n/id";
import { useGuestCart } from "~/stores/guestCart";

const filled = {
  ...emptyAddress,
  recipient: "Budi",
  phone: "0812 3456 7890",
  province_id: "6",
  city_id: "152",
  district_id: "2097",
  postal_code: "12810",
  street: "Jl. Tebet Raya 10",
};

describe("address rules (N9, R13)", () => {
  it("normalises phone numbers to +62", () => {
    expect(normalizePhone("0812-3456 7890")).toBe("+6281234567890");
    expect(normalizePhone("6281234567890")).toBe("+6281234567890");
    expect(normalizePhone("+62 812 3456 7890")).toBe("+6281234567890");
  });

  it("names exactly what's missing, keyed by API path", () => {
    const errors = addressErrors(emptyAddress, "address.");
    expect(errors["address.recipient"]).toBe("Nama penerima wajib diisi");
    expect(errors["address.phone"]).toBe("Nomor HP wajib diisi");
    expect(errors["address.province_id"]).toBe("Provinsi wajib diisi");
    expect(errors["address.district_id"]).toBe("Kecamatan wajib diisi");
    expect(errors["address.label"]).toBeUndefined();
  });

  it("checks phone and postal code formats", () => {
    const errors = addressErrors({ ...filled, phone: "+62812", postal_code: "1281" });
    expect(errors.phone).toMatch(/\+62/);
    expect(errors.postal_code).toBe("Kode pos harus 5 angka");
    expect(Object.values(addressErrors(filled)).filter(Boolean)).toEqual([]);
  });

  it("sends trimmed values and a normalised phone", () => {
    expect(addressBody({ ...filled, recipient: "  Budi " })).toMatchObject({
      recipient: "Budi",
      phone: "+6281234567890",
    });
  });

  it("maps voucher codes to Indonesian messages", () => {
    expect(voucherMessage("VOUCHER_EXPIRED")).toBe("Voucher ini sudah berakhir.");
    expect(voucherMessage("SOMETHING_NEW")).toBe("Voucher tidak bisa dipakai.");
    expect(voucherMessage(null)).toBeUndefined();
  });
});

describe("guest cart merge after login (R12, D7)", () => {
  beforeEach(() => {
    localStorage.clear();
    useGuestCart.getState().clear();
  });
  afterEach(() => vi.restoreAllMocks());

  it("sends the items and clears the guest cart", async () => {
    useGuestCart.getState().add("v1", 2);
    const spy = vi.spyOn(api.cart, "cartMerge").mockResolvedValue({
      cart: { lines: [], item_count: 2, subtotal: 0, weight_grams: 0, ready: true },
      adjustments: [{ variant_id: "v1", name: "A", requested: 2, quantity: 1, reason: "reduced" }],
    });
    const res = await mergeGuestCart();
    expect(spy).toHaveBeenCalledWith({ items: [{ variant_id: "v1", quantity: 2 }] });
    expect(res.ok).toBe(true);
    expect(res.adjustments).toHaveLength(1);
    expect(useGuestCart.getState().items).toEqual([]);
  });

  it("keeps the guest cart when the merge fails, so nothing is lost", async () => {
    useGuestCart.getState().add("v1", 2);
    vi.spyOn(api.cart, "cartMerge").mockRejectedValue(new Error("offline"));
    const res = await mergeGuestCart();
    expect(res.ok).toBe(false);
    expect(useGuestCart.getState().items).toEqual([{ variantId: "v1", qty: 2 }]);
  });

  it("does nothing for an empty guest cart", async () => {
    const spy = vi.spyOn(api.cart, "cartMerge");
    expect((await mergeGuestCart()).ok).toBe(true);
    expect(spy).not.toHaveBeenCalled();
  });
});

describe("snap loader (R15)", () => {
  it("only loads snap.js from Midtrans", async () => {
    await expect(loadSnap("https://evil.example/snap.js", "k")).rejects.toThrow();
    await expect(loadSnap("http://app.midtrans.com/snap/snap.js", "k")).rejects.toThrow();
    expect(document.querySelector("script[data-client-key]")).toBeNull();
  });
});

describe("delivery estimates", () => {
  it("says nothing when the courier gives no estimate", () => {
    expect(t.checkout.etd("")).toBe("");
    expect(t.checkout.etd("0")).toBe("Estimasi hari ini");
    expect(t.checkout.etd("1-2")).toBe("Estimasi 1-2 hari");
  });
});
