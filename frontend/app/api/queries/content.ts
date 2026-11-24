import { queryOptions } from "@tanstack/react-query";

import { api } from "../client";

export const contentKeys = {
  all: ["content"] as const,
  banners: () => [...contentKeys.all, "banners"] as const,
  faqs: () => [...contentKeys.all, "faqs"] as const,
  page: (slug: string) => [...contentKeys.all, "page", slug] as const,
  settings: () => [...contentKeys.all, "settings"] as const,
  posts: (page: number, tag: string | null) => [...contentKeys.all, "posts", page, tag] as const,
};

export const bannersQuery = () =>
  queryOptions({
    queryKey: contentKeys.banners(),
    queryFn: () => api.content.contentListBanners(),
  });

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
