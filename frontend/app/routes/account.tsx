import { useEffect } from "react";
import { Link, useNavigate } from "react-router";

import type { Route } from "./+types/account";
import { useLogout, useMe } from "~/api/queries/auth";
import { AddressBook } from "~/components/account/AddressBook";
import { EmailCard } from "~/components/account/EmailCard";
import { ProfileCard } from "~/components/account/ProfileCard";
import { PushSettings } from "~/components/account/PushSettings";
import { PageHero } from "~/components/layout/PageHero";
import { t } from "~/i18n/id";
import { storeNameFrom } from "~/lib/meta";
import { useSession } from "~/stores/session";

export function meta({ matches }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [{ title: `${t.account.title} | ${store}` }, { name: "robots", content: "noindex" }];
}

/** P9. Client-only (D2): profile, login email, saved addresses, and a way to my orders (P10). */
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
      <PageHero title={t.account.title} crumbs={[{ label: t.account.title }]} />
      <div className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-10 md:py-16">
        {me.data ? (
          <>
            {me.data.roles.length > 0 ? (
              <p className="flex flex-wrap items-center gap-2">
                <span className="text-sm text-muted">{t.account.roles}</span>
                {me.data.roles.map((role) => (
                  <span
                    key={role}
                    className="rounded-full bg-sun-400 px-3 py-1 text-sm font-semibold text-navy-900"
                  >
                    {role === "superadmin" ? t.account.superadmin : role}
                  </span>
                ))}
              </p>
            ) : null}
            <Link
              to="/akun/pesanan"
              data-testid="account-orders"
              className="lift flex min-h-14 items-center justify-between rounded-card bg-card px-6 py-4 text-navy-900"
            >
              <span>
                <span className="block text-lg font-semibold">{t.account.orders}</span>
                <span className="block text-sm text-muted">{t.account.ordersLead}</span>
              </span>
              <span aria-hidden className="text-2xl">
                ›
              </span>
            </Link>
            <ProfileCard me={me.data} />
            <EmailCard me={me.data} />
            <AddressBook />
            <PushSettings />
            <div>
              <button
                type="button"
                onClick={() =>
                  logout.mutate(undefined, {
                    onSettled: () => void navigate("/", { replace: true }),
                  })
                }
                disabled={logout.isPending}
                className="inline-flex min-h-12 items-center rounded-full border border-navy-900 px-7 font-semibold text-navy-900 hover:bg-card"
              >
                {t.account.logout}
              </button>
            </div>
          </>
        ) : (
          <p className="text-muted" role="status">
            {t.account.loading}
          </p>
        )}
      </div>
    </>
  );
}
