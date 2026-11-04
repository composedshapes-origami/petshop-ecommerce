import { data } from "react-router";

import type { Route } from "./+types/not-found";
import { NotFound } from "~/components/layout/NotFound";
import { t } from "~/i18n/id";

export function meta(_: Route.MetaArgs) {
  return [{ title: `${t.notFound.title} | ${t.brand}` }, { name: "robots", content: "noindex" }];
}

// Real 404 status for crawlers, not a soft 404 (M1).
export function loader() {
  return data(null, { status: 404 });
}

export default function NotFoundRoute() {
  return <NotFound />;
}
