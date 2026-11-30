import { dehydrate, HydrationBoundary, QueryClient, useQuery } from "@tanstack/react-query";
import { Link } from "react-router";

import type { Route } from "./+types/home";
import { bannersQuery, homeContentQuery, latestPostsQuery } from "~/api/queries/content";
import { productsQuery } from "~/api/queries/catalog";
import { HeroPhoto } from "~/components/home/HeroPhoto";
import { ProductCard } from "~/components/product/ProductCard";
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

const FEATURED = { page: 1, page_size: 8, sort: "best_selling" } as const;

// SSR pattern (coding_style.md): prefetch into a per-request QueryClient. A failing
// section just stays out; the page never 500s because one list is down.
export async function loader() {
  const queryClient = new QueryClient();
  await Promise.allSettled([
    queryClient.prefetchQuery(productsQuery(FEATURED)),
    queryClient.prefetchQuery(bannersQuery()),
    queryClient.prefetchQuery(latestPostsQuery(3)),
    queryClient.prefetchQuery(homeContentQuery()),
  ]);
  return { dehydratedState: dehydrate(queryClient) };
}

const primary =
  "inline-flex min-h-12 items-center rounded-full bg-sun-400 px-7 font-semibold text-navy-900 transition-transform hover:bg-sun-500 active:scale-[0.98] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-900";

// The hooks live below the boundary: a useQuery beside it runs before it hydrates the
// prefetched data, so on the server it would render every section empty.
export default function Home({ loaderData }: Route.ComponentProps) {
  return (
    <HydrationBoundary state={loaderData.dehydratedState}>
      <HomeSections />
    </HydrationBoundary>
  );
}

function HomeSections() {
  const featured = useQuery(productsQuery(FEATURED)).data?.items ?? [];
  const promo = (useQuery(bannersQuery()).data ?? []).find((b) => b.placement === "promo");
  const posts = useQuery(latestPostsQuery(3)).data?.items ?? [];
  const home = useQuery(homeContentQuery()).data;

  return (
    <>
      {/* 1. Hero: one idea, one action. */}
      <section className="hero-wave">
        <div className="mx-auto flex max-w-6xl flex-col items-center px-4 pt-16 pb-12 text-center md:pt-24 md:pb-16">
          <h1 className="text-display max-w-3xl text-navy-900">{t.home.title}</h1>
          <p className="mt-5 max-w-xl text-lg text-muted md:text-xl">{t.home.lead}</p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-5">
            <Link to="/belanja" className={primary}>
              {t.home.cta}
            </Link>
          </div>
          <HeroPhoto image={home?.hero_image ?? null} alt={home?.hero_alt ?? ""} />
          <ul className="mt-12 grid w-full max-w-3xl gap-3 sm:grid-cols-2">
            {(
              [
                ["/belanja?jenis=dog", t.home.forDog, t.home.forDogLead],
                ["/belanja?jenis=cat", t.home.forCat, t.home.forCatLead],
              ] as const
            ).map(([to, title, lead]) => (
              <li key={to}>
                <Link
                  to={to}
                  className="lift flex min-h-32 flex-col justify-end rounded-card bg-white p-6 text-left"
                >
                  <span className="font-display text-2xl text-navy-900">{title}</span>
                  <span className="text-muted">{lead}</span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* 2. Featured products. */}
      {featured.length > 0 ? (
        <section className="mx-auto max-w-6xl px-4 py-16 md:py-24">
          <div className="mb-8 flex items-end justify-between gap-4">
            <h2 className="text-headline text-navy-900">{t.home.featured}</h2>
            <Link
              to="/belanja?sort=best_selling"
              className="min-h-11 py-2 font-medium text-navy-700 underline-offset-4 hover:underline"
            >
              {t.home.seeAll} ›
            </Link>
          </div>
          <ul className="grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
            {featured.map((p) => (
              <li key={p.id}>
                <ProductCard product={p} />
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {/* 3. Promo: only when staff publish one (A11). */}
      {promo ? (
        <section className="band">
          <div className="mx-auto grid max-w-6xl items-center gap-8 px-4 py-16 md:grid-cols-2 md:py-24">
            <div>
              <h2 className="text-headline text-navy-900">{promo.title}</h2>
              {promo.subtitle ? <p className="mt-4 text-lg text-muted">{promo.subtitle}</p> : null}
              {promo.link_url ? (
                <Link to={promo.link_url} className={`${primary} mt-8`}>
                  {promo.cta_label || t.home.seeAll}
                </Link>
              ) : null}
            </div>
            <img
              src={promo.image.src}
              srcSet={Object.entries(promo.image.urls)
                .sort(([a], [b]) => Number(a) - Number(b))
                .map(([w, u]) => `${u} ${w}w`)
                .join(", ")}
              sizes="(min-width: 768px) 50vw, 100vw"
              alt={promo.image.alt || promo.title}
              width={800}
              height={600}
              loading="lazy"
              className="aspect-[4/3] w-full rounded-card object-cover"
            />
          </div>
        </section>
      ) : null}

      {/* 4. Why here: four plain facts. */}
      <section className={promo ? "mx-auto max-w-6xl px-4 py-16 md:py-24" : "band"}>
        <div className={promo ? "" : "mx-auto max-w-6xl px-4 py-16 md:py-24"}>
          <h2 className="text-headline mb-10 text-navy-900">{t.home.why}</h2>
          <ul className="grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
            {t.home.whyItems.map((item) => (
              <li key={item.title}>
                <h3 className="text-xl text-navy-900">{item.title}</h3>
                <p className="mt-2 text-muted">{item.text}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {/* 5. Latest posts. */}
      {posts.length > 0 ? (
        <section className="mx-auto max-w-6xl px-4 py-16 md:py-24">
          <div className="mb-8 flex items-end justify-between gap-4">
            <h2 className="text-headline text-navy-900">{t.home.latest}</h2>
            <Link
              to="/blog"
              className="min-h-11 py-2 font-medium text-navy-700 underline-offset-4 hover:underline"
            >
              {t.home.allPosts} ›
            </Link>
          </div>
          <ul className="grid gap-5 md:grid-cols-3">
            {posts.map((post) => (
              <li key={post.id}>
                <Link
                  to={`/blog/${post.slug}`}
                  className="lift block overflow-hidden rounded-card bg-card"
                >
                  {post.cover ? (
                    <img
                      src={post.cover.src}
                      alt={post.cover.alt || post.title}
                      width={800}
                      height={500}
                      loading="lazy"
                      className="aspect-[8/5] w-full object-cover"
                    />
                  ) : null}
                  <div className="p-5">
                    <h3 className="text-xl text-navy-900">{post.title}</h3>
                    <p className="mt-2 line-clamp-3 text-muted">{post.excerpt}</p>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </>
  );
}
