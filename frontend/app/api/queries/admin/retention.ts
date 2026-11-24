import { api } from "~/api/client";
import type { RetentionUpdate } from "~/api/generated/api";

import { adminKey, useAdminMutation, useAdminQuery } from "./common";

export const retentionKeys = { all: () => adminKey("retention") };

/** A20 data retention (R25). SUPERADMIN only. */
export const useRetention = () =>
  useAdminQuery(retentionKeys.all(), () => api.adminRetention.adminRetentionGet());

export const useUpdateRetention = () =>
  useAdminMutation((body: RetentionUpdate) => api.adminRetention.adminRetentionUpdate(body), {
    fieldErrors: true,
    invalidate: [retentionKeys.all()],
    ok: "Masa simpan data diperbarui.",
  });
