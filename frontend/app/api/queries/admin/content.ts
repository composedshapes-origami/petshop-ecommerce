import { api } from "~/api/client";
import type {
  AdminContentListPostsParams,
  BannerIn,
  BlogPostIn,
  FaqIn,
  PageIn,
  StoreSettingsData,
} from "~/api/generated/api";
import { clean } from "~/lib/admin/filters";

import { adminKey, useAdminMutation, useAdminQuery } from "./common";

const k = {
  banners: () => adminKey("content", "banners"),
  posts: () => adminKey("content", "posts"),
  faqs: () => adminKey("content", "faqs"),
  pages: () => adminKey("content", "pages"),
  settings: () => adminKey("content", "settings"),
};

export const useBanners = () =>
  useAdminQuery(k.banners(), () => api.adminContent.adminContentListBanners());
export const useSaveBanner = () =>
  useAdminMutation(
    ({ id, body }: { id: string | null; body: BannerIn }) =>
      id
        ? api.adminContent.adminContentUpdateBanner({ bannerId: id }, body)
        : api.adminContent.adminContentCreateBanner(body),
    { fieldErrors: true, invalidate: [k.banners()] },
  );
export const useDeleteBanner = () =>
  useAdminMutation((id: string) => api.adminContent.adminContentDeleteBanner({ bannerId: id }), {
    invalidate: [k.banners()],
    ok: "Banner dihapus.",
  });

export const usePosts = (f: AdminContentListPostsParams) =>
  useAdminQuery([...k.posts(), f], () => api.adminContent.adminContentListPosts(clean(f)));
export const usePost = (id: string | undefined) =>
  useAdminQuery(
    [...k.posts(), "detail", id],
    () => api.adminContent.adminContentGetPost({ postId: id ?? "" }),
    !!id,
  );
export const useSavePost = () =>
  useAdminMutation(
    ({ id, body }: { id: string | null; body: BlogPostIn }) =>
      id
        ? api.adminContent.adminContentUpdatePost({ postId: id }, body)
        : api.adminContent.adminContentCreatePost(body),
    { fieldErrors: true, invalidate: [k.posts()] },
  );
export const useDeletePost = () =>
  useAdminMutation((id: string) => api.adminContent.adminContentDeletePost({ postId: id }), {
    invalidate: [k.posts()],
    ok: "Artikel dihapus.",
  });

export const useFaqs = () => useAdminQuery(k.faqs(), () => api.adminContent.adminContentListFaqs());
export const useSaveFaq = () =>
  useAdminMutation(
    ({ id, body }: { id: string | null; body: FaqIn }) =>
      id
        ? api.adminContent.adminContentUpdateFaq({ faqId: id }, body)
        : api.adminContent.adminContentCreateFaq(body),
    { fieldErrors: true, invalidate: [k.faqs()] },
  );
export const useDeleteFaq = () =>
  useAdminMutation((id: string) => api.adminContent.adminContentDeleteFaq({ faqId: id }), {
    invalidate: [k.faqs()],
    ok: "FAQ dihapus.",
  });

export const usePages = () =>
  useAdminQuery(k.pages(), () => api.adminContent.adminContentListPages());
export const useSavePage = () =>
  useAdminMutation(
    ({ id, body }: { id: string | null; body: PageIn }) =>
      id
        ? api.adminContent.adminContentUpdatePage({ pageId: id }, body)
        : api.adminContent.adminContentCreatePage(body),
    { fieldErrors: true, invalidate: [k.pages()] },
  );
export const useDeletePage = () =>
  useAdminMutation((id: string) => api.adminContent.adminContentDeletePage({ pageId: id }), {
    invalidate: [k.pages()],
    ok: "Halaman dihapus.",
  });

export const useStoreSettings = () =>
  useAdminQuery(k.settings(), () => api.adminContent.adminContentGetSettings());
/** A11: does Midtrans accept our server key, and why did it last refuse a payment? */
export const useCheckPayment = () =>
  useAdminMutation(() => api.adminContent.adminContentCheckPayment(), { ok: false });

export const useSaveSettings = () =>
  useAdminMutation((body: StoreSettingsData) => api.adminContent.adminContentUpdateSettings(body), {
    fieldErrors: true,
    invalidate: [k.settings()],
  });
