/**
 * The client-side rules of every admin form (N9). They mirror the backend's Pydantic schemas, which
 * stay the real check. Each form has a `validate…` function and an `…Api` map, and error keys are
 * the API's field paths, so both sides put their errors on the same field.
 */
import type { StoreSettingsData, VariantCreate } from "~/api/generated/api";
import { ta } from "~/i18n/admin";
import { t } from "~/i18n/id";
import { COLOR_KEYS, isHex, type Brand, type ColorKey } from "~/lib/brand";
import { percentToBp } from "~/lib/admin/marketplace";

import type { ApiFieldMap } from "../apiFieldErrors";
import { emailError, numberError, textError, urlError, type FieldErrors } from "../validation";

const f = ta.fields;
const r = ta.rules;

const MAX_RUPIAH = 1_000_000_000;
const SLUG = /^[a-z0-9]+(-[a-z0-9]+)*$/;
const SKU = /^[A-Za-z0-9._-]+$/;
const VOUCHER_CODE = /^[A-Za-z0-9_-]+$/;
const RESI = /^[A-Za-z0-9-]+$/;

const slugError = (value: string | null | undefined, required = false) =>
  textError(value, f.slug, { required, max: 120, pattern: SLUG, patternMessage: r.slug });

function tagsError(value: string): string | undefined {
  const tags = value
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean);
  if (tags.length > 20) return r.tagsTooMany;
  return tags.some((tag) => tag.length > 40) ? r.tagTooLong : undefined;
}

/** `datetime-local` values sort as text, so plain comparison is right. */
const endError = (start: string, end: string) =>
  start && end && end <= start ? r.endAfterStart : undefined;

// ---------------------------------------------------------------- products

/** A variant being typed: the price stays empty until someone fills it in. */
export type VariantInput = Omit<VariantCreate, "price"> & { price: number | null };

export function validateVariant(v: VariantInput, prefix = ""): FieldErrors {
  const price = numberError(v.price, f.price, { required: true, min: 0, max: MAX_RUPIAH });
  const compare = numberError(v.compare_at_price, f.compareAtPrice, { min: 0, max: MAX_RUPIAH });
  return {
    [`${prefix}sku`]: textError(v.sku, f.sku, {
      required: true,
      max: 64,
      pattern: SKU,
      patternMessage: r.sku,
    }),
    [`${prefix}name`]: textError(v.name, f.variantName, { required: true, max: 80 }),
    [`${prefix}price`]: price,
    [`${prefix}compare_at_price`]:
      compare ??
      (v.compare_at_price != null && v.price != null && v.compare_at_price <= v.price
        ? r.compareAbovePrice
        : undefined),
    [`${prefix}cost_price`]: numberError(v.cost_price, f.costPrice, { min: 0, max: MAX_RUPIAH }),
    [`${prefix}weight_grams`]: numberError(v.weight_grams, f.weight, {
      required: true,
      min: 1,
      max: 100_000,
    }),
    [`${prefix}stock`]: numberError(v.stock, f.openingStock, { min: 0, max: 1_000_000 }),
    [`${prefix}low_stock_threshold`]: numberError(v.low_stock_threshold, f.lowStock, {
      min: 0,
      max: 100_000,
    }),
  };
}

const variantLabels = (prefix: string): Record<string, string> => ({
  [`${prefix}sku`]: f.sku,
  [`${prefix}name`]: f.variantName,
  [`${prefix}price`]: f.price,
  [`${prefix}compare_at_price`]: f.compareAtPrice,
  [`${prefix}cost_price`]: f.costPrice,
  [`${prefix}weight_grams`]: f.weight,
  [`${prefix}stock`]: f.openingStock,
  [`${prefix}low_stock_threshold`]: f.lowStock,
});

export const variantApi: ApiFieldMap = {
  labels: variantLabels(""),
  codes: { SKU_TAKEN: "sku" },
};

interface ProductInput {
  name: string;
  warranty_months: number;
  slug: string;
  short_description: string;
  brand: string;
  tags: string;
  seo_title: string;
  meta_description: string;
}

