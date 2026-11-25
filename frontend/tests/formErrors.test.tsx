import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Field, Input } from "~/components/admin/ui";
import { CodeStep, EmailStep, shopLoginUi } from "~/components/auth/LoginSteps";
import { t } from "~/i18n/id";
import {
  productApi,
  validateBanner,
  validateBrand,
  validateProduct,
  validateRetention,
  validateSettings,
  validateStaff,
  validateVariant,
  validateVoucher,
  type VariantInput,
} from "~/lib/admin/formRules";
import { isFieldError, mapApiErrors, type ApiFieldMap } from "~/lib/apiFieldErrors";
import { DEFAULT_BRAND } from "~/lib/brand";
import { useFormErrors } from "~/lib/useFormErrors";
import { useToasts } from "~/stores/toast";

const { sendCode, verifyCode } = vi.hoisted(() => ({ sendCode: vi.fn(), verifyCode: vi.fn() }));
vi.mock("~/api/queries/auth", () => ({
  useRequestLoginCode: () => ({
    mutate: sendCode,
    reset: vi.fn(),
    isPending: false,
    isError: false,
  }),
  useVerifyLoginCode: () => ({ mutate: verifyCode, isPending: false, isError: false }),
}));

afterEach(() => {
  cleanup();
  sendCode.mockClear();
  verifyCode.mockClear();
  useToasts.setState({ toasts: [] });
});

/** What the generated client throws for a failed request. */
const failure = (status: number, code: string, message: string, details?: unknown) => ({
  status,
  ok: false,
  error: { error: { code, message, details } },
});

const validation = (...errors: { type: string; loc: (string | number)[] }[]) =>
  failure(422, "VALIDATION_ERROR", "Invalid request", { errors });

const map: ApiFieldMap = {
  labels: { name: "Nama produk", "variants.*.sku": "SKU", tags: "Tag", "origin.street": "Alamat" },
  codes: { SLUG_TAKEN: "slug" },
};

describe("mapApiErrors", () => {
  it("translates Pydantic errors and puts them on the right field", () => {
    const { fields, complete } = mapApiErrors(
      validation(
        { type: "string_too_short", loc: ["body", "name"] },
        { type: "missing", loc: ["body", "variants", 1, "sku"] },
        { type: "string_too_long", loc: ["body", "origin", "street"] },
      ),
      map,
    );
    expect(fields).toEqual({
      name: "Nama produk terlalu pendek",
      "variants.1.sku": "SKU wajib diisi",
      "origin.street": "Alamat terlalu panjang",
    });
    expect(complete).toBe(true);
  });

  it("falls back to the nearest mapped parent", () => {
    const { fields } = mapApiErrors(
      validation({ type: "too_long", loc: ["body", "tags", 3] }),
      map,
    );
    expect(fields).toEqual({ tags: "Tag terlalu panjang" });
  });

  it("is incomplete when an error has no field to land on", () => {
    const { fields, complete } = mapApiErrors(
      validation({ type: "value_error", loc: ["body"] }),
      map,
    );
    expect(fields).toEqual({});
    expect(complete).toBe(false);
  });

  it("maps a conflict code to its field with the API's own message", () => {
    expect(mapApiErrors(failure(409, "SLUG_TAKEN", "Slug sudah dipakai."), map)).toEqual({
      fields: { slug: "Slug sudah dipakai." },
      complete: true,
    });
  });

  it("finds the variants behind SKU_TAKEN", () => {
    const variants = [{ sku: "a-1" }, { sku: "B-2" }] as VariantInput[];
    const { fields } = mapApiErrors(
      failure(409, "SKU_TAKEN", "SKU sudah dipakai.", { skus: ["B-2"] }),
      productApi(variants),
    );
    expect(fields).toEqual({ "variants.1.sku": "SKU sudah dipakai." });
  });

  it("leaves other errors alone", () => {
    const err = failure(409, "LAST_VARIANT", "Produk harus punya minimal satu varian.");
    expect(mapApiErrors(err, map)).toEqual({ fields: {}, complete: false });
    expect(isFieldError(err)).toBe(false);
    expect(isFieldError(failure(409, "SLUG_TAKEN", "x"))).toBe(true);
    expect(isFieldError(new Error("network"))).toBe(false);
  });
});

