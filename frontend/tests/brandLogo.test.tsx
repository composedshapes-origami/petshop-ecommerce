import { MemoryRouter } from "react-router";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import type { MediaRead } from "~/api/generated/api";
import { BrandLogo } from "~/components/brand/BrandLogo";
import { SiteFooter } from "~/components/layout/SiteFooter";
import { DEFAULT_BRAND, logosOf, normalizeBrand } from "~/lib/brand";

const image: MediaRead = {
  id: "0190a0b0-0000-7000-8000-000000000001",
  purpose: "brand",
  width: 1000,
  height: 300,
  alt: "",
  urls: { "800": "https://img.test/800.webp", "400": "https://img.test/400.webp" },
  src: "https://img.test/800.webp",
  created_at: "2026-11-07T00:00:00Z",
};

afterEach(cleanup);

describe("BrandLogo", () => {
  it("shows the image with the store name as alt, srcset and real dimensions", () => {
    render(<BrandLogo image={image} name="Guk Meong" sizes="192px" className="h-10" />);
    const img = screen.getByRole("img", { name: "Guk Meong" });
    expect(img.getAttribute("srcset")).toBe(
      "https://img.test/400.webp 400w, https://img.test/800.webp 800w",
    );
    expect(img.getAttribute("width")).toBe("1000");
    expect(img.getAttribute("height")).toBe("300");
  });

  it("falls back to the store name as text", () => {
    render(<BrandLogo image={null} name="Guk Meong" sizes="192px" className="h-10" />);
    expect(screen.queryByRole("img")).toBeNull();
    expect(screen.getByText("Guk Meong")).toBeTruthy();
  });
});

describe("SiteFooter", () => {
  it("uses the footer logo", () => {
    render(
      <MemoryRouter>
        <SiteFooter brand={DEFAULT_BRAND} logo={image} />
      </MemoryRouter>,
    );
    expect(screen.getByRole("img", { name: "Petshop" })).toBeTruthy();
  });

  it("shows the store name when only the header logo is set", () => {
    // `logosOf` keeps the two apart, so the dark footer never gets the light logo.
    const { logo_inverse } = logosOf({ logo: image, logo_inverse: null });
    render(
      <MemoryRouter>
        <SiteFooter brand={DEFAULT_BRAND} logo={logo_inverse} />
      </MemoryRouter>,
    );
    expect(screen.queryByRole("img")).toBeNull();
  });
});

describe("brand data", () => {
  it("keeps logo IDs and defaults them to null", () => {
    expect(DEFAULT_BRAND.logo).toBeNull();
    expect(normalizeBrand({ logo: image.id }).logo).toBe(image.id);
    expect(normalizeBrand({ logo: image.id }).logo_inverse).toBeNull();
    expect(logosOf(null)).toEqual({ logo: null, logo_inverse: null });
  });
});