/** `variants` is only passed for a new product; an existing one edits them in their own dialog. */
export function validateProduct(p: ProductInput, variants: VariantInput[] = []): FieldErrors {
  const errors: FieldErrors = {
    name: textError(p.name, f.productName, { required: true, max: 160 }),
    slug: slugError(p.slug),
    short_description: textError(p.short_description, f.shortDescription, { max: 300 }),
    brand: textError(p.brand, f.brand, { max: 80 }),
    tags: tagsError(p.tags),
    seo_title: textError(p.seo_title, f.seoTitle, { max: 70 }),
    meta_description: textError(p.meta_description, f.metaDescription, { max: 160 }),
    warranty_months: numberError(p.warranty_months, f.warranty, {
      required: true,
      min: 0,
      max: 600,
    }),
  };
  const seen = new Set<string>();
  variants.forEach((v, i) => {
    Object.assign(errors, validateVariant(v, `variants.${i}.`));
    const sku = v.sku.trim().toUpperCase();
    if (sku && seen.has(sku)) errors[`variants.${i}.sku`] ??= r.skuDuplicate;
    seen.add(sku);
  });
  return errors;
}

const SKU_KEYS = (variants: VariantInput[], details: Record<string, unknown>) => {
  const taken = Array.isArray(details.skus) ? (details.skus as string[]) : [];
  return variants.flatMap((v, i) =>
    taken.includes(v.sku.trim().toUpperCase()) ? [`variants.${i}.sku`] : [],
  );
};

export const productApi = (variants: VariantInput[]): ApiFieldMap => ({
  labels: {
    name: f.productName,
    slug: f.slug,
    short_description: f.shortDescription,
    description: f.description,
    brand: f.brand,
    category_id: f.category,
    pet_type: f.petType,
    tags: f.tags,
    seo_title: f.seoTitle,
    meta_description: f.metaDescription,
    warranty_months: f.warranty,
    ...variantLabels("variants.*."),
  },
  codes: {
    SLUG_TAKEN: "slug",
    WARRANTY_EXCEEDS_RETENTION: "warranty_months",
    SKU_TAKEN: (details) => SKU_KEYS(variants, details),
  },
});

export function validateCategory(c: {
  name: string;
  slug: string;
  position: number;
  seo_title: string;
  meta_description: string;
}): FieldErrors {
  return {
    name: textError(c.name, f.categoryName, { required: true, max: 80 }),
    slug: slugError(c.slug),
    position: numberError(c.position, f.position),
    seo_title: textError(c.seo_title, f.seoTitle, { max: 70 }),
    meta_description: textError(c.meta_description, f.metaDescription, { max: 160 }),
  };
}

export const categoryApi: ApiFieldMap = {
  labels: {
    name: f.categoryName,
    slug: f.slug,
    parent_id: f.parent,
    pet_type: f.petType,
    position: f.position,
    seo_title: f.seoTitle,
    meta_description: f.metaDescription,
  },
  codes: { SLUG_TAKEN: "slug", INVALID_PARENT: "parent_id", CATEGORY_TOO_DEEP: "parent_id" },
};

export function validateStock(
  mode: "set" | "restock",
  stock: { qty: number; threshold: number; note: string },
): FieldErrors {
  return mode === "restock"
    ? {
        quantity: numberError(stock.qty, f.restockQty, {
          required: true,
          min: 1,
          max: 1_000_000,
        }),
        note: textError(stock.note, f.note, { max: 300 }),
      }
    : {
        stock: numberError(stock.qty, f.countedStock, { required: true, min: 0, max: 1_000_000 }),
        low_stock_threshold: numberError(stock.threshold, f.lowStock, { min: 0, max: 100_000 }),
        note: textError(stock.note, f.note, { max: 300 }),
      };
}

export const stockApi: ApiFieldMap = {
  labels: {
    quantity: f.restockQty,
    stock: f.countedStock,
    low_stock_threshold: f.lowStock,
    note: f.note,
  },
};

// ---------------------------------------------------------------- sales

export function validateVoucher(v: {
  code: string;
  name: string;
  description?: string | null;
  type: string;
  value?: number | null;
  max_discount?: number | null;
  min_subtotal?: number | null;
  starts_at: string;
  ends_at: string;
  usage_limit?: number | null;
  per_customer_limit?: number | null;
}): FieldErrors {
  return {
    code: textError(v.code, f.voucherCode, {
      required: true,
      min: 3,
      max: 40,
      pattern: VOUCHER_CODE,
      patternMessage: r.voucherCode,
    }),
    name: textError(v.name, f.voucherName, { required: true, max: 120 }),
    description: textError(v.description, f.description, { max: 500 }),
    value:
      v.type === "percentage"
        ? numberError(v.value, f.percent, { required: true, min: 1, max: 100 })
        : v.type === "fixed"
          ? numberError(v.value, f.discount, { required: true, min: 1, max: MAX_RUPIAH })
          : undefined,
    max_discount:
      v.type === "fixed"
        ? undefined
        : numberError(v.max_discount, v.type === "percentage" ? f.maxDiscount : f.maxShipping, {
            required: true,
            min: 0,
            max: MAX_RUPIAH,
          }),
    min_subtotal: numberError(v.min_subtotal, f.minSubtotal, { min: 0, max: MAX_RUPIAH }),
    ends_at: endError(v.starts_at, v.ends_at),
    usage_limit: numberError(v.usage_limit, f.usageLimit, { min: 1 }),
    per_customer_limit: numberError(v.per_customer_limit, f.perCustomerLimit, { min: 1 }),
  };
}

