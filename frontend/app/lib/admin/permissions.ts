import { useMe } from "~/api/queries/auth";

export type Action = "list" | "view" | "create" | "update" | "delete" | "export";
export type SuperSection = "users" | "roles" | "activity" | "settings";

/**
 * What the current staff member may do, from /auth/me (D26). This only shows or
 * hides controls. The API checks every request again (D20).
 */
export function usePermissions() {
  const me = useMe();
  // Only a session from /admin/masuk opens the admin (D25).
  const adminSession = me.data?.admin_session === true;
  const isSuper = adminSession && me.data?.is_superadmin === true;
  const perms = me.data?.permissions ?? {};
  const can = (section: string, action: Action = "list"): boolean =>
    isSuper || (perms[section]?.includes(action) ?? false);
  const isStaff =
    isSuper ||
    (adminSession && me.data?.staff_status === "active" && (me.data?.roles.length ?? 0) > 0);
  /** Staff who are logged in on the shop: send them to /admin/masuk, not a 404. */
  const needsAdminLogin =
    !adminSession &&
    (me.data?.is_superadmin === true || (me.data?.staff_status ?? "none") !== "none");
  return { me, can, isSuper, isStaff, needsAdminLogin, ready: me.isSuccess };
}
