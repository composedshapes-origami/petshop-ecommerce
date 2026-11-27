import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useState, useSyncExternalStore } from "react";

import type { PushDeviceRead } from "~/api/generated/api";
import {
  pushKeys,
  useDeletePushEndpoint,
  usePushConfig,
  usePushDevices,
  useSavePushSubscription,
} from "~/api/queries/push";
import {
  PushBlockedError,
  currentSubscription,
  deviceKey,
  deviceLabel,
  permissionState,
  pushSupport,
  subscribe,
  unsubscribe,
  type PushPermission,
  type PushSupport,
} from "~/lib/push";

export type Audience = "customer" | "staff";

const noSubscribe = () => () => undefined;
/** The shop's categories; every other one is a staff event (A23). */
const CUSTOMER_SIDE = new Set(["orders", "promo"]);
const unsupported = () => "unsupported" as const;

/**
 * This browser's push state for the shop (P8, P9) and the admin (A23). Reads state
 * on mount; asks for permission only in `enable()`, which buttons call on click.
 */
export function usePushDevice(audience: Audience) {
  const queryClient = useQueryClient();
  const config = usePushConfig();
  const devices = usePushDevices();
  const save = useSavePushSubscription();
  const removeEndpoint = useDeletePushEndpoint();
  // Browser facts, read on the client only ("unsupported" while server-rendering).
  const support = useSyncExternalStore<PushSupport>(noSubscribe, pushSupport, unsupported);
  const [, rereadPermission] = useState(0);
  const permission = useSyncExternalStore<PushPermission>(
    noSubscribe,
    permissionState,
    unsupported,
  );
  const [key, setKey] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    void currentSubscription()
      .then(async (sub) => setKey(sub ? await deviceKey(sub.endpoint) : null))
      .catch(() => setKey(null));
  }, []);

  const device: PushDeviceRead | null =
    (key && devices.data?.find((d) => d.device_key === key)) || null;
  const on = device !== null && !device.disabled;

  /** Click only: this is where the browser's permission prompt appears. */
  const enable = useCallback(
    async (categories?: string[]) => {
      const publicKey = config.data?.public_key;
      if (!publicKey) return;
      setBusy(true);
      setFailed(false);
      try {
        const sub = await subscribe(publicKey);
        await save.mutateAsync({
          ...sub,
          audience,
          categories: categories ?? null,
          device_label: deviceLabel(navigator.userAgent),
        });
        setKey(await deviceKey(sub.endpoint));
      } catch (err) {
        if (!(err instanceof PushBlockedError)) setFailed(true);
      } finally {
        rereadPermission((n) => n + 1);
        setBusy(false);
      }
    },
    [audience, config.data?.public_key, save],
  );

  /** Change this device's categories (it must already be on). */
  const setCategories = useCallback(
    async (categories: string[]) => {
      const sub = await currentSubscription();
      const json = sub?.toJSON();
      if (!json?.endpoint || !json.keys?.p256dh || !json.keys.auth) return;
      // The switch moves at once; the server's answer (or a refetch on error) settles it.
      const thisKey = await deviceKey(json.endpoint);
      queryClient.setQueryData<PushDeviceRead[]>(pushKeys.devices(), (old) =>
        old?.map((d) =>
          d.device_key === thisKey
            ? {
                ...d,
                categories: [
                  ...d.categories.filter((c) => CUSTOMER_SIDE.has(c) === (audience === "staff")),
                  ...categories,
                ],
              }
            : d,
        ),
      );
      setBusy(true);
      try {
        await save.mutateAsync({
          endpoint: json.endpoint,
          keys: { p256dh: json.keys.p256dh, auth: json.keys.auth },
          audience,
          categories,
        });
      } catch {
        setFailed(true);
        void queryClient.invalidateQueries({ queryKey: pushKeys.devices() });
      } finally {
        setBusy(false);
      }
    },
    [audience, save, queryClient],
  );

  /** Off for this browser: the browser forgets the subscription and so does the server. */
  const disable = useCallback(async () => {
    setBusy(true);
    try {
      const endpoint = await unsubscribe();
      if (endpoint) await removeEndpoint.mutateAsync(endpoint);
      setKey(null);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }, [removeEndpoint]);

  return {
    enabled: config.data?.enabled === true,
    config: config.data,
    devices: devices.data ?? [],
    device,
    deviceKey: key,
    on,
    support,
    permission,
    blocked: permission === "denied",
    busy,
    failed,
    enable,
    setCategories,
    disable,
  };
}

export { PushBlockedError };
