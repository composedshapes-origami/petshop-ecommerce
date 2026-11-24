import { dehydrate, HydrationBoundary, QueryClient, useQuery } from "@tanstack/react-query";
import { data } from "react-router";

import type { Route } from "./+types/page";
import { isHttpResponse } from "~/api/client";
import { pageQuery } from "~/api/queries/content";
import { PageHero } from "~/components/layout/PageHero";
import { RichHtml } from "~/components/ui/RichHtml";
import { t } from "~/i18n/id";
import { storeNameFrom } from "~/lib/meta";

/** Pages staff write in the admin (A11): About (P11) and shipping policy (P14). */
const PAGES = {
  "/tentang-kami": { slug: "tentang-kami", fallback: t.info.aboutTitle },
  "/kebijakan-pengiriman": { slug: "kebijakan-pengiriman", fallback: t.info.policyTitle },
} as const;
type Path = keyof typeof PAGES;

const configFor = (pathname: string) => PAGES[pathname as Path];

export async function loader({ request }: Route.LoaderArgs) {
  const { pathname } = new URL(request.url);
  const cfg = configFor(pathname);
  if (!cfg) throw data(null, { status: 404 });
  const queryClient = new QueryClient();
  try {
    await queryClient.fetchQuery(pageQuery(cfg.slug));
  } catch (err) {
    // Not written yet: the page still opens with its title and a short note.
    if (!(isHttpResponse(err) && err.status === 404)) throw err;
  }
  return { dehydratedState: dehydrate(queryClient), slug: cfg.slug, fallback: cfg.fallback };
}

export function meta({ matches, loaderData, location }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  const page = loaderData?.dehydratedState.queries.find((q) => q.queryKey[1] === "page")?.state
    .data as
    { title: string; seo_title: string | null; meta_description: string | null } | undefined;
  const title = page?.seo_title || page?.title || loaderData?.fallback || "";
  return [
    { title: `${title} | ${store}` },
    ...(page?.meta_description ? [{ name: "description", content: page.meta_description }] : []),
    { tagName: "link", rel: "canonical", href: location.pathname },
  ];
}

// The hooks live below the boundary: a useQuery beside it runs before it hydrates the
// prefetched data, so on the server it would render the page empty.
export default function CmsPage(props: Route.ComponentProps) {
  return (
    <HydrationBoundary state={props.loaderData.dehydratedState}>
      <PageBody {...props} />
    </HydrationBoundary>
  );
}

function PageBody({ loaderData }: Route.ComponentProps) {
  const { data: page } = useQuery({ ...pageQuery(loaderData.slug), retry: false });
  const title = page?.title ?? loaderData.fallback;
  return (
    <>
      <PageHero title={title} crumbs={[{ label: title }]} />
      <div className="mx-auto max-w-3xl px-4 py-10 md:py-16">
        {page?.body ? (
          <RichHtml className="prose-petshop text-lg text-navy-700" html={page.body} />
        ) : (
          <p className="rounded-card bg-card p-8 text-center text-muted">{t.info.pageEmpty}</p>
        )}
      </div>
    </>
  );
}