export const voucherApi: ApiFieldMap = {
  labels: {
    code: f.voucherCode,
    name: f.voucherName,
    description: f.description,
    type: f.voucherType,
    value: f.discount,
    max_discount: f.maxDiscount,
    min_subtotal: f.minSubtotal,
    starts_at: f.startsAt,
    ends_at: f.endsAt,
    usage_limit: f.usageLimit,
    per_customer_limit: f.perCustomerLimit,
  },
  codes: { CODE_TAKEN: "code" },
};

export const validateShipping = (s: { resi: string; courier: string }): FieldErrors => ({
  resi: textError(s.resi, f.resi, {
    required: true,
    min: 4,
    max: 60,
    pattern: RESI,
    patternMessage: r.resi,
  }),
  courier_code: textError(s.courier, f.courier, { max: 20 }),
});

export const shippingApi: ApiFieldMap = {
  labels: { resi: f.resi, courier_code: f.courier },
};

export const validateCancel = (reason: string): FieldErrors => ({
  reason: textError(reason, f.cancelReason, { required: true, min: 3, max: 500 }),
});

export const cancelApi: ApiFieldMap = { labels: { reason: f.cancelReason } };

export const validateRefund = (note: string): FieldErrors => ({
  note: textError(note, f.refundNote, { required: true, min: 3, max: 500 }),
});

export const refundApi: ApiFieldMap = { labels: { note: f.refundNote } };

export const adminNoteApi: ApiFieldMap = { labels: { admin_note: f.adminNote } };

// ---------------------------------------------------------------- access

export function validateStaff(
  s: { id: string | null; email: string; name: string; role_ids: string[] },
  self: boolean,
): FieldErrors {
  return {
    // An existing staff member's email can't be edited, so it isn't checked again.
    email: s.id ? undefined : emailError(s.email, f.email, { required: true }),
    name: textError(s.name, f.staffName, { required: true, max: 120 }),
    role_ids: !self && s.role_ids.length === 0 ? r.rolesRequired : undefined,
  };
}

export const staffApi: ApiFieldMap = {
  labels: {
    email: f.email,
    name: f.staffName,
    role_ids: f.roles,
    staff_status: f.status,
  },
  codes: { STAFF_EXISTS: "email" },
};

export const validateRole = (role: { name: string; description: string }): FieldErrors => ({
  name: textError(role.name, f.roleName, { required: true, min: 2, max: 60 }),
  description: textError(role.description, f.description, { max: 200 }),
});

export const roleApi: ApiFieldMap = {
  labels: { name: f.roleName, description: f.description },
  codes: { ROLE_EXISTS: "name" },
};

// ---------------------------------------------------------------- content

export function validateBanner(b: {
  title: string;
  subtitle: string;
  cta_label: string;
  link_url: string;
  position: number;
  starts_at: string;
  ends_at: string;
  image: unknown[];
}): FieldErrors {
  return {
    title: textError(b.title, f.bannerTitle, { required: true, max: 120 }),
    subtitle: textError(b.subtitle, f.subtitle, { max: 240 }),
    cta_label: textError(b.cta_label, f.ctaLabel, { max: 40 }),
    link_url: urlError(b.link_url, f.link),
    position: numberError(b.position, f.position),
    ends_at: endError(b.starts_at, b.ends_at),
    image_id: b.image.length === 0 ? r.bannerImageRequired : undefined,
  };
}

export const bannerApi: ApiFieldMap = {
  labels: {
    title: f.bannerTitle,
    subtitle: f.subtitle,
    cta_label: f.ctaLabel,
    link_url: f.link,
    image_id: f.bannerImage,
    placement: f.placement,
    position: f.position,
    starts_at: f.startsAt,
    ends_at: f.endsAt,
  },
};

