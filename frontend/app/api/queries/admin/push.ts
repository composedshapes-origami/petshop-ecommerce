import { api } from "~/api/client";
import type { PushBroadcastIn, PushTestIn } from "~/api/generated/api";

import { adminKey, useAdminMutation, useAdminQuery } from "./common";

export const pushAdminKeys = {
  events: () => adminKey("notifikasi", "events"),
  broadcasts: () => adminKey("content", "push"),
};

/** A23: events for the sections this staff member can List (R27, D46). */
export const useStaffPushEvents = () =>
  useAdminQuery(pushAdminKeys.events(), () => api.adminNotifications.adminNotificationsEvents());

export const useSendTestPush = () =>
  useAdminMutation((body: PushTestIn) => api.adminNotifications.adminNotificationsTest(body), {
    ok: "Notifikasi tes dikirim. Cek perangkat ini sebentar lagi.",
  });

/** A24 broadcasts (key `content`). */
export const usePushBroadcasts = () =>
  useAdminQuery(pushAdminKeys.broadcasts(), () =>
    api.adminPushBroadcasts.adminPushBroadcastsList(),
  );

export const useCreatePushBroadcast = () =>
  useAdminMutation(
    (body: PushBroadcastIn) => api.adminPushBroadcasts.adminPushBroadcastsCreate(body),
    { fieldErrors: true, invalidate: [pushAdminKeys.broadcasts()], ok: "Broadcast disimpan." },
  );

export const useCancelPushBroadcast = () =>
  useAdminMutation(
    (id: string) => api.adminPushBroadcasts.adminPushBroadcastsCancel({ broadcastId: id }),
    { invalidate: [pushAdminKeys.broadcasts()], ok: "Broadcast dibatalkan." },
  );
