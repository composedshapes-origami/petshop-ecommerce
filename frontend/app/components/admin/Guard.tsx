import type { ReactNode } from "react";

import { ta } from "~/i18n/admin";
import { usePermissions, type Action } from "~/lib/admin/permissions";

/**
 * Hides a page or control the user can't use (D26). Pages pass `page` to get a
 * message instead of nothing. The API refuses the request anyway (D20).
 */
export function Can({
  section,
  action = "list",
  superOnly,
  page,
  children,
}: {
  section?: string;
  action?: Action;
  superOnly?: boolean;
  page?: boolean;
  children: ReactNode;
}) {
  const { can, isSuper, ready } = usePermissions();
  if (!ready) return null;
  const ok = superOnly ? isSuper : section ? can(section, action) : true;
  if (ok) return <>{children}</>;
  return page ? (
    <p className="rounded-md bg-zinc-100 px-4 py-6 text-sm text-zinc-600">{ta.noAccess}</p>
  ) : null;
}
