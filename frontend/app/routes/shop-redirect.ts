import { redirect } from "react-router";

import type { Route } from "./+types/shop-redirect";

/**
 * D48: one shop page, P2 `/belanja`. The old `/belanja`, `/anjing` and `/kucing` URLs
 * answer 301 so bookmarks, shared links and search results keep working. `/anjing`
 * and `/kucing` become the pet filter (`?jenis=dog|cat`); other query params carry over.
 */
const PET: Record<string, "dog" | "cat"> = { "/anjing": "dog", "/kucing": "cat" };

export function loader({ request }: Route.LoaderArgs) {
  const url = new URL(request.url);
  const params = new URLSearchParams(url.search);
  const pet = PET[url.pathname.replace(/\/+$/, "")];
  if (pet) params.set("jenis", pet);
  const qs = params.toString();
  return redirect(qs ? `/belanja?${qs}` : "/belanja", 301);
}
