import { useMemo, useRef, useState } from "react";
import { useParams } from "react-router";
import type { MenuNode } from "usednd-menu";

import type { RoleGrants } from "~/api/generated/api";
import {
  useGrants,
  useMenu,
  usePermissionList,
  useRole,
  useSetGrants,
} from "~/api/queries/admin/access";
import { errorMessage } from "~/api/queries/admin/common";
import { Can } from "~/components/admin/Guard";
import { accessTable, toMenuNodes, type ApiNode } from "~/components/admin/menus";
import { ErrorNote, Loading, PageHeader, Panel } from "~/components/admin/ui";

const SUPER_ONLY = new Set(["users", "roles", "activity", "settings"]);
type Code = keyof RoleGrants;

/** Admin menu nodes that can be granted (drops SUPERADMIN-only sections, D25-D27). */
function grantableTree(nodes: (ApiNode & { permission_key?: string | null })[]): ApiNode[] {
  const out: ApiNode[] = [];
  for (const n of nodes) {
    if (n.children != null) {
      const kids = grantableTree(n.children as (ApiNode & { permission_key?: string | null })[]);
      if (kids.length) out.push({ ...n, children: kids });
    } else if (n.permission_key && !SUPER_ONLY.has(n.permission_key)) {
      out.push(n);
    }
  }
  return out;
}

function leaves(nodes: MenuNode[]): Set<string> {
  const s = new Set<string>();
  const walk = (ns: MenuNode[]) => ns.forEach((n) => (n.children ? walk(n.children) : s.add(n.id)));
  walk(nodes);
  return s;
}

/** A14 access matrix: one role, admin menus as rows, the 6 actions as columns (D26). */
export default function RoleAccess() {
  const { roleId = "" } = useParams();
  const role = useRole(roleId);
  const grants = useGrants(roleId);
  const menu = useMenu("admin");
  const perms = usePermissionList();
  return (
    <Can superOnly page>
      {role.isPending || grants.isPending || menu.isPending || perms.isPending ? (
        <Loading />
      ) : role.isError ? (
        <ErrorNote text={errorMessage(role.error)} />
      ) : grants.isError ? (
        <ErrorNote text={errorMessage(grants.error)} />
      ) : menu.isError ? (
        <ErrorNote text={errorMessage(menu.error)} />
      ) : perms.isError ? (
        <ErrorNote text={errorMessage(perms.error)} />
      ) : (
        <>
          <PageHeader
            title={`Izin: ${role.data.name}`}
            back={{ to: "/admin/roles", label: "Peran & Izin" }}
            lead={
              role.data.is_system
                ? "SUPERADMIN selalu punya semua izin dan tidak bisa diubah."
                : "Centang aksi per menu. Mencentang menu induk mencentang semua sub-menunya. Aksi apa pun otomatis ikut mencentang List. Tersimpan otomatis."
            }
          />
          <Panel>
            <Matrix
              key={roleId}
              roleId={roleId}
              locked={role.data.is_system}
              tree={toMenuNodes(grantableTree(menu.data.nodes))}
              roles={perms.data.map((p) => ({ id: p.code, label: p.label }))}
              initial={grants.data}
            />
          </Panel>
          <p className="mt-3 text-xs text-zinc-500">
            Staf, Peran & Izin, dan Log Aktivitas hanya untuk SUPERADMIN, jadi tidak muncul di sini.
          </p>
        </>
      )}
    </Can>
  );
}

function Matrix({
  roleId,
  locked,
  tree,
  roles,
  initial,
}: {
  roleId: string;
  locked: boolean;
  tree: MenuNode[];
  roles: { id: string; label: string }[];
  initial: RoleGrants;
}) {
  const save = useSetGrants(roleId);
  const terminals = useMemo(() => leaves(tree), [tree]);
  const [permissions, setPermissions] = useState<Record<string, string[]>>(
    () => ({ ...initial }) as Record<string, string[]>,
  );
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const table = accessTable.useMenu(tree, {
    roles,
    permissions,
    readOnlyPermissions: locked,
    isExpanded: true,
    onPermissionsChange: (next) => {
      const body: RoleGrants = {};
      for (const r of roles)
        body[r.id as Code] = (next[r.id] ?? []).filter((id) => terminals.has(id));
      setPermissions(body as Record<string, string[]>);
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => {
        save.mutate(body, {
          onSuccess: (saved) => setPermissions({ ...saved } as Record<string, string[]>),
        });
      }, 500);
    },
  });
  return (
    <>
      <accessTable.Menu {...table.props} aria-label="Matriks izin" />
      <p className="mt-3 text-xs text-zinc-500" aria-live="polite">
        {save.isPending ? "Menyimpan…" : ""}
      </p>
    </>
  );
}