describe("useFormErrors", () => {
  const rules = (name: string) => ({ name: name ? undefined : "Nama wajib diisi" });

  it("shows nothing until a failed submit, and doesn't send", async () => {
    const send = vi.fn();
    const { result } = renderHook(() => useFormErrors(rules(""), { name: "" }, map));
    expect(result.current.of("name")).toBeUndefined();
    await act(() => result.current.submit(send));
    expect(result.current.of("name")).toBe("Nama wajib diisi");
    expect(send).not.toHaveBeenCalled();
  });

  it("clears a client error as soon as the field is fixed", async () => {
    const { result, rerender } = renderHook(
      ({ name }) => useFormErrors(rules(name), { name }, map),
      { initialProps: { name: "" } },
    );
    await act(() => result.current.submit(vi.fn()));
    rerender({ name: "Treats" });
    expect(result.current.of("name")).toBeUndefined();
  });

  it("puts an API error on its field until the form changes, without a toast", async () => {
    const { result, rerender } = renderHook(
      ({ name }) => useFormErrors(rules(name), { name }, map),
      { initialProps: { name: "Treats" } },
    );
    await act(() =>
      result.current.submit(() =>
        Promise.reject(failure(409, "SLUG_TAKEN", "Slug sudah dipakai.")),
      ),
    );
    expect(result.current.of("slug")).toBe("Slug sudah dipakai.");
    expect(useToasts.getState().toasts).toHaveLength(0);
    rerender({ name: "Treats 2" });
    expect(result.current.of("slug")).toBeUndefined();
  });

  it("shows an API error on a field whose client rule passes after a failed submit", async () => {
    const { result, rerender } = renderHook(
      ({ name }) => useFormErrors(rules(name), { name }, map),
      { initialProps: { name: "" } },
    );
    await act(() => result.current.submit(vi.fn()));
    rerender({ name: "Treats" });
    await act(() =>
      result.current.submit(() =>
        Promise.reject(validation({ type: "string_too_short", loc: ["body", "name"] })),
      ),
    );
    expect(result.current.of("name")).toBe("Nama produk terlalu pendek");
  });

  it("toasts a validation error that fits no field, so it isn't lost", async () => {
    const { result } = renderHook(() => useFormErrors({}, {}, map));
    await act(() =>
      result.current.submit(() =>
        Promise.reject(validation({ type: "value_error", loc: ["body"] })),
      ),
    );
    expect(useToasts.getState().toasts).toHaveLength(1);
  });

  it("forgets everything when a modal form closes", async () => {
    const { result, rerender } = renderHook(
      ({ form }: { form: { name: string } | null }) =>
        useFormErrors(form ? rules(form.name) : {}, form, map),
      { initialProps: { form: { name: "" } as { name: string } | null } },
    );
    await act(() => result.current.submit(vi.fn()));
    rerender({ form: null });
    rerender({ form: { name: "" } });
    expect(result.current.of("name")).toBeUndefined();
  });
});

describe("Field (N9)", () => {
  it("puts * right beside the label, and the error directly under the input", () => {
    render(
      <Field label="Nama" required error="Nama produk wajib diisi">
        {(id) => <Input id={id} />}
      </Field>,
    );
    const input = screen.getByRole("textbox");
    const label = document.querySelector("label");
    expect(label?.textContent).toBe("Nama*");
    expect(input.getAttribute("aria-required")).toBe("true");
    expect(input.getAttribute("aria-invalid")).toBe("true");
    const error = input.nextElementSibling;
    expect(error?.textContent).toBe("Nama produk wajib diisi");
    expect(input.getAttribute("aria-describedby")).toBe(error?.id);
  });

  it("marks neither when the field is optional and valid", () => {
    render(<Field label="Merek">{(id) => <Input id={id} />}</Field>);
    const input = screen.getByRole("textbox");
    expect(document.querySelector("label")?.textContent).toBe("Merek");
    expect(input.getAttribute("aria-required")).toBeNull();
    expect(input.getAttribute("aria-invalid")).toBeNull();
  });
});

