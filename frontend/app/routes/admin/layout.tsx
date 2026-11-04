import { useEffect } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router";

import type { Route } from "./+types/layout";
import { useMe } from "~/api/queries/auth";
import { useAdminBrand } from "~/api/queries/brand";
import { NotFound } from "~/components/layout/NotFound";
import { t } from "~/i18n/id";
import { storeNameFrom } from "~/lib/meta";
import { usePublishedBrand } from "~/lib/useBrand";
import { useSession } from "~/stores/session";

export function meta({ matches }: Route.MetaArgs) {
  return [
    { title: `${t.admin.title} | ${storeNameFrom(matches)}` },
    { name: "robots", content: "noindex" },
  ];
}

/**
 * Admin shell (client-rendered, D2). Neutral theme: only the store name comes
 * from the brand, so a bad colour choice can't break the admin (D31).
 *
 * Until D25/D26 land in M5: only superadmins get in, and the sidebar is a plain
 * list. It becomes the usednd-menu sidebar (D19) then.
 * Customers see a 404, not a login prompt.
 */
export default function AdminLayout() {
  const navigate = useNavigate();
  const location = useLocation();
  const status = useSession((s) => s.status);
  const me = useMe();
  const { brand } = usePublishedBrand();
  // After a publish the root loader's copy is stale until reload; the admin query isn't.
  const admin = useAdminBrand(me.data?.is_superadmin === true);
  const storeName = admin.data?.published.data.store_name ?? brand.store_name;

  useEffect(() => {
    if (status === "anonymous") {
      const next = encodeURIComponent(location.pathname + location.search);
      void navigate(`/masuk?next=${next}`, { replace: true });
    }
  }, [status, navigate, location.pathname, location.search]);

  if (status !== "authenticated" || me.isPending) {
    return <p className="font-admin p-8 text-zinc-500">{t.admin.loading}</p>;
  }
  if (!me.data?.is_superadmin) return <NotFound />;

  return (
    <div className="font-admin min-h-dvh bg-zinc-50 text-zinc-900">
      <header className="flex h-14 items-center justify-between border-b border-zinc-200 bg-white px-4">
        <Link to="/admin" className="font-semibold">
          {storeName} · {t.admin.title}
        </Link>
        <a href="/" className="text-sm text-zinc-600 hover:text-zinc-900">
          {t.admin.toStore}
        </a>
      </header>
      <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-6 md:flex-row">
        <nav aria-label={t.admin.title} className="md:w-52 md:shrink-0">
          <ul className="flex gap-2 md:flex-col">
            <li>
              <NavLink
                to="/admin/branding"
                className={({ isActive }) =>
                  `block rounded-md px-3 py-2 text-sm font-medium ${
                    isActive ? "bg-zinc-900 text-white" : "text-zinc-700 hover:bg-zinc-200"
                  }`
                }
              >
                {t.admin.nav.branding}
              </NavLink>
            </li>
          </ul>
        </nav>
        <main className="min-w-0 flex-1">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
