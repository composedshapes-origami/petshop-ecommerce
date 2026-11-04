import { dehydrate, HydrationBoundary, QueryClient } from "@tanstack/react-query";
import { Link } from "react-router";

import type { Route } from "./+types/home";
import { healthQuery, useHealth } from "~/api/queries/system";
import { t } from "~/i18n/id";
import { storeNameFrom } from "~/lib/meta";

export function meta({ matches }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [
    { title: `${store} | ${t.home.title}` },
    { name: "description", content: t.home.lead },
    { property: "og:title", content: `${store} | ${t.home.title}` },
    { property: "og:description", content: t.home.lead },
  ];
}

// SSR pattern (coding_style.md): prefetch into a per-request QueryClient and hand
// the cache to the browser, so the client never refetches what the server sent.
export async function loader() {
  const queryClient = new QueryClient();
  await queryClient.prefetchQuery(healthQuery());
  return { dehydratedState: dehydrate(queryClient) };
}

export default function Home({ loaderData }: Route.ComponentProps) {
  return (
    <HydrationBoundary state={loaderData.dehydratedState}>
      <section className="hero-wave pb-24">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 pt-14 md:pt-24">
          <h1 className="max-w-xl text-4xl leading-tight text-navy-900 md:text-6xl">
            {t.home.title}
          </h1>
          <p className="max-w-lg text-lg text-navy-700">{t.home.lead}</p>
          <div>
            <Link
              to="/keranjang"
              className="inline-flex min-h-11 items-center rounded-full bg-sun-400 px-6 font-semibold text-navy-900 hover:bg-sun-500 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-900"
            >
              {t.home.cta}
            </Link>
          </div>
        </div>
      </section>
      <section className="mx-auto max-w-6xl px-4 py-10">
        <ApiStatus />
      </section>
    </HydrationBoundary>
  );
}

/** M0 smoke check: proves SSR → generated client → FastAPI → TimescaleDB. Removed in M3. */
function ApiStatus() {
  const { data } = useHealth();
  const ok = data?.status === "ok";
  return (
    <p
      data-testid="api-status"
      className={`inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm ${
        ok ? "bg-sage text-navy-900" : "bg-lavender text-navy-900"
      }`}
    >
      <span aria-hidden className={`size-2 rounded-full ${ok ? "bg-green-700" : "bg-red-700"}`} />
      {ok ? t.system.apiUp : t.system.apiDown}
      {data ? ` · database ${data.database}, timescaledb ${data.timescaledb ?? "missing"}` : null}
    </p>
  );
}
