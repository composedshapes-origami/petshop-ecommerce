import { api } from "~/api/client";
import type {
  AdminActivityListParams,
  MenuNodeIn,
  RoleCreate,
  RoleGrants,
  RoleUpdate,
  StaffCreate,
  StaffUpdate,
} from "~/api/generated/api";
import { clean } from "~/lib/admin/filters";

import { adminKey, useAdminMutation, useAdminQuery } from "./common";

type MenuKey = "header" | "footer" | "admin";

export const useMenu = (menuKey: MenuKey) =>
  useAdminQuery(adminKey("menus", menuKey), () => api.adminMenus.adminMenusGet({ menuKey }));
export const useSaveMenu = (menuKey: MenuKey) =>
  useAdminMutation(
    (nodes: MenuNodeIn[]) => api.adminMenus.adminMenusUpdate({ menuKey }, { nodes }),
    {
      invalidate: [adminKey("sidebar")],
      ok: "Menu tersimpan.",
    },
  );

export const usePermissionList = () =>
  useAdminQuery(adminKey("permissions"), () => api.adminRoles.adminRolesListPermissions());
export const useRoles = () =>
  useAdminQuery(adminKey("roles"), () => api.adminRoles.adminRolesList());
export const useRole = (id: string) =>
  useAdminQuery(adminKey("roles", id), () => api.adminRoles.adminRolesGet({ roleId: id }));
export const useGrants = (id: string) =>
  useAdminQuery(adminKey("roles", id, "grants"), () =>
    api.adminRoles.adminRolesGetGrants({ roleId: id }),
  );

export const useCreateRole = () =>
  useAdminMutation((b: RoleCreate) => api.adminRoles.adminRolesCreate(b), {
    fieldErrors: true,
    invalidate: [adminKey("roles")],
    ok: "Peran dibuat.",
  });
export const useUpdateRole = () =>
  useAdminMutation(
    ({ id, body }: { id: string; body: RoleUpdate }) =>
      api.adminRoles.adminRolesUpdate({ roleId: id }, body),
    { fieldErrors: true, invalidate: [adminKey("roles")] },
  );
export const useDeleteRole = () =>
  useAdminMutation((id: string) => api.adminRoles.adminRolesDelete({ roleId: id }), {
    invalidate: [adminKey("roles")],
    ok: "Peran dihapus.",
  });
export const useSetGrants = (id: string) =>
  useAdminMutation((b: RoleGrants) => api.adminRoles.adminRolesSetGrants({ roleId: id }, b), {
    invalidate: [adminKey("sidebar")],
    ok: "Izin tersimpan.",
  });

export const useStaff = () =>
  useAdminQuery(adminKey("users"), () => api.adminUsers.adminUsersList());
export const useAddStaff = () =>
  useAdminMutation((b: StaffCreate) => api.adminUsers.adminUsersCreate(b), {
    fieldErrors: true,
    invalidate: [adminKey("users"), adminKey("roles")],
    ok: "Staf ditambahkan. Email pemberitahuan dikirim.",
  });
export const useUpdateStaff = () =>
  useAdminMutation(
    ({ id, body }: { id: string; body: StaffUpdate }) =>
      api.adminUsers.adminUsersUpdate({ userId: id }, body),
    { fieldErrors: true, invalidate: [adminKey("users"), adminKey("roles")] },
  );
export const useRemoveStaff = () =>
  useAdminMutation((id: string) => api.adminUsers.adminUsersDelete({ userId: id }), {
    invalidate: [adminKey("users"), adminKey("roles")],
    ok: "Akses admin dicabut.",
  });

export const useActivity = (f: AdminActivityListParams) =>
  useAdminQuery(adminKey("activity", f), () => api.adminActivity.adminActivityList(clean(f)));
