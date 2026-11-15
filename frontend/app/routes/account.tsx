import { useEffect } from "react";
import { Link, useNavigate } from "react-router";

import type { Route } from "./+types/account";
import { useLogout, useMe } from "~/api/queries/auth";
import { t } from "~/i18n/id";
import { storeNameFrom } from "~/lib/meta";
import { useSession } from "~/stores/session";

export function meta({ matches }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [{ title: `${t.account.title} | ${store}` }, { name: "robots", content: "noindex" }];
}

/** P9 shell. Client-only (D2). Links to my orders (P10). */
export default function Account() {
  const navigate = useNavigate();
  const status = useSession((s) => s.status);
  const me = useMe();
  const logout = useLogout();

  useEffect(() => {
    if (status === "anonymous") void navigate("/masuk?next=/akun", { replace: true });
  }, [status, navigate]);

  return (
    <>
      <section className="hero-wave pb-20 text-center">
        <h1 className="pt-14 text-4xl text-navy-900 md:text-5xl">{t.account.title}</h1>
      </section>
      <section className="mx-auto max-w-md px-4 py-10">
        {me.data ? (
          <div className="rounded-card bg-card p-6">
            <dl className="space-y-3">
              <div>
                <dt className="text-sm text-muted">{t.account.email}</dt>
                <dd data-testid="account-email" className="font-semibold text-navy-900">
                  {me.data.email}
                </dd>
              </div>
              {me.data.roles.length > 0 ? (
                <div>
                  <dt className="text-sm text-muted">{t.account.roles}</dt>
                  <dd className="mt-1 flex flex-wrap gap-2">
                    {me.data.roles.map((role) => (
                      <span
                        key={role}
                        className="rounded-full bg-sun-400 px-3 py-1 text-sm font-semibold text-navy-900"
                      >
                        {role === "superadmin" ? t.account.superadmin : role}
                      </span>
                    ))}
                  </dd>
                </div>
              ) : null}
            </dl>
            <Link
              to="/akun/pesanan"
              data-testid="account-orders"
              className="mt-6 flex min-h-11 items-center justify-between rounded-xl bg-white px-4 py-3 text-navy-900 hover:bg-sun-400/20"
            >
              <span>
                <span className="block font-semibold">{t.account.orders}</span>
                <span className="block text-sm text-muted">{t.account.ordersLead}</span>
              </span>
              <span aria-hidden>›</span>
            </Link>
            <button
              type="button"
              onClick={() =>
                logout.mutate(undefined, { onSettled: () => void navigate("/", { replace: true }) })
              }
              disabled={logout.isPending}
              className="mt-6 inline-flex min-h-11 items-center rounded-full border border-navy-900 px-6 font-semibold text-navy-900 hover:bg-white"
            >
              {t.account.logout}
            </button>
          </div>
        ) : (
          <p className="text-muted">{t.account.loading}</p>
        )}
      </section>
    </>
  );
}
