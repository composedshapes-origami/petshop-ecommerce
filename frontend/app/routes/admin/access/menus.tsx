import { useEffect, useRef, useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router";
import { v7 as uuidv7 } from "uuid";
import type { MenuNode } from "usednd-menu";

import { useMenu, useSaveMenu } from "~/api/queries/admin/access";
import { errorMessage } from "~/api/queries/admin/common";
import { Can } from "~/components/admin/Guard";
import { fromMenuNodes, menuBuilder, toMenuNodes } from "~/components/admin/menus";
import { ErrorNote, Loading, PageHeader, Panel, cx } from "~/components/admin/ui";
import { usePermissions } from "~/lib/admin/permissions";

type MenuKey = "header" | "footer" | "admin";
const TABS: { key: MenuKey; label: string; hint: string }[] = [
  { key: "header", label: "Menu atas", hint: "Navigasi utama toko, maksimal 2 tingkat." },
  { key: "footer", label: "Menu bawah", hint: "Kelompok tautan di footer toko." },
  {
    key: "admin",
    label: "Menu admin",
    hint: "Sidebar admin. Tautannya menentukan bagian izin (RBAC), jadi hanya SUPERADMIN yang bisa mengubahnya.",
  },
];

/** A13 Menu Builder (usednd-menu tree editor, D19). Saves 500 ms after each change. */
export default function Menus() {
  const { menuKey } = useParams();
  if (!menuKey) return <Navigate to="/admin/menus/header" replace />;
  if (!TABS.some((t) => t.key === menuKey)) return <Navigate to="/admin/menus/header" replace />;
  return (
    <Can section="menus" action="view" page>
      <MenuPage menuKey={menuKey as MenuKey} />
    </Can>
  );
}

function MenuPage({ menuKey }: { menuKey: MenuKey }) {
  const navigate = useNavigate();
  const { isSuper, can } = usePermissions();
  const menu = useMenu(menuKey);
  const tab = TABS.find((t) => t.key === menuKey);
  const editable = menuKey === "admin" ? isSuper : can("menus", "update");
  return (
    <>
      <PageHeader
        title="Menu"
        lead="Seret untuk mengurutkan. Bar kuning = masuk ke dalam, garis hijau = di antara. Perubahan tersimpan otomatis."
      />
      <div className="mb-4 flex gap-1 border-b border-zinc-200">
        {TABS.filter((t) => t.key !== "admin" || isSuper).map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => void navigate(`/admin/menus/${t.key}`)}
            className={cx(
              "-mb-px border-b-2 px-4 py-2 text-sm font-medium",
              t.key === menuKey
                ? "border-zinc-900 text-zinc-900"
                : "border-transparent text-zinc-500 hover:text-zinc-800",
            )}
          >
            {t.label}
          </button>
        ))}
      </div>
      <Panel
        title={tab?.label}
        actions={<span className="text-xs text-zinc-500">{tab?.hint}</span>}
      >
        {menu.isPending ? (
          <Loading />
        ) : menu.isError ? (
          <ErrorNote text={errorMessage(menu.error)} />
        ) : editable ? (
          <Builder key={menuKey} menuKey={menuKey} initial={toMenuNodes(menu.data.nodes)} />
        ) : (
          <ReadOnly nodes={toMenuNodes(menu.data.nodes)} />
        )}
      </Panel>
    </>
  );
}

function Builder({ menuKey, initial }: { menuKey: MenuKey; initial: MenuNode[] }) {
  const save = useSaveMenu(menuKey);
  const [tree, setTree] = useState(initial);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );
  const editor = menuBuilder.useMenu(tree, {
    generateId: () => uuidv7(),
    onChange: (_flat, change) => {
      setTree(change.tree);
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => save.mutate(fromMenuNodes(change.tree) as never), 500);
    },
  });
  return (
    <>
      <menuBuilder.Menu {...editor.props} aria-label="Editor menu" />
      <p className="mt-3 text-xs text-zinc-500" aria-live="polite">
        {save.isPending
          ? "Menyimpan…"
          : save.isError
            ? "Gagal menyimpan. Ubah lagi untuk mencoba ulang."
            : ""}
      </p>
    </>
  );
}

function ReadOnly({ nodes }: { nodes: MenuNode[] }) {
  return (
    <ul className="space-y-1 text-sm">
      {nodes.map((n) => (
        <li key={n.id}>
          <span className="font-medium">{n.text}</span>{" "}
          <span className="text-zinc-500">{n.url}</span>
          {n.children?.length ? (
            <ul className="mt-1 ml-5 space-y-1">
              {n.children.map((c) => (
                <li key={c.id}>
                  {c.text} <span className="text-zinc-500">{c.url}</span>
                </li>
              ))}
            </ul>
          ) : null}
        </li>
      ))}
    </ul>
  );
}
