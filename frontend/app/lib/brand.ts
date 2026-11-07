/**
 * Store branding on the storefront (A17, D31).
 *
 * The published brand comes from GET /api/v1/brand in the root loader and is
 * applied as CSS variables, so every Tailwind utility (`bg-navy-900`,
 * `font-display`, `rounded-card`) follows it with no component changes.
 * Values are re-validated here before they reach a <style> tag (D30).
 */
import type { BrandColors, BrandData, MediaRead } from "~/api/generated/api";

import {
  BODY_WEIGHTS,
  BRAND_FONTS,
  DISPLAY_WEIGHTS,
  FONT_KEYS,
  type FontKey,
  type FontWeight,
} from "./brandFonts";

export type Colors = Required<BrandColors>;
export type ColorKey = keyof Colors;
export type Radius = NonNullable<BrandData["radius"]>;

export interface Brand {
  store_name: string;
  tagline: string;
  legal_name: string;
  colors: Colors;
  font_display: FontKey;
  font_body: FontKey;
  radius: Radius;
  /** Media IDs. Their URLs are in `BrandLogos`. */
  logo: string | null;
  logo_inverse: string | null;
}

export interface BrandLogos {
  logo: MediaRead | null;
  logo_inverse: MediaRead | null;
}

/** The logo images of a brand API response, if it has any. */
export function logosOf(source: Partial<BrandLogos> | null | undefined): BrandLogos {
  return { logo: source?.logo ?? null, logo_inverse: source?.logo_inverse ?? null };
}

/** Same as BrandData() in the backend. Used when the API is unreachable. */
export const DEFAULT_BRAND: Brand = {
  store_name: "Petshop",
  tagline: "Camilan dan perlengkapan terbaik untuk anjing dan kucing Anda.",
  legal_name: "",
  colors: {
    navy_950: "#061f33",
    navy_900: "#0a2e4a",
    navy_700: "#1d4a6e",
    sun_400: "#ffd100",
    sun_500: "#f2c200",
    aqua_100: "#d4f5f7",
    aqua_300: "#9be6ee",
    card: "#eef5fd",
    lavender: "#ede3fb",
    sage: "#e5eed3",
    ink: "#0a2e4a",
    muted: "#4b6378",
  },
  font_display: "fredoka",
  font_body: "jost",
  radius: "medium",
  logo: null,
  logo_inverse: null,
};

export const COLOR_KEYS = Object.keys(DEFAULT_BRAND.colors) as ColorKey[];
export const RADII: readonly Radius[] = ["small", "medium", "large"];
const RADIUS_REM: Record<Radius, string> = { small: "0.5rem", medium: "1rem", large: "1.5rem" };

const HEX = /^#[0-9a-f]{6}$/;
export const isHex = (v: unknown): v is string => typeof v === "string" && HEX.test(v);
const isFont = (v: unknown): v is FontKey => FONT_KEYS.includes(v as FontKey);
const isRadius = (v: unknown): v is Radius => RADII.includes(v as Radius);

/** Fill gaps with defaults and drop anything that isn't a valid value. */
export function normalizeBrand(data: BrandData | null | undefined): Brand {
  const colors = { ...DEFAULT_BRAND.colors };
  for (const key of COLOR_KEYS) {
    const value = data?.colors?.[key]?.toLowerCase();
    if (isHex(value)) colors[key] = value;
  }
  return {
    store_name: data?.store_name?.trim() || DEFAULT_BRAND.store_name,
    tagline: data?.tagline ?? DEFAULT_BRAND.tagline,
    legal_name: data?.legal_name ?? DEFAULT_BRAND.legal_name,
    colors,
    font_display: isFont(data?.font_display) ? data.font_display : DEFAULT_BRAND.font_display,
    font_body: isFont(data?.font_body) ? data.font_body : DEFAULT_BRAND.font_body,
    radius: isRadius(data?.radius) ? data.radius : DEFAULT_BRAND.radius,
    logo: data?.logo ?? null,
    logo_inverse: data?.logo_inverse ?? null,
  };
}

/** `navy_900` → `--color-navy-900` (the theme.css token). */
export const colorVar = (key: ColorKey) => `--color-${key.replace("_", "-")}`;

const fontStack = (key: FontKey) => `"${BRAND_FONTS[key].family}", ${BRAND_FONTS[key].fallback}`;

/** CSS custom properties for a brand, as an object (inline style for scoped previews). */
export function brandVars(brand: Brand): Record<string, string> {
  const vars: Record<string, string> = {};
  for (const key of COLOR_KEYS) {
    const value = brand.colors[key];
    if (isHex(value)) vars[colorVar(key)] = value;
  }
  vars["--font-display"] = fontStack(brand.font_display);
  vars["--font-sans"] = fontStack(brand.font_body);
  vars["--radius-card"] = RADIUS_REM[brand.radius];
  return vars;
}

function fontFace(key: FontKey, weight: FontWeight): string {
  const font = BRAND_FONTS[key];
  return (
    `@font-face{font-family:"${font.family}";font-style:normal;font-weight:${weight};` +
    `font-display:swap;src:url("${font.files[weight]}") format("woff2")}`
  );
}

/** The font files a brand needs, for <link rel="preload">. */
export function brandFontFiles(brand: Pick<Brand, "font_display" | "font_body">): string[] {
  return [BRAND_FONTS[brand.font_display].files[700], BRAND_FONTS[brand.font_body].files[400]];
}

/** @font-face rules for the two chosen fonts only. */
export function fontFaceCss(brand: Pick<Brand, "font_display" | "font_body">): string {
  const faces = new Set<string>();
  for (const w of DISPLAY_WEIGHTS) faces.add(fontFace(brand.font_display, w));
  for (const w of BODY_WEIGHTS) faces.add(fontFace(brand.font_body, w));
  return [...faces].join("\n");
}

/** Everything the <style> tag needs: font faces plus `:root` variables. */
export function brandCss(brand: Brand, selector = ":root"): string {
  const decls = Object.entries(brandVars(brand))
    .map(([k, v]) => `${k}:${v}`)
    .join(";");
  return `${fontFaceCss(brand)}\n${selector}{${decls}}`;
}
