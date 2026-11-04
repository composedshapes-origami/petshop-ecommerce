import { fetchPublishedBrand } from "~/api/queries/brand";
import { normalizeBrand } from "~/lib/brand";

/** Web app manifest from the published brand (D31). Icons arrive with the favicon upload (M2). */
export async function loader() {
  const published = await fetchPublishedBrand();
  const brand = normalizeBrand(published?.data);
  const manifest = {
    name: brand.store_name,
    short_name: brand.store_name.slice(0, 12),
    description: brand.tagline,
    lang: "id",
    start_url: "/",
    display: "standalone",
    theme_color: brand.colors.navy_900,
    background_color: "#ffffff",
  };
  return new Response(JSON.stringify(manifest), {
    headers: {
      "Content-Type": "application/manifest+json; charset=utf-8",
      "Cache-Control": "public, max-age=0, s-maxage=60, stale-while-revalidate=300",
    },
  });
}
