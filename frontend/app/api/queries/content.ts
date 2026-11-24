import { queryOptions } from "@tanstack/react-query";

import { api } from "../client";

export const contentKeys = {
  all: ["content"] as const,
  banners: () => [...contentKeys.all, "banners"] as const,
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
