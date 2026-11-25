import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { unsubscribe } from "~/lib/push";
import { useSession } from "~/stores/session";

import { api } from "../client";
import type { MeRead, TokenRead } from "../generated/api";

export const authKeys = {
  all: ["auth"] as const,
  me: () => [...authKeys.all, "me"] as const,
};

/** The logged-in user. Only runs once a session exists. */
export function useMe() {
  const status = useSession((s) => s.status);
  return useQuery({
    queryKey: authKeys.me(),
    queryFn: () => api.auth.authMe(),
    enabled: status === "authenticated",
    staleTime: 60_000,
  });
}

/** `admin` is sent only by /admin/masuk (D25). */
export type LoginScope = "shop" | "admin";

export function useRequestLoginCode(scope: LoginScope = "shop") {
  return useMutation({
    mutationFn: (email: string) => api.auth.authRequestCode({ email, scope }),
  });
}

export function useVerifyLoginCode(scope: LoginScope = "shop") {
  const queryClient = useQueryClient();
  const signIn = useSession((s) => s.signIn);
  return useMutation({
    mutationFn: (input: { email: string; code: string }) =>
      api.auth.authVerify({ ...input, scope }),
    onSuccess: (data: TokenRead) => {
      signIn(data.access_token);
      queryClient.removeQueries({ queryKey: ["admin"] });
      queryClient.removeQueries({ queryKey: ["brand", "admin"] });
      queryClient.setQueryData<MeRead>(authKeys.me(), data.user);
    },
  });
}

export function useLogout() {
  const queryClient = useQueryClient();
  const signOut = useSession((s) => s.signOut);
  return useMutation({
    mutationFn: async () => {
      // This device stops getting push: the server row and the browser's subscription (D46).
      const endpoint = await unsubscribe().catch(() => null);
      return api.auth.authLogout(endpoint ? { push_endpoint: endpoint } : null);
    },
    onSettled: () => {
      signOut();
      // Everything, not just auth: the next person on this browser must not see cached admin data.
      queryClient.clear();
    },
  });
}
