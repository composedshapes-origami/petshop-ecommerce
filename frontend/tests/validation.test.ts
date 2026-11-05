import { describe, expect, it } from "vitest";

import {
  EMAIL_PATTERN,
  emailError,
  hasErrors,
  isSafeUrl,
  isValidEmail,
  numberError,
  textError,
  urlError,
} from "~/lib/validation";

describe("isValidEmail (N9)", () => {
  it("uses the exact regex from requirements.md", () => {
    expect(EMAIL_PATTERN.source).toBe(
      "^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\\.[A-Za-z0-9-]+)*\\.[A-Za-z]{2,}$",
    );
  });

  it.each([
    "a@b.co",
    "budi@email.com",
    "first.last+tag@sub.example.co.id",
    "USER_1%x@EXAMPLE.COM",
    "a-b@my-shop.id",
  ])("accepts %s", (email) => {
    expect(isValidEmail(email)).toBe(true);
  });

  it.each([
    "",
    "budi",
    "budi@",
    "@email.com",
    "budi@email",
    "budi@email.c",
    "budi@email.c0m",
    "budi@email..com",
    "budi@.com",
    "budi@email_shop.com",
    "bu di@email.com",
    " budi@email.com",
    "budi@email.com ",
    "budi@@email.com",
  ])("rejects %j", (email) => {
    expect(isValidEmail(email)).toBe(false);
  });
});

describe("emailError", () => {
  it("says a required email is missing", () => {
    expect(emailError("  ", "Email", { required: true })).toBe("Email wajib diisi");
  });

  it("allows an optional email to stay empty", () => {
    expect(emailError("", "Email kontak")).toBeUndefined();
  });

  it("says the format is wrong, naming the field", () => {
    expect(emailError("budi@", "Email kontak")).toBe(
      "Format email kontak salah. Contoh: nama@email.com",
    );
  });

  it("ignores spaces around the address", () => {
    expect(emailError(" budi@email.com ", "Email")).toBeUndefined();
  });
});

describe("textError", () => {
  it("checks required first, on trimmed text", () => {
    expect(textError("   ", "Nama produk", { required: true, min: 3 })).toBe(
      "Nama produk wajib diisi",
    );
  });

  it("skips the other rules when an optional field is empty", () => {
    expect(textError("", "Slug", { min: 3, pattern: /^a$/ })).toBeUndefined();
  });

  it("reports length limits", () => {
    expect(textError("ab", "Kode", { min: 3 })).toBe("Kode minimal 3 karakter");
    expect(textError("abcd", "Kode", { max: 3 })).toBe("Kode maksimal 3 karakter");
  });

  it("uses the given pattern message", () => {
    expect(textError("A B", "Slug", { pattern: /^[a-z]+$/, patternMessage: "Huruf kecil" })).toBe(
      "Huruf kecil",
    );
  });
});

describe("numberError", () => {
  it("treats null as empty", () => {
    expect(numberError(null, "Harga", { required: true })).toBe("Harga wajib diisi");
    expect(numberError(null, "Harga coret", { min: 1 })).toBeUndefined();
  });

  it("allows 0 when the minimum allows it", () => {
    expect(numberError(0, "Harga", { required: true, min: 0 })).toBeUndefined();
  });

  it("reports limits and fractions", () => {
    expect(numberError(0, "Berat", { min: 1 })).toBe("Berat minimal 1");
    expect(numberError(100_001, "Berat", { max: 100_000 })).toBe("Berat maksimal 100.000");
    expect(numberError(1.5, "Stok")).toBe("Stok harus bilangan bulat");
  });
});

describe("isSafeUrl and urlError (D30)", () => {
  it.each(["/belanja", "https://a.id/x", "http://a.id", "mailto:a@b.co", "tel:+62811"])(
    "accepts %s",
    (url) => {
      expect(isSafeUrl(url)).toBe(true);
    },
  );

  it.each(["javascript:alert(1)", "data:text/html,x", "//evil.example", "a.id", "https://a b.id"])(
    "rejects %s",
    (url) => {
      expect(isSafeUrl(url)).toBe(false);
    },
  );

  it("lets an empty link through and names the field otherwise", () => {
    expect(urlError("", "Tautan")).toBeUndefined();
    expect(urlError("javascript:alert(1)", "Tautan")).toBe(
      "Tautan harus diawali /, https://, http://, mailto: atau tel:",
    );
  });
});

describe("hasErrors", () => {
  it("ignores undefined entries", () => {
    expect(hasErrors({ a: undefined })).toBe(false);
    expect(hasErrors({ a: undefined, b: "Salah" })).toBe(true);
  });
});
