import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { DefaultShareImage, SHARE_IMAGE } from "~/components/seo/DefaultShareImage";

describe("DefaultShareImage", () => {
  it("renders an absolute og:image URL with its size", () => {
    const html = renderToStaticMarkup(
      <DefaultShareImage origin="https://shop.example" alt="Petshop" />,
    );
    expect(html).toContain('property="og:image" content="https://shop.example/og-image.webp"');
    expect(html).toContain('property="og:image:width" content="1734"');
    expect(html).toContain('name="twitter:card" content="summary_large_image"');
  });

  it("renders nothing without an origin: a relative og:image is useless", () => {
    expect(renderToStaticMarkup(<DefaultShareImage origin={undefined} alt="x" />)).toBe("");
  });

  it("points at a file that exists in public/", () => {
    const file = readFileSync(resolve(process.cwd(), `public${SHARE_IMAGE.path}`));
    expect(file.subarray(8, 12).toString("latin1")).toBe("WEBP");
  });
});
