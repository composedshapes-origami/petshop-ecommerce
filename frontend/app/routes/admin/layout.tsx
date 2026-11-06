import { useEffect, useMemo } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router";
import "usednd-menu/style.css";

import type { Route } from "./+types/layout";
import { adminKey, useAdminQuery } from "~/api/queries/admin/common";
import { api } from "~/api/client";
import { useLogout } from "~/api/queries/auth";
import { useAdminBrand } from "~/api/queries/brand";
import { adminSidebar, toMenuNodes } from "~/components/admin/menus";
import { Toasts } from "~/components/admin/ui";
import { NotFound } from "~/components/layout/NotFound";
import { ta } from "~/i18n/admin";
import { usePermissions } from "~/lib/admin/permissions";
import { storeNameFrom } from "~/lib/meta";
import { usePublishedBrand } from "~/lib/useBrand";
import { useSession } from "~/stores/session";
import "~/styles/admin-menu.css";

export function meta({ matches }: Route.MetaArgs) {
  return [
    { title: `${ta.admin} | ${storeNameFrom(matches)}` },
    { name: "robots", content: "noindex" },
  ];
}

/**
 * Admin shell (client-rendered, D2). Neutral theme: only the store name comes
 * from the brand (D31). Active staff and SUPERADMINs get in (D25); customers
 * see a 404, not a login prompt. The sidebar is usednd-menu (D19), filtered by
 * the API to what this user can List.
 */
export default function AdminLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const status = useSession((s) => s.status);
  const { me, isStaff, isSuper, needsAdminLogin } = usePermissions();
  const logout = useLogout();
  const { brand } = usePublishedBrand();
  const admin = useAdminBrand(
    isSuper || (me.data?.permissions?.branding?.includes("view") ?? false),
  );
  const storeName = admin.data?.published.data.store_name ?? brand.store_name;

  const sidebar = useAdminQuery(
    adminKey("sidebar"),
    () => api.adminMenus.adminMenusSidebar(),
    isStaff,
  );
  const tree = useMemo(() => toMenuNodes(sidebar.data?.nodes ?? []), [sidebar.data]);
  const menu = adminSidebar.useMenu(tree, {
    isExpanded: true,
    onNavigate: (node, e) => {
      e.preventDefault();
      if (node.url) void navigate(node.url);
    },
  });

  useEffect(() => {
    if (status === "anonymous" || needsAdminLogin) {
      const next = encodeURIComponent(location.pathname + location.search);
      void navigate(`/admin/masuk?next=${next}`, { replace: true });
    }
  }, [status, needsAdminLogin, navigate, location.pathname, location.search]);

  if (status !== "authenticated" || me.isPending || needsAdminLogin) {
    return <p className="font-admin p-8 text-zinc-500">{ta.loading}</p>;
  }
  if (!isStaff) return <NotFound />;

  return (
    <div className="admin-shell font-admin min-h-dvh bg-zinc-50 text-zinc-900">
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-zinc-200 bg-white px-4">
        <Link to="/admin" className="font-semibold">
          {storeName} · {ta.admin}
        </Link>
        <div className="flex items-center gap-4 text-sm">
          <span className="hidden text-zinc-500 md:inline">{me.data?.email}</span>
          <a href="/" className="text-zinc-600 hover:text-zinc-900">
            {ta.backToStore}
          </a>
          <button
            type="button"
            className="text-zinc-600 hover:text-zinc-900"
            onClick={() =>
              logout.mutate(undefined, { onSettled: () => void navigate("/admin/masuk") })
            }
          >
            {ta.logout}
          </button>
        </div>
      </header>
      <div className="mx-auto flex max-w-[96rem] flex-col gap-6 px-4 py-6 lg:flex-row">
        <nav className="admin-sidebar lg:max-w-60 lg:shrink-0">
          <adminSidebar.Menu {...menu.props} aria-label={ta.admin} />
        </nav>
        <main className="min-w-0 flex-1">
          <Outlet />
        </main>
      </div>
      <Toasts />
    </div>
  );
}
