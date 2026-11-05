import { useMutation, useQuery, useQueryClient, type QueryKey } from "@tanstack/react-query";

import { isHttpResponse } from "~/api/client";
import type { ErrorResponse } from "~/api/generated/api";
import { ta } from "~/i18n/admin";
import { isFieldError } from "~/lib/apiFieldErrors";
import { useSession } from "~/stores/session";
import { toast } from "~/stores/toast";

/** The API's message is already Bahasa Indonesia; fall back to a generic one. */
export function errorMessage(err: unknown): string {
  if (isHttpResponse<unknown, ErrorResponse>(err)) {
    const msg = err.error?.error?.message;
    if (msg && err.status !== 422) return msg;
    if (err.status === 422) {
      // Pydantic's own text is English and technical; name the field instead.
      const details = err.error?.error?.details as { errors?: { loc?: unknown[] }[] } | undefined;
      const loc = details?.errors?.[0]?.loc?.slice(1).join(".");
      if (loc) return ta.invalidField(loc);
      if (msg && err.error?.error?.code !== "VALIDATION_ERROR") return msg;
    }
  }
  return ta.error;
}

export const adminKey = (...parts: unknown[]): QueryKey => ["admin", ...parts];

/** Admin data is only fetched with a session, never during SSR (D2). */
export function useAdminQuery<T>(key: QueryKey, fn: () => Promise<T>, enabled = true) {
  const authed = useSession((s) => s.status === "authenticated");
  return useQuery({ queryKey: key, queryFn: fn, enabled: authed && enabled, retry: false });
}

/**
 * A write that toasts its result and refreshes the given keys (exact prefixes).
 *
 * `fieldErrors`: the form shows validation errors under its fields (N9, useFormErrors), so no toast.
 * `silentErrors`: the caller shows every error itself.
 */
export function useAdminMutation<V, R>(
  fn: (vars: V) => Promise<R>,
  opts: {
    invalidate?: QueryKey[];
    ok?: string | ((r: R) => string) | false;
    fieldErrors?: boolean;
    silentErrors?: boolean;
  } = {},
) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: async (result) => {
      await Promise.all((opts.invalidate ?? []).map((k) => qc.invalidateQueries({ queryKey: k })));
      if (opts.ok !== false)
        toast.ok(typeof opts.ok === "function" ? opts.ok(result) : (opts.ok ?? ta.saved));
    },
    onError: (err) => {
      if (opts.silentErrors || (opts.fieldErrors && isFieldError(err))) return;
      toast.error(errorMessage(err));
    },
  });
}