describe("EmailStep (N9)", () => {
  const setup = () => {
    render(<EmailStep ui={shopLoginUi} lead="" onSent={vi.fn()} />);
    return {
      input: screen.getByRole("textbox"),
      submit: screen.getByRole("button"),
    };
  };

  it("marks the email required and says when it's missing", () => {
    const { submit } = setup();
    expect(document.querySelector("label")?.textContent).toBe("Email*");
    fireEvent.click(submit);
    expect(screen.getByRole("alert").textContent).toBe("Email wajib diisi");
    expect(sendCode).not.toHaveBeenCalled();
  });

  it("checks the format before sending", () => {
    const { input, submit } = setup();
    fireEvent.change(input, { target: { value: "budi@email" } });
    fireEvent.click(submit);
    expect(screen.getByRole("alert").textContent).toBe(
      "Format email salah. Contoh: nama@email.com",
    );
    expect(sendCode).not.toHaveBeenCalled();
  });

  it("sends a valid address, trimmed", () => {
    const { input, submit } = setup();
    fireEvent.change(input, { target: { value: " budi@email.com " } });
    fireEvent.click(submit);
    expect(sendCode.mock.calls[0]?.[0]).toBe("budi@email.com");
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("CodeStep (N9)", () => {
  const setup = () => {
    render(
      <CodeStep
        ui={shopLoginUi}
        email="budi@email.com"
        resendAt={0}
        onResent={vi.fn()}
        onChangeEmail={vi.fn()}
        onVerified={vi.fn()}
      />,
    );
    return {
      input: screen.getByRole("textbox"),
      submit: screen.getByRole("button", { name: t.auth.verify }),
    };
  };

  it("says when the code is missing or too short, and doesn't send", () => {
    const { input, submit } = setup();
    expect(document.querySelector("label")?.textContent).toBe("Kode 6 angka*");
    fireEvent.click(submit);
    expect(screen.getByRole("alert").textContent).toBe("Kode 6 angka wajib diisi");
    fireEvent.change(input, { target: { value: "123" } });
    expect(screen.getByRole("alert").textContent).toBe("Kode harus 6 angka");
    expect(verifyCode).not.toHaveBeenCalled();
  });

  it("still sends as soon as all 6 digits are in", () => {
    const { input } = setup();
    fireEvent.change(input, { target: { value: "123456" } });
    expect(verifyCode.mock.calls[0]?.[0]).toEqual({ email: "budi@email.com", code: "123456" });
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("form rules", () => {
  const variant: VariantInput = {
    sku: "A-1",
    name: "Default",
    price: 10_000,
    weight_grams: 100,
    stock: 0,
    low_stock_threshold: 5,
  };
  const product = {
    name: "Treats",
    slug: "",
    short_description: "",
    brand: "",
    tags: "",
    seo_title: "",
    meta_description: "",
    warranty_months: 0,
  };
  const only = (errors: Record<string, string | undefined>) =>
    Object.fromEntries(Object.entries(errors).filter(([, v]) => v));

  it("names the product in its required message", () => {
    expect(only(validateProduct({ ...product, name: " " }))).toEqual({
      name: "Nama produk wajib diisi",
    });
  });

  it("keeps a warranty in whole months, and data retention at least that long (R25)", () => {
    expect(only(validateProduct({ ...product, warranty_months: 601 }))).toEqual({
      warranty_months: "Garansi maksimal 600",
    });
    expect(only(validateRetention({ years: 2 }, 3))).toEqual({
      years: "Masa simpan data minimal 3 tahun, karena ada produk dengan garansi selama itu",
    });
    expect(only(validateRetention({ years: null }, 1))).toEqual({
      years: "Masa simpan data wajib diisi",
    });
  });

  it("asks for a price that was never typed, but allows a typed 0", () => {
    expect(only(validateVariant({ ...variant, price: null }))).toEqual({
      price: "Harga wajib diisi",
    });
    expect(only(validateVariant({ ...variant, price: 0 }))).toEqual({});
  });

  it("keeps the compare-at price above the price, like the backend", () => {
    expect(only(validateVariant({ ...variant, compare_at_price: 10_000 }))).toEqual({
      compare_at_price: "Harga coret harus lebih tinggi dari harga",
    });
  });

  it("indexes new variants and spots a repeated SKU", () => {
    const errors = only(validateProduct(product, [variant, { ...variant, sku: "a-1" }]));
    expect(errors).toEqual({ "variants.1.sku": "SKU ini sudah dipakai varian lain di produk ini" });
  });

  it("applies the voucher rules per type", () => {
    const base = {
      code: "HEMAT10",
      name: "Hemat",
      type: "percentage",
      value: 10,
      max_discount: 25_000,
      starts_at: "",
      ends_at: "",
    };
    expect(only(validateVoucher(base))).toEqual({});
    expect(only(validateVoucher({ ...base, value: 101 }))).toEqual({
      value: "Persen maksimal 100",
    });
    expect(only(validateVoucher({ ...base, max_discount: null }))).toEqual({
      max_discount: "Potongan maksimal wajib diisi",
    });
    expect(only(validateVoucher({ ...base, type: "fixed", value: 0, max_discount: null }))).toEqual(
      {
        value: "Potongan minimal 1",
      },
    );
    expect(
      only(
        validateVoucher({
          ...base,
          starts_at: "2026-11-10T10:00",
          ends_at: "2026-11-10T09:00",
        }),
      ),
    ).toEqual({ ends_at: "Waktu berakhir harus setelah waktu mulai" });
  });

  it("checks a new staff email with the N9 regex, and leaves an existing one alone", () => {
    const staff = { id: null, email: "budi@email", name: "Budi", role_ids: ["r"] };
    expect(only(validateStaff(staff, false))).toEqual({
      email: "Format email salah. Contoh: nama@email.com",
    });
    expect(only(validateStaff({ ...staff, id: "u" }, false))).toEqual({});
    expect(only(validateStaff({ ...staff, id: "u", role_ids: [] }, false))).toEqual({
      role_ids: "Pilih minimal satu peran",
    });
    expect(only(validateStaff({ ...staff, id: "u", role_ids: [] }, true))).toEqual({});
  });

  it("requires the banner image and a safe link", () => {
    const banner = {
      title: "Promo",
      subtitle: "",
      cta_label: "",
      link_url: "javascript:alert(1)",
      position: 0,
      starts_at: "",
      ends_at: "",
      image: [],
    };
    expect(only(validateBanner(banner))).toEqual({
      link_url: "Tautan harus diawali /, https://, http://, mailto: atau tel:",
      image_id: "Gambar banner wajib diunggah",
    });
  });

  it("caps the Beranda hero alt text at 200 characters", () => {
    expect(only(validateSettings({ home_hero_alt: "a".repeat(200) }))).toEqual({});
    expect(Object.keys(only(validateSettings({ home_hero_alt: "a".repeat(201) })))).toEqual([
      "home_hero_alt",
    ]);
  });

  it("uses the backend's patterns for store settings and allows them empty", () => {
    expect(only(validateSettings({}))).toEqual({});
    expect(
      only(
        validateSettings({
          contact_email: "halo@toko",
          phone: "0812",
          whatsapp: "0812",
          origin: { postal_code: "123" },
          social: { instagram: "instagram.com/x" },
          ga4_measurement_id: "ABC",
          meta_pixel_id: "1",
        }),
      ),
    ).toEqual({
      contact_email: "Format email kontak salah. Contoh: nama@email.com",
      phone: "Telepon harus diawali +62 lalu 8–13 angka. Contoh: +6281234567890",
      whatsapp: "WhatsApp harus diawali 62 lalu 8–13 angka, tanpa +. Contoh: 6281234567890",
      "origin.postal_code": "Kode pos harus 5 angka",
      "social.instagram": "Instagram harus diawali /, https://, http://, mailto: atau tel:",
      ga4_measurement_id:
        "GA4 Measurement ID harus diawali G- lalu 4–20 huruf besar atau angka. Contoh: G-ABC123",
      meta_pixel_id: "Meta Pixel ID harus 10–20 angka",
    });
  });

  it("blocks a brand with an empty name or a half-typed colour", () => {
    expect(only(validateBrand({ ...DEFAULT_BRAND, store_name: "" }, {}))).toEqual({
      store_name: "Nama toko wajib diisi",
    });
    expect(only(validateBrand(DEFAULT_BRAND, { navy_900: "#12" }))).toEqual({
      "colors.navy_900": "Gunakan format #rrggbb",
    });
  });
});
