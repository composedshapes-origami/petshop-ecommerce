import { brandCss, fontFaceCss, type Brand } from "~/lib/brand";

/**
 * Applies a brand as CSS variables (D31). One of the two places allowed to use
 * dangerouslySetInnerHTML (D30): every value is a validated hex colour, an
 * allow-listed font or a fixed radius, never free text.
 */
export function BrandStyle({ brand, id = "brand" }: { brand: Brand; id?: string }) {
  return <style id={id} dangerouslySetInnerHTML={{ __html: brandCss(brand) }} />;
}

/** Only the @font-face rules, e.g. for a scoped admin preview. */
export function BrandFontFaces({ brand }: { brand: Pick<Brand, "font_display" | "font_body"> }) {
  return <style dangerouslySetInnerHTML={{ __html: fontFaceCss(brand) }} />;
}