export function validatePost(p: {
  title: string;
  slug: string;
  excerpt: string;
  category: string;
  tags: string;
  seo_title: string;
  meta_description: string;
}): FieldErrors {
  return {
    title: textError(p.title, f.postTitle, { required: true, max: 160 }),
    slug: slugError(p.slug),
    excerpt: textError(p.excerpt, f.excerpt, { max: 300 }),
    category: textError(p.category, f.category, { max: 60 }),
    tags: tagsError(p.tags),
    seo_title: textError(p.seo_title, f.seoTitle, { max: 70 }),
    meta_description: textError(p.meta_description, f.metaDescription, { max: 160 }),
  };
}

export const postApi: ApiFieldMap = {
  labels: {
    title: f.postTitle,
    slug: f.slug,
    excerpt: f.excerpt,
    body: f.body,
    category: f.category,
    tags: f.tags,
    seo_title: f.seoTitle,
    meta_description: f.metaDescription,
    status: f.status,
    published_at: f.publishedAt,
  },
  codes: { SLUG_TAKEN: "slug" },
};

export const validatePage = (p: {
  title: string;
  slug: string;
  seo_title?: string | null;
  meta_description?: string | null;
}): FieldErrors => ({
  title: textError(p.title, f.pageTitle, { required: true, max: 160 }),
  slug: slugError(p.slug, true),
  seo_title: textError(p.seo_title, f.seoTitle, { max: 70 }),
  meta_description: textError(p.meta_description, f.metaDescription, { max: 160 }),
});

export const pageApi: ApiFieldMap = {
  labels: {
    title: f.pageTitle,
    slug: f.slug,
    body: f.body,
    seo_title: f.seoTitle,
    meta_description: f.metaDescription,
  },
  codes: { SLUG_TAKEN: "slug" },
};

export const validateFaq = (x: {
  question: string;
  answer: string;
  group?: string | null;
  position?: number | null;
}): FieldErrors => ({
  question: textError(x.question, f.question, { required: true, min: 3, max: 240 }),
  answer: textError(x.answer, f.answer, { required: true }),
  group: textError(x.group, f.group, { required: true, max: 60 }),
  position: numberError(x.position, f.position),
});

export const faqApi: ApiFieldMap = {
  labels: { question: f.question, answer: f.answer, group: f.group, position: f.position },
};

const SOCIAL_KEYS = Object.keys(ta.social) as (keyof typeof ta.social)[];

export function validateSettings(d: StoreSettingsData): FieldErrors {
  const errors: FieldErrors = {
    contact_email: emailError(d.contact_email, f.contactEmail),
    phone: textError(d.phone, f.phone, { pattern: /^\+62\d{8,13}$/, patternMessage: r.phone }),
    whatsapp: textError(d.whatsapp, f.whatsapp, {
      pattern: /^62\d{8,13}$/,
      patternMessage: r.whatsapp,
    }),
    whatsapp_message: textError(d.whatsapp_message, f.whatsappMessage, { max: 300 }),
    business_hours: textError(d.business_hours, f.businessHours, { max: 120 }),
    "origin.postal_code": textError(d.origin?.postal_code, f.postalCode, {
      pattern: /^\d{5}$/,
      patternMessage: r.postalCode,
    }),
    "origin.street": textError(d.origin?.street, f.street, { max: 300 }),
    cargo_min_weight_grams: numberError(d.cargo_min_weight_grams, f.cargoMinWeight, {
      min: 0,
      max: 1_000_000,
    }),
    ga4_measurement_id: textError(d.ga4_measurement_id, f.ga4, {
      pattern: /^G-[A-Z0-9]{4,20}$/,
      patternMessage: r.ga4,
    }),
    meta_pixel_id: textError(d.meta_pixel_id, f.metaPixel, {
      pattern: /^\d{10,20}$/,
      patternMessage: r.metaPixel,
    }),
    google_site_verification: textError(d.google_site_verification, f.searchConsole, {
      max: 100,
      pattern: /^[A-Za-z0-9_-]+$/,
      patternMessage: r.searchConsole,
    }),
    home_hero_alt: textError(d.home_hero_alt, f.homeHeroAlt, { max: 200 }),
  };
  for (const key of SOCIAL_KEYS)
    errors[`social.${key}`] = urlError(d.social?.[key], ta.social[key]);
  return errors;
}

export const settingsApi: ApiFieldMap = {
  labels: {
    contact_email: f.contactEmail,
    phone: f.phone,
    whatsapp: f.whatsapp,
    whatsapp_message: f.whatsappMessage,
    business_hours: f.businessHours,
    "origin.province": f.province,
    "origin.city": f.city,
    "origin.district": f.district,
    "origin.district_id": f.districtId,
    "origin.postal_code": f.postalCode,
    "origin.street": f.street,
    cargo_min_weight_grams: f.cargoMinWeight,
    ga4_measurement_id: f.ga4,
    meta_pixel_id: f.metaPixel,
    google_site_verification: f.searchConsole,
    home_hero_image: ta.homeHero.label,
    home_hero_alt: f.homeHeroAlt,
    ...Object.fromEntries(SOCIAL_KEYS.map((key) => [`social.${key}`, ta.social[key]])),
  },
};

