import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import type { MediaRead } from "~/api/generated/api";
import { HeroPhoto } from "~/components/home/HeroPhoto";

const image: MediaRead = {
  id: "0190a0b0-0000-7000-8000-000000000002",
  purpose: "hero",
  width: 2400,
  height: 1000,
  alt: "",
  urls: {
    "1600": "https://img.test/1600.webp",
    "400": "https://img.test/400.webp",
    "800": "https://img.test/800.webp",
  },
  src: "https://img.test/1600.webp",
  created_at: "2026-11-24T00:00:00Z",
};

afterEach(cleanup);

describe("HeroPhoto", () => {
  it("renders the LCP image: srcset, sizes, real dimensions, eager and high priority", () => {
    render(<HeroPhoto image={image} alt="Kucing oranye" />);
    const img = screen.getByRole("img", { name: "Kucing oranye" });
    expect(img.getAttribute("srcset")).toBe(
      "https://img.test/400.webp 400w, https://img.test/800.webp 800w, https://img.test/1600.webp 1600w",
    );
    expect(img.getAttribute("sizes")).toContain("100vw");
    expect(img.getAttribute("width")).toBe("2400");
    expect(img.getAttribute("height")).toBe("1000");
    expect(img.getAttribute("fetchpriority")).toBe("high");
    expect(img.getAttribute("loading")).toBeNull();
  });

  it("renders nothing without a photo, so the hero stays plain", () => {
    const { container } = render(<HeroPhoto image={null} alt="x" />);
    expect(container.innerHTML).toBe("");
  });
});
