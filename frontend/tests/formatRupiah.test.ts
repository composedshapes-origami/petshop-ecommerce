import { describe, expect, it } from "vitest";

import { formatRupiah } from "~/lib/formatRupiah";

describe("formatRupiah", () => {
  it.each([
    [0, "Rp 0"],
    [500, "Rp 500"],
    [125000, "Rp 125.000"],
    [1250000, "Rp 1.250.000"],
    [-5000, "-Rp 5.000"],
  ])("%i → %s", (amount, expected) => {
    expect(formatRupiah(amount)).toBe(expected);
  });

  it("rejects non-integer amounts (D16)", () => {
    expect(() => formatRupiah(10.5)).toThrow(TypeError);
  });
});