// ---------------------------------------------------------------- store branding

const b = t.admin.branding;

/** `colorText` holds what's typed, which can differ from the last valid colour in `brand`. */
export function validateBrand(
  brand: Brand,
  colorText: Partial<Record<ColorKey, string>>,
): FieldErrors {
  const errors: FieldErrors = {
    store_name: textError(brand.store_name, b.storeName, { required: true, min: 2, max: 60 }),
    tagline: textError(brand.tagline, b.tagline, { max: 120 }),
    legal_name: textError(brand.legal_name, b.legalName, { max: 120 }),
  };
  for (const key of COLOR_KEYS) {
    const text = (colorText[key] ?? brand.colors[key]).trim().toLowerCase();
    errors[`colors.${key}`] = !text
      ? t.validation.required(b.colorLabels[key])
      : isHex(text)
        ? undefined
        : b.hexInvalid;
  }
  return errors;
}

export const brandApi: ApiFieldMap = {
  labels: {
    store_name: b.storeName,
    tagline: b.tagline,
    legal_name: b.legalName,
  },
};

// ---------------------------------------------------------------- data retention (A20, R25)

export function validateRetention(v: { years: number | null }, minYears: number): FieldErrors {
  return {
    years:
      numberError(v.years, f.retentionYears, { required: true, min: 1, max: 50 }) ??
      (v.years != null && v.years < minYears ? r.retentionBelowWarranty(minYears) : undefined),
  };
}

export const retentionApi: ApiFieldMap = {
  labels: { years: f.retentionYears },
  codes: { RETENTION_BELOW_WARRANTY: "years" },
};

// ---------------------------------------------------------------- marketplace fee sets (A18, R23)

/** A fee line being typed: the percentage stays text ("9,5") until it's saved as basis points. */
export interface FeeLineInput {
  fee_group: string;
  label: string;
  fixed_amount: number;
  percent: string;
  cap: number | null;
}

export interface FeeSetInput {
  platform: string;
  name: string;
  seller_program: string;
  effective_from: string;
  rounding_step: number;
  notes: string;
  lines: FeeLineInput[];
}

export function validateFeeSet(v: FeeSetInput): FieldErrors {
  const errors: FieldErrors = {
    platform: v.platform ? undefined : t.validation.required(f.platform),
    name: textError(v.name, f.feeSetName, { required: true, max: 120 }),
    seller_program: textError(v.seller_program, f.sellerProgram, { max: 120 }),
    effective_from: v.effective_from ? undefined : t.validation.required(f.effectiveFrom),
    rounding_step: numberError(v.rounding_step, f.roundingStep, { min: 0, max: 100_000 }),
    notes: textError(v.notes, f.note, { max: 500 }),
    lines: v.lines.length === 0 ? r.feeLinesRequired : undefined,
  };
  let total = 0;
  v.lines.forEach((line, i) => {
    const bp = percentToBp(line.percent);
    total += bp ?? 0;
    errors[`lines.${i}.label`] = textError(line.label, f.feeLabel, { required: true, max: 80 });
    errors[`lines.${i}.percent_bp`] =
      bp === null ? r.percent : bp >= 10_000 ? r.percentBelow100 : undefined;
    errors[`lines.${i}.fixed_amount`] = numberError(line.fixed_amount, f.feeFixed, {
      min: -MAX_RUPIAH,
      max: MAX_RUPIAH,
    });
    errors[`lines.${i}.cap`] = numberError(line.cap, f.feeCap, { min: 0, max: MAX_RUPIAH });
  });
  if (total >= 10_000) errors.lines ??= r.totalRateTooHigh;
  return errors;
}

export const feeSetApi: ApiFieldMap = {
  labels: {
    platform: f.platform,
    name: f.feeSetName,
    seller_program: f.sellerProgram,
    effective_from: f.effectiveFrom,
    rounding_step: f.roundingStep,
    notes: f.note,
    category_id: f.category,
    lines: f.feeLines,
    "lines.*.label": f.feeLabel,
    "lines.*.percent_bp": f.feePercent,
    "lines.*.fixed_amount": f.feeFixed,
    "lines.*.cap": f.feeCap,
  },
  codes: { RATE_TOO_HIGH: "lines" },
};
