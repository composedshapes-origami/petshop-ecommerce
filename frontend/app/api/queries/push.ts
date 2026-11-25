import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "../client";
import type { PushSubscriptionIn } from "../generated/api";
import { useSession } from "~/stores/session";

/** Push notifications for the logged-in user's own devices (R27, D46). */
export const pushKeys = {
  config: () => ["push", "config"] as const,
  devices: () => ["push", "devices"] as const,
};

/** Public: is push on, the VAPID public key and the customer categories. */
export function usePushConfig() {
  return useQuery({
    queryKey: pushKeys.config(),
    queryFn: () => api.push.pushGetConfig(),
    staleTime: 5 * 60_000,
    enabled: typeof window !== "undefined",
  });
}

export function usePushDevices() {
  const authed = useSession((s) => s.status === "authenticated");
  return useQuery({
    queryKey: pushKeys.devices(),
    queryFn: () => api.push.pushListSubscriptions(),
    enabled: authed,
  });
}

function useRefreshDevices() {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries({ queryKey: pushKeys.devices() });
}

export function useSavePushSubscription() {
  const refresh = useRefreshDevices();
  return useMutation({
    mutationFn: (body: PushSubscriptionIn) => api.push.pushSaveSubscription(body),
    onSuccess: refresh,
  });
}

export function useDeletePushEndpoint() {
  const refresh = useRefreshDevices();
  return useMutation({
    mutationFn: (endpoint: string) => api.push.pushDeleteSubscription({ endpoint }),
    onSettled: refresh,
  });
}

export function useDeletePushDevice() {
  const refresh = useRefreshDevices();
  return useMutation({
    mutationFn: (deviceId: string) => api.push.pushDeleteDevice({ deviceId }),
    onSettled: refresh,
  });
}
