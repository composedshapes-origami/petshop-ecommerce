import { describe, expect, it } from "vitest";

import { safeNext } from "~/lib/safeNext";

describe("safeNext (no open redirects)", () => {
  it.each([
    ["/checkout", "/checkout"],
    ["/produk/snack?varian=1", "/produk/snack?varian=1"],
    [null, "/akun"],
    ["", "/akun"],
    ["https://evil.example", "/akun"],
    ["//evil.example", "/akun"],
    ["/\\evil.example", "/akun"],
    ["javascript:alert(1)", "/akun"],
    ["/masuk?next=/x", "/akun"],
    ["/ok\nSet-Cookie: x", "/akun"],
  ])("%s → %s", (input, expected) => {
    expect(safeNext(input)).toBe(expected);
  });

  it("never returns to the admin login page", () => {
    expect(safeNext("/admin/masuk?next=/admin", "/admin")).toBe("/admin");
    expect(safeNext("/admin/orders?status=paid", "/admin")).toBe("/admin/orders?status=paid");
  });
});
