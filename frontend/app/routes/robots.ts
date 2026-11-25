import type { Route } from "./+types/robots";
import { robotsTxt } from "~/lib/seo";

/** /robots.txt (M1): keep private pages out of search, point crawlers at the sitemap. */
export function loader({ request }: Route.LoaderArgs) {
  return new Response(robotsTxt(new URL(request.url).origin), {
    headers: {
      "Content-Type": "text/plain; charset=utf-8",
      "Cache-Control": "public, max-age=3600",
    },
  });
}
