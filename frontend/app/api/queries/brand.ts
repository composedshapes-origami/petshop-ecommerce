import { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { useSession } from "~/stores/session";

import { api } from "../client";
import type { BrandAdminRead, BrandData, BrandPublicRead } from "../generated/api";

export const brandKeys = {
  all: ["brand"] as const,
  published: () => [...brandKeys.all, "published"] as const,
  admin: () => [...brandKeys.all, "admin"] as const,
  versions: () => [...brandKeys.all, "admin", "versions"] as const,
};

/** Public: the published brand. Null if the API is down (render theme.css defaults). */
export async function fetchPublishedBrand(): Promise<BrandPublicRead | null> {
  try {
    return await api.brand.brandGet();
  } catch (err) {
    console.error("brand: falling back to defaults", err);
    return null;
  }
}

export const publishedBrandQuery = () =>
  queryOptions({ queryKey: brandKeys.published(), queryFn: fetchPublishedBrand });

/** Admin (A17): published, draft and defaults. Needs `view` on `branding`. */
export function useAdminBrand(enabled = true) {
  const status = useSession((s) => s.status);
  return useQuery({
    queryKey: brandKeys.admin(),
    queryFn: () => api.adminBranding.adminBrandingGet(),
    enabled: enabled && status === "authenticated",
    retry: false,
  });
}

export function useBrandVersions() {
  const status = useSession((s) => s.status);
  return useQuery({
    queryKey: brandKeys.versions(),
    queryFn: () => api.adminBranding.adminBrandingList(),
    enabled: status === "authenticated",
  });
}

/** Every admin mutation ends with fresh admin data; publish also refreshes the public brand. */
function useBrandMutation<TVars>(fn: (vars: TVars) => Promise<unknown>, publishes = false) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: brandKeys.admin() });
      if (publishes) await queryClient.invalidateQueries({ queryKey: brandKeys.published() });
    },
  });
}

export const useSaveBrandDraft = () =>
  useBrandMutation((data: BrandData) => api.adminBranding.adminBrandingUpdate(data));
export const useDiscardBrandDraft = () =>
  useBrandMutation(() => api.adminBranding.adminBrandingDelete());
export const usePublishBrand = () =>
  useBrandMutation(() => api.adminBranding.adminBrandingPublish(), true);
export const useRestoreBrandVersion = () =>
  useBrandMutation((versionId: string) => api.adminBranding.adminBrandingRestore({ versionId }));
export const useResetBrand = () => useBrandMutation(() => api.adminBranding.adminBrandingReset());

export type { BrandAdminRead };
