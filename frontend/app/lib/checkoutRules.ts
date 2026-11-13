/** Checkout form rules (N9), mirroring the API's AddressIn and CheckoutIn (D35). */
import type { ApiFieldMap } from "~/lib/apiFieldErrors";
import { textError, type FieldErrors } from "~/lib/validation";
import { t } from "~/i18n/id";

const a = t.address;

export interface AddressForm {
  label: string;
  recipient: string;
  phone: string;
  province_id: string;
  city_id: string;
  district_id: string;
  postal_code: string;
  street: string;
  notes: string;
}

export const emptyAddress: AddressForm = {
  label: "",
  recipient: "",
  phone: "+62",
  province_id: "",
  city_id: "",
  district_id: "",
  postal_code: "",
  street: "",
  notes: "",
};

export const PHONE_PATTERN = /^\+62\d{8,13}$/;
export const POSTAL_PATTERN = /^\d{5}$/;

/** "0812-3456 7890" or "62812…" → "+62812…", so people can type it their way. */
export function normalizePhone(value: string): string {
  const digits = value.replace(/[^\d+]/g, "");
  if (digits.startsWith("+62")) return digits;
  if (digits.startsWith("62")) return `+${digits}`;
  if (digits.startsWith("0")) return `+62${digits.slice(1)}`;
  return digits;
}

function pick(value: string, label: string): string | undefined {
  return value ? undefined : t.validation.required(label);
}

/** Keys are API field paths, under `prefix` (`address.` in the checkout body). */
export function addressErrors(f: AddressForm, prefix = ""): FieldErrors {
  const phone = normalizePhone(f.phone);
  return {
    [`${prefix}recipient`]: textError(f.recipient, a.recipient, {
      required: true,
      min: 2,
      max: 120,
    }),
    [`${prefix}phone`]:
      phone === "+62" || phone === ""
        ? t.validation.required(a.phone)
        : PHONE_PATTERN.test(phone)
          ? undefined
          : a.phoneFormat,
    [`${prefix}province_id`]: pick(f.province_id, a.province),
    [`${prefix}city_id`]: pick(f.city_id, a.city),
    [`${prefix}district_id`]: pick(f.district_id, a.district),
    [`${prefix}postal_code`]: textError(f.postal_code, a.postalCode, {
      required: true,
      pattern: POSTAL_PATTERN,
      patternMessage: a.postalFormat,
    }),
    [`${prefix}street`]: textError(f.street, a.street, { required: true, min: 5, max: 300 }),
    [`${prefix}label`]: textError(f.label, a.label, { max: 40 }),
    [`${prefix}notes`]: textError(f.notes, a.notes, { max: 200 }),
  };
}

/** What the API gets: trimmed, phone normalised. */
export function addressBody(f: AddressForm) {
  return {
    label: f.label.trim(),
    recipient: f.recipient.trim(),
    phone: normalizePhone(f.phone),
    province_id: f.province_id,
    city_id: f.city_id,
    district_id: f.district_id,
    postal_code: f.postal_code.trim(),
    street: f.street.trim(),
    notes: f.notes.trim(),
  };
}

const ADDRESS_LABELS: Record<string, string> = {
  recipient: a.recipient,
  phone: a.phone,
  province_id: a.province,
  city_id: a.city,
  district_id: a.district,
  postal_code: a.postalCode,
  street: a.street,
  label: a.label,
  notes: a.notes,
};

/** API errors of POST /checkout onto their fields. */
export const checkoutApiFields: ApiFieldMap = {
  labels: {
    ...Object.fromEntries(Object.entries(ADDRESS_LABELS).map(([k, v]) => [`address.${k}`, v])),
    note: t.checkout.note,
    voucher_code: t.checkout.voucher,
  },
  codes: {
    VOUCHER_NOT_FOUND: "voucher_code",
    VOUCHER_INACTIVE: "voucher_code",
    VOUCHER_NOT_STARTED: "voucher_code",
    VOUCHER_EXPIRED: "voucher_code",
    VOUCHER_USED_UP: "voucher_code",
    VOUCHER_LIMIT_REACHED: "voucher_code",
    VOUCHER_FIRST_ORDER_ONLY: "voucher_code",
    VOUCHER_MIN_SUBTOTAL: "voucher_code",
    VOUCHER_NOT_APPLICABLE: "voucher_code",
    SHIPPING_OPTION_UNAVAILABLE: "shipping",
  },
};

/** Voucher error code → the message under the voucher field. */
export function voucherMessage(code: string | null | undefined): string | undefined {
  if (!code) return undefined;
  const messages = t.checkout.voucherErrors;
  return code in messages ? messages[code as keyof typeof messages] : messages.generic;
}
