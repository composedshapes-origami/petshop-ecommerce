import { dehydrate, HydrationBoundary, QueryClient, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { data, Link } from "react-router";

import type { Route } from "./+types/blog-post";
import { isHttpResponse } from "~/api/client";
import { blogQuery, postQuery } from "~/api/queries/content";
import { PageHero } from "~/components/layout/PageHero";
import { JsonLd } from "~/components/ui/JsonLd";
import { MediaImage } from "~/components/ui/MediaImage";
import { RichHtml } from "~/components/ui/RichHtml";
import { t } from "~/i18n/id";
import { formatDate } from "~/lib/formatDate";
import { storeNameFrom } from "~/lib/meta";

export async function loader({ params, request }: Route.LoaderArgs) {
  const queryClient = new QueryClient();
  try {
    await queryClient.fetchQuery(postQuery(params.slug));
  } catch (err) {
    if (isHttpResponse(err) && err.status === 404) throw data(null, { status: 404 });
    throw err;
  }
  await queryClient.prefetchQuery(blogQuery({ page: 1, page_size: 4 }));
  return { dehydratedState: dehydrate(queryClient), origin: new URL(request.url).origin };
}

export function meta({ matches, loaderData, params }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  const post = loaderData?.dehydratedState.queries.find((q) => q.queryKey[1] === "post")?.state
    .data as
    | {
        title: string;
        excerpt: string;
        seo_title: string | null;
        meta_description: string | null;
        cover: { src: string } | null;
      }
    | undefined;
  if (!post) return [{ title: `${t.blog.notFound} | ${store}` }];
  const title = post.seo_title || post.title;
  const description = post.meta_description || post.excerpt;
  return [
    { title: `${title} | ${store}` },
    { name: "description", content: description },
    { tagName: "link", rel: "canonical", href: `${loaderData?.origin}/blog/${params.slug}` },
    { property: "og:type", content: "article" },
    { property: "og:title", content: title },
    { property: "og:description", content: description },
    ...(post.cover ? [{ property: "og:image", content: post.cover.src }] : []),
  ];
}

// The hooks live below the boundary: a useQuery beside it runs before it hydrates the
// prefetched data, so on the server it would render the page empty.
export default function BlogPost(props: Route.ComponentProps) {
  return (
    <HydrationBoundary state={props.loaderData.dehydratedState}>
      <BlogPostView {...props} />
    </HydrationBoundary>
  );
}

function BlogPostView({ loaderData, params }: Route.ComponentProps) {
  const { data: post } = useQuery(postQuery(params.slug));
  const more = useQuery(blogQuery({ page: 1, page_size: 4 })).data?.items.filter(
    (p) => p.slug !== params.slug,
  );
  if (!post) return null;
  const url = `${loaderData.origin}/blog/${post.slug}`;

  return (
    <>
      <JsonLd
        data={{
          "@context": "https://schema.org",
          "@type": "BlogPosting",
          headline: post.title,
          description: post.excerpt || undefined,
          image: post.cover ? [post.cover.src] : undefined,
          datePublished: post.published_at ?? undefined,
          dateModified: post.updated_at,
          mainEntityOfPage: url,
        }}
      />
      <PageHero
        title={post.title}
        crumbs={[{ label: t.blog.title, to: "/blog" }, { label: post.title }]}
      />
      <article className="mx-auto max-w-3xl px-4 py-10 md:py-16">
        <p className="mb-6 text-center text-muted">
          {post.category ? (
            <Link
              to={`/blog?kategori=${encodeURIComponent(post.category)}`}
              className="underline-offset-2 hover:underline"
            >
              {post.category}
            </Link>
          ) : null}
          {post.category && post.published_at ? " · " : ""}
          {post.published_at ? t.blog.publishedOn(formatDate(post.published_at)) : ""}
        </p>
        {post.cover ? (
          <MediaImage
            media={post.cover}
            alt={post.title}
            sizes="(min-width: 768px) 768px, 100vw"
            priority
            className="mb-8 aspect-[8/5] w-full rounded-card object-cover"
          />
        ) : null}
        <RichHtml className="prose-petshop text-lg text-navy-700" html={post.body} />
        {post.tags.length > 0 ? (
          <ul className="mt-8 flex flex-wrap gap-2" aria-label={t.blog.tags}>
            {post.tags.map((tag) => (
              <li key={tag}>
                <Link
                  to={`/blog?tag=${encodeURIComponent(tag)}`}
                  className="inline-flex min-h-11 items-center rounded-full bg-card px-4 hover:bg-aqua-100"
                >
                  #{tag}
                </Link>
              </li>
            ))}
          </ul>
        ) : null}
        <ShareButtons url={url} title={post.title} />
      </article>

      {more && more.length > 0 ? (
        <section className="band">
          <div className="mx-auto max-w-6xl px-4 py-12 md:py-16">
            <h2 className="mb-6 text-2xl text-navy-900">{t.blog.latest}</h2>
            <ul className="grid gap-5 md:grid-cols-3">
              {more.slice(0, 3).map((p) => (
                <li key={p.id}>
                  <Link
                    to={`/blog/${p.slug}`}
                    className="lift block h-full rounded-card bg-white p-5"
                  >
                    <p className="text-sm text-muted">
                      {p.published_at ? formatDate(p.published_at) : ""}
                    </p>
                    <h3 className="mt-1 text-lg text-navy-900">{p.title}</h3>
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        </section>
      ) : null}
    </>
  );
}

function ShareButtons({ url, title }: { url: string; title: string }) {
  const [copied, setCopied] = useState(false);
  const u = encodeURIComponent(url);
  const text = encodeURIComponent(title);
  const link =
    "inline-flex min-h-11 items-center rounded-full border border-navy-900/30 px-4 font-medium text-navy-900 hover:bg-card";
  return (
    <div className="mt-10 border-t border-navy-900/10 pt-6">
      <p className="mb-3 font-semibold text-navy-900">{t.blog.share}</p>
      <div className="flex flex-wrap gap-2">
        <a
          className={link}
          href={`https://wa.me/?text=${text}%20${u}`}
          target="_blank"
          rel="noopener noreferrer"
        >
          {t.blog.shareWhatsapp}
        </a>
        <a
          className={link}
          href={`https://www.facebook.com/sharer/sharer.php?u=${u}`}
          target="_blank"
          rel="noopener noreferrer"
        >
          {t.blog.shareFacebook}
        </a>
        <a
          className={link}
          href={`https://twitter.com/intent/tweet?url=${u}&text=${text}`}
          target="_blank"
          rel="noopener noreferrer"
        >
          {t.blog.shareX}
        </a>
        <button
          type="button"
          className={link}
          onClick={() => {
            void navigator.clipboard
              ?.writeText(url)
              .then(() => setCopied(true))
              .catch(() => undefined);
          }}
        >
          {t.blog.copyLink}
        </button>
        <span role="status" className="inline-flex min-h-11 items-center text-sm text-green-800">
          {copied ? t.blog.copied : ""}
        </span>
      </div>
    </div>
  );
}
