import type { Route } from "./+types/sitemap";
import { api } from "~/api/client";
import { sitemapXml } from "~/lib/seo";

/**
 * /sitemap.xml (M1), built on every request from the public API, so new products
 * and posts appear without a deploy (R22). If the API is down: 503, and search
 * engines simply try again later instead of seeing an empty sitemap.
 */
export async function loader({ request }: Route.LoaderArgs) {
  const origin = new URL(request.url).origin;
  try {
    const entries = await api.content.contentSitemap();
    return new Response(sitemapXml(origin, entries), {
      headers: {
        "Content-Type": "application/xml; charset=utf-8",
        "Cache-Control": "public, max-age=0, s-maxage=3600, stale-while-revalidate=86400",
      },
    });
  } catch (err) {
    console.error("sitemap: API unavailable", err);
    return new Response("Sitemap sementara tidak tersedia.", {
      status: 503,
      headers: { "Content-Type": "text/plain; charset=utf-8", "Retry-After": "300" },
    });
  }
}
