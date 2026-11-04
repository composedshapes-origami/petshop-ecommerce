/**
 * WCAG 2.2 contrast (N3). Mirrors backend/app/services/contrast.py, which is
 * the authority on publish; this one gives live feedback in the admin form.
 */
import type { ColorKey, Colors } from "./brand";

export const AA_TEXT = 4.5;

type Swatch = ColorKey | "white";

/** Same pairs, same keys as the backend. */
export const CONTRAST_PAIRS: readonly { key: string; fg: Swatch; bg: Swatch }[] = [
  { key: "ink_on_white", fg: "ink", bg: "white" },
  { key: "muted_on_white", fg: "muted", bg: "white" },
  { key: "white_on_navy_900", fg: "white", bg: "navy_900" },
  { key: "navy_950_on_sun_400", fg: "navy_950", bg: "sun_400" },
  { key: "ink_on_card", fg: "ink", bg: "card" },
];

function channel(c: number): number {
  const s = c / 255;
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}

export function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)) as [
    number,
    number,
    number,
  ];
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

export function contrastRatio(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
}

export interface ContrastResult {
  key: string;
  fg: Swatch;
  bg: Swatch;
  ratio: number;
  passes: boolean;
}

export function checkContrast(colors: Colors): ContrastResult[] {
  const value = (s: Swatch) => (s === "white" ? "#ffffff" : colors[s]);
  return CONTRAST_PAIRS.map(({ key, fg, bg }) => {
    const ratio = Math.round(contrastRatio(value(fg), value(bg)) * 100) / 100;
    return { key, fg, bg, ratio, passes: ratio >= AA_TEXT };
  });
}
