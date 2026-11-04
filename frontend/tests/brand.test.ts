import { describe, expect, it } from "vitest";

import { brandCss, brandVars, colorVar, DEFAULT_BRAND, normalizeBrand } from "~/lib/brand";
import { checkContrast, contrastRatio } from "~/lib/contrast";

describe("normalizeBrand", () => {
  it("fills gaps with the defaults", () => {
    expect(normalizeBrand(null)).toEqual(DEFAULT_BRAND);
    expect(normalizeBrand({ store_name: "Guk Meong" }).colors).toEqual(DEFAULT_BRAND.colors);
  });

  it("drops anything that isn't a valid value before it reaches CSS", () => {
    const brand = normalizeBrand({
      colors: { ink: "#000;}body{display:none", muted: "RED", navy_900: "#ABCDEF" },
      font_body: "Comic Sans" as never,
      radius: "huge" as never,
    });
    expect(brand.colors.ink).toBe(DEFAULT_BRAND.colors.ink);
    expect(brand.colors.muted).toBe(DEFAULT_BRAND.colors.muted);
    expect(brand.colors.navy_900).toBe("#abcdef");
    expect(brand.font_body).toBe("jost");
    expect(brand.radius).toBe("medium");
  });

  it("never lets the store name be blank", () => {
    expect(normalizeBrand({ store_name: "   " }).store_name).toBe("Petshop");
  });
});

describe("brand CSS", () => {
  it("maps colour keys to the theme.css tokens", () => {
    expect(colorVar("navy_900")).toBe("--color-navy-900");
    expect(colorVar("card")).toBe("--color-card");
  });

  it("sets every token, both fonts and the radius", () => {
    const vars = brandVars({ ...DEFAULT_BRAND, font_display: "baloo-2", radius: "large" });
    expect(vars["--color-sun-400"]).toBe("#ffd100");
    expect(vars["--font-display"]).toMatch(/^"Baloo 2", /);
    expect(vars["--font-sans"]).toMatch(/^"Jost", /);
    expect(vars["--radius-card"]).toBe("1.5rem");
    expect(Object.keys(vars)).toHaveLength(15);
  });

  it("emits @font-face only for the two chosen fonts", () => {
    const css = brandCss({ ...DEFAULT_BRAND, font_display: "poppins", font_body: "inter" });
    expect(css.match(/@font-face/g)).toHaveLength(5); // display 600/700 + body 400/500/600
    expect(css).toContain('font-family:"Poppins"');
    expect(css).toContain('font-family:"Inter"');
    expect(css).not.toContain("Fredoka");
    expect(css).toMatch(/:root\{--color-navy-950:#061f33;/);
  });

  it("dedupes faces when one font is used for both roles", () => {
    const css = brandCss({ ...DEFAULT_BRAND, font_display: "nunito", font_body: "nunito" });
    expect(css.match(/@font-face/g)).toHaveLength(4); // 400, 500, 600, 700
  });
});

describe("contrast (mirrors the backend)", () => {
  it("matches WCAG reference values", () => {
    expect(contrastRatio("#000000", "#ffffff")).toBeCloseTo(21, 5);
    expect(contrastRatio("#767676", "#ffffff")).toBeCloseTo(4.54, 2);
  });

  it("passes for the defaults and flags weak pairs", () => {
    expect(checkContrast(DEFAULT_BRAND.colors).every((c) => c.passes)).toBe(true);
    const weak = checkContrast({ ...DEFAULT_BRAND.colors, navy_900: "#eeeeee" });
    expect(weak.filter((c) => !c.passes).map((c) => c.key)).toEqual(["white_on_navy_900"]);
  });
});
