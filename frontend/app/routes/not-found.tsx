import { data } from "react-router";

import type { Route } from "./+types/not-found";
import { NotFound } from "~/components/layout/NotFound";
import { t } from "~/i18n/id";
import { storeNameFrom } from "~/lib/meta";

export function meta({ matches }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [{ title: `${t.notFound.title} | ${store}` }, { name: "robots", content: "noindex" }];
}

// Real 404 status for crawlers, not a soft 404 (M1).
export function loader() {
  return data(null, { status: 404 });
}

export default function NotFoundRoute() {
  return <NotFound />;
}
