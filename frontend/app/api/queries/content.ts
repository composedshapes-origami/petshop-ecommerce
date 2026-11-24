import { queryOptions } from "@tanstack/react-query";

import { api } from "../client";
import type { ContentListPostsParams } from "../generated/api";

export type BlogQuery = ContentListPostsParams;

export const contentKeys = {
  all: ["content"] as const,
  banners: () => [...contentKeys.all, "banners"] as const,
  home: () => [...contentKeys.all, "home"] as const,
  faqs: () => [...contentKeys.all, "faqs"] as const,
  page: (slug: string) => [...contentKeys.all, "page", slug] as const,
  settings: () => [...contentKeys.all, "settings"] as const,
  posts: (page: number, tag: string | null) => [...contentKeys.all, "posts", page, tag] as const,
  blog: (q: BlogQuery) => [...contentKeys.all, "blog", q] as const,
  post: (slug: string) => [...contentKeys.all, "post", slug] as const,
  blogFacets: () => [...contentKeys.all, "blog-facets"] as const,
};

export const bannersQuery = () =>
  queryOptions({
    queryKey: contentKeys.banners(),
    queryFn: () => api.content.contentListBanners(),
  });

/** Beranda content from A11: the hero photo and its alt text. */
export const homeContentQuery = () =>
  queryOptions({ queryKey: contentKeys.home(), queryFn: () => api.content.contentGetHome() });

export const latestPostsQuery = (n = 3) =>
  queryOptions({
    queryKey: contentKeys.posts(1, `latest-${n}`),
    queryFn: () => api.content.contentListPosts({ page: 1, page_size: n }),
  });

export const faqsQuery = () =>
  queryOptions({ queryKey: contentKeys.faqs(), queryFn: () => api.content.contentListFaqs() });

export const pageQuery = (slug: string) =>
  queryOptions({
    queryKey: contentKeys.page(slug),
    queryFn: () => api.content.contentGetPage({ slug }),
  });

export const storeSettingsQuery = () =>
  queryOptions({
    queryKey: contentKeys.settings(),
    queryFn: () => api.content.contentGetSettings(),
    staleTime: 60_000,
  });

export const blogQuery = (q: BlogQuery) =>
  queryOptions({ queryKey: contentKeys.blog(q), queryFn: () => api.content.contentListPosts(q) });

export const postQuery = (slug: string) =>
  queryOptions({
    queryKey: contentKeys.post(slug),
    queryFn: () => api.content.contentGetPost({ slug }),
  });

export const blogFacetsQuery = () =>
  queryOptions({
    queryKey: contentKeys.blogFacets(),
    queryFn: () => api.content.contentGetBlogFacets(),
  });
