/**
 * Self-hosted brand fonts (D31). The keys must match `FontKey` in
 * backend/app/schemas/brand.py. Vite fingerprints each file; the browser only
 * downloads the faces that the published brand uses.
 * Generated list: Latin subset, weights 400–700, from @fontsource.
 */

import fredoka_400 from "@fontsource/fredoka/files/fredoka-latin-400-normal.woff2?url";
import fredoka_500 from "@fontsource/fredoka/files/fredoka-latin-500-normal.woff2?url";
import fredoka_600 from "@fontsource/fredoka/files/fredoka-latin-600-normal.woff2?url";
import fredoka_700 from "@fontsource/fredoka/files/fredoka-latin-700-normal.woff2?url";
import jost_400 from "@fontsource/jost/files/jost-latin-400-normal.woff2?url";
import jost_500 from "@fontsource/jost/files/jost-latin-500-normal.woff2?url";
import jost_600 from "@fontsource/jost/files/jost-latin-600-normal.woff2?url";
import jost_700 from "@fontsource/jost/files/jost-latin-700-normal.woff2?url";
import nunito_400 from "@fontsource/nunito/files/nunito-latin-400-normal.woff2?url";
import nunito_500 from "@fontsource/nunito/files/nunito-latin-500-normal.woff2?url";
import nunito_600 from "@fontsource/nunito/files/nunito-latin-600-normal.woff2?url";
import nunito_700 from "@fontsource/nunito/files/nunito-latin-700-normal.woff2?url";
import quicksand_400 from "@fontsource/quicksand/files/quicksand-latin-400-normal.woff2?url";
import quicksand_500 from "@fontsource/quicksand/files/quicksand-latin-500-normal.woff2?url";
import quicksand_600 from "@fontsource/quicksand/files/quicksand-latin-600-normal.woff2?url";
import quicksand_700 from "@fontsource/quicksand/files/quicksand-latin-700-normal.woff2?url";
import poppins_400 from "@fontsource/poppins/files/poppins-latin-400-normal.woff2?url";
import poppins_500 from "@fontsource/poppins/files/poppins-latin-500-normal.woff2?url";
import poppins_600 from "@fontsource/poppins/files/poppins-latin-600-normal.woff2?url";
import poppins_700 from "@fontsource/poppins/files/poppins-latin-700-normal.woff2?url";
import baloo_2_400 from "@fontsource/baloo-2/files/baloo-2-latin-400-normal.woff2?url";
import baloo_2_500 from "@fontsource/baloo-2/files/baloo-2-latin-500-normal.woff2?url";
import baloo_2_600 from "@fontsource/baloo-2/files/baloo-2-latin-600-normal.woff2?url";
import baloo_2_700 from "@fontsource/baloo-2/files/baloo-2-latin-700-normal.woff2?url";
import plus_jakarta_sans_400 from "@fontsource/plus-jakarta-sans/files/plus-jakarta-sans-latin-400-normal.woff2?url";
import plus_jakarta_sans_500 from "@fontsource/plus-jakarta-sans/files/plus-jakarta-sans-latin-500-normal.woff2?url";
import plus_jakarta_sans_600 from "@fontsource/plus-jakarta-sans/files/plus-jakarta-sans-latin-600-normal.woff2?url";
import plus_jakarta_sans_700 from "@fontsource/plus-jakarta-sans/files/plus-jakarta-sans-latin-700-normal.woff2?url";
import inter_400 from "@fontsource/inter/files/inter-latin-400-normal.woff2?url";
import inter_500 from "@fontsource/inter/files/inter-latin-500-normal.woff2?url";
import inter_600 from "@fontsource/inter/files/inter-latin-600-normal.woff2?url";
import inter_700 from "@fontsource/inter/files/inter-latin-700-normal.woff2?url";

import type { BrandData } from "~/api/generated/api";

export type FontKey = NonNullable<BrandData["font_body"]>;
export type FontWeight = 400 | 500 | 600 | 700;

interface BrandFont {
  family: string;
  fallback: string;
  files: Record<FontWeight, string>;
}

export const BRAND_FONTS: Record<FontKey, BrandFont> = {
  fredoka: {
    family: "Fredoka",
    fallback: "ui-rounded, system-ui, sans-serif",
    files: { 400: fredoka_400, 500: fredoka_500, 600: fredoka_600, 700: fredoka_700 },
  },
  jost: {
    family: "Jost",
    fallback: "ui-sans-serif, system-ui, sans-serif",
    files: { 400: jost_400, 500: jost_500, 600: jost_600, 700: jost_700 },
  },
  nunito: {
    family: "Nunito",
    fallback: "ui-rounded, system-ui, sans-serif",
    files: { 400: nunito_400, 500: nunito_500, 600: nunito_600, 700: nunito_700 },
  },
  quicksand: {
    family: "Quicksand",
    fallback: "ui-rounded, system-ui, sans-serif",
    files: { 400: quicksand_400, 500: quicksand_500, 600: quicksand_600, 700: quicksand_700 },
  },
  poppins: {
    family: "Poppins",
    fallback: "ui-sans-serif, system-ui, sans-serif",
    files: { 400: poppins_400, 500: poppins_500, 600: poppins_600, 700: poppins_700 },
  },
  "baloo-2": {
    family: "Baloo 2",
    fallback: "ui-rounded, system-ui, sans-serif",
    files: { 400: baloo_2_400, 500: baloo_2_500, 600: baloo_2_600, 700: baloo_2_700 },
  },
  "plus-jakarta-sans": {
    family: "Plus Jakarta Sans",
    fallback: "ui-sans-serif, system-ui, sans-serif",
    files: {
      400: plus_jakarta_sans_400,
      500: plus_jakarta_sans_500,
      600: plus_jakarta_sans_600,
      700: plus_jakarta_sans_700,
    },
  },
  inter: {
    family: "Inter",
    fallback: "ui-sans-serif, system-ui, sans-serif",
    files: { 400: inter_400, 500: inter_500, 600: inter_600, 700: inter_700 },
  },
};

export const FONT_KEYS = Object.keys(BRAND_FONTS) as FontKey[];

/** Headings use 600/700 (V2); body text 400–600. */
export const DISPLAY_WEIGHTS: readonly FontWeight[] = [600, 700];
export const BODY_WEIGHTS: readonly FontWeight[] = [400, 500, 600];
