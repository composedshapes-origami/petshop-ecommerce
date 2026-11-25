import { dehydrate, HydrationBoundary, QueryClient, useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router";

import type { Route } from "./+types/blog";
import { blogFacetsQuery, blogQuery, type BlogQuery } from "~/api/queries/content";
import { PageHero } from "~/components/layout/PageHero";
import { MediaImage } from "~/components/ui/MediaImage";
import { Pagination } from "~/components/ui/Pagination";
import { t } from "~/i18n/id";
import { formatDate } from "~/lib/formatDate";
import { storeNameFrom } from "~/lib/meta";
import { withParams } from "~/lib/shopParams";

const PAGE_SIZE = 9;

function parse(sp: URLSearchParams): BlogQuery {
  const page = Number(sp.get("hal"));
  const q: BlogQuery = {
    page: Number.isInteger(page) && page > 0 ? page : 1,
    page_size: PAGE_SIZE,
  };
  const category = sp.get("kategori");
  if (category) q.category = category.slice(0, 80);
  const tag = sp.get("tag");
  if (tag) q.tag = tag.slice(0, 40);
  return q;
}

export async function loader({ request }: Route.LoaderArgs) {
  const query = parse(new URL(request.url).searchParams);
  const queryClient = new QueryClient();
  await Promise.all([
    queryClient.prefetchQuery(blogQuery(query)),
    queryClient.prefetchQuery(blogFacetsQuery()),
  ]);
  return { dehydratedState: dehydrate(queryClient) };
}

export function meta({ matches, location }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [
    { title: `${t.blog.title} | ${store}` },
    { name: "description", content: t.blog.lead },
    { tagName: "link", rel: "canonical", href: "/blog" },
    // Filtered and paged views point at the clean URL, so they don't compete in search.
    ...(location.search ? [{ name: "robots", content: "noindex,follow" }] : []),
  ];
}

// The hooks live below the boundary: a useQuery beside it runs before it hydrates the
// prefetched data, so on the server it would render the page empty.
export default function Blog({ loaderData }: Route.ComponentProps) {
  return (
    <HydrationBoundary state={loaderData.dehydratedState}>
      <BlogList />
    </HydrationBoundary>
  );
}

function BlogList() {
  const [sp] = useSearchParams();
  const query = parse(sp);
  const { data } = useQuery(blogQuery(query));
  const facets = useQuery(blogFacetsQuery()).data;
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;
  const filtered = !!(query.category || query.tag);
  const link = (patch: Record<string, string | null>) => {
    const qs = withParams(sp, patch).toString();
    return qs ? `?${qs}` : "?";
  };
  const chip = (active: boolean) =>
    `inline-flex min-h-11 items-center rounded-full px-4 ${
      active ? "bg-navy-900 text-white" : "bg-card text-navy-900 hover:bg-aqua-100"
    }`;

  return (
    <>
      <PageHero title={t.blog.title} crumbs={[{ label: t.blog.title }]} />
      <div className="mx-auto max-w-6xl px-4 py-10 md:py-16">
        <p className="mb-8 max-w-2xl text-lg text-navy-700">{t.blog.lead}</p>
        {facets && facets.categories.length > 0 ? (
          <nav aria-label={t.blog.categories} className="mb-8 flex flex-wrap gap-2">
            <Link to={link({ kategori: null })} className={chip(!query.category)}>
              {t.blog.all}
            </Link>
            {facets.categories.map((c) => (
              <Link
                key={c.name}
                to={link({ kategori: c.name })}
                aria-current={query.category?.toLowerCase() === c.name.toLowerCase() || undefined}
                className={chip(query.category?.toLowerCase() === c.name.toLowerCase())}
              >
                {c.name} <span className="ml-1 opacity-70">({c.count})</span>
              </Link>
            ))}
          </nav>
        ) : null}
        {query.tag ? (
          <p className="mb-6 text-muted">
            {t.blog.tags}: <span className="font-semibold text-navy-900">#{query.tag}</span>{" "}
            <Link to={link({ tag: null })} className="ml-2 underline">
              {t.blog.reset}
            </Link>
          </p>
        ) : null}

        {data && data.items.length === 0 ? (
          <div className="rounded-card bg-card p-10 text-center">
            <p>{filtered ? t.blog.emptyFiltered : t.blog.empty}</p>
            {filtered ? (
              <Link to="?" className="mt-3 inline-block min-h-11 underline">
                {t.blog.reset}
              </Link>
            ) : null}
          </div>
        ) : (
          <ul className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {data?.items.map((post) => (
              <li key={post.id}>
                <article className="lift relative flex h-full flex-col overflow-hidden rounded-card bg-card">
                  {post.cover ? (
                    <MediaImage
                      media={post.cover}
                      alt={post.title}
                      sizes="(min-width: 1024px) 33vw, (min-width: 768px) 50vw, 100vw"
                      className="aspect-[8/5] w-full object-cover"
                    />
                  ) : (
                    <div aria-hidden className="aspect-[8/5] w-full bg-aqua-100" />
                  )}
                  <div className="flex flex-1 flex-col gap-2 p-5">
                    <p className="text-sm text-muted">
                      {post.category ? `${post.category} · ` : ""}
                      {post.published_at ? formatDate(post.published_at) : ""}
                    </p>
                    <h2 className="text-xl text-navy-900">
                      <Link
                        to={`/blog/${post.slug}`}
                        className="after:absolute after:inset-0 hover:underline"
                      >
                        {post.title}
                      </Link>
                    </h2>
                    <p className="line-clamp-3 text-muted">{post.excerpt}</p>
                  </div>
                </article>
              </li>
            ))}
          </ul>
        )}
        <Pagination page={query.page ?? 1} pages={pages} params={sp} />
      </div>
    </>
  );
}
