import { describe, expect, it } from "vitest";

import { validateFeeSet, type FeeSetInput } from "~/lib/admin/formRules";
import { bpToPercent, fmtPercentBp, isPlatform, percentToBp } from "~/lib/admin/marketplace";

describe("marketplace percentages (R23)", () => {
  it("turns typed percentages into basis points and back", () => {
    expect(percentToBp("9,5")).toBe(950);
    expect(percentToBp("9.5")).toBe(950);
    expect(percentToBp("6,25")).toBe(625);
    expect(percentToBp("")).toBe(0);
    expect(percentToBp("1,234")).toBeNull();
    expect(percentToBp("abc")).toBeNull();
    expect(bpToPercent(2150)).toBe("21,5");
    expect(fmtPercentBp(1531)).toBe("15,31%");
    expect(fmtPercentBp(null)).toBe("–");
  });

  it("knows the five platforms", () => {
    expect(isPlatform("shopee")).toBe(true);
    expect(isPlatform("amazon")).toBe(false);
  });
});

describe("fee set form (N9)", () => {
  const line = {
    fee_group: "platform",
    label: "Biaya Administrasi",
    fixed_amount: 0,
    percent: "9,5",
    cap: null,
  };
  const base: FeeSetInput = {
    platform: "shopee",
    name: "Shopee Star",
    seller_program: "",
    effective_from: "2026-11-01",
    rounding_step: 0,
    notes: "",
    lines: [line],
  };
  const only = (e: Record<string, string | undefined>) =>
    Object.fromEntries(Object.entries(e).filter(([, v]) => v));

  it("accepts the Shopee example and names what is missing", () => {
    expect(only(validateFeeSet(base))).toEqual({});
    expect(only(validateFeeSet({ ...base, name: "", lines: [] }))).toEqual({
      name: "Nama tarif wajib diisi",
      lines: "Tambahkan minimal satu baris biaya",
    });
  });

  it("refuses a bad percentage per line and a total of 100% or more", () => {
    expect(only(validateFeeSet({ ...base, lines: [{ ...line, percent: "9,555" }] }))).toEqual({
      "lines.0.percent_bp":
        "Persentase harus angka 0–99,99 dengan paling banyak 2 desimal. Contoh: 9,5",
    });
    expect(
      only(
        validateFeeSet({
          ...base,
          lines: [
            { ...line, percent: "60" },
            { ...line, percent: "40" },
          ],
        }),
      ),
    ).toEqual({ lines: "Total persentase semua baris harus di bawah 100%" });
  });
});
