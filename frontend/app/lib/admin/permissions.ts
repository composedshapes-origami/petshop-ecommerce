import { useMe } from "~/api/queries/auth";

export type Action = "list" | "view" | "create" | "update" | "delete" | "export";
export type SuperSection = "users" | "roles" | "activity";

/**
 * What the current staff member may do, from /auth/me (D26). This only shows or
 * hides controls. The API checks every request again (D20).
 */
export function usePermissions() {
  const me = useMe();
  const isSuper = me.data?.is_superadmin === true;
  const perms = me.data?.permissions ?? {};
  const can = (section: string, action: Action = "list"): boolean =>
    isSuper || (perms[section]?.includes(action) ?? false);
  const isStaff =
    isSuper || (me.data?.staff_status === "active" && (me.data?.roles.length ?? 0) > 0);
  return { me, can, isSuper, isStaff, ready: me.isSuccess };
}
