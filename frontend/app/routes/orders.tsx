import { useEffect } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";

import type { Route } from "./+types/orders";
import type { CustomerOrderListItem } from "~/api/generated/api";
import { HISTORY_PAGE_SIZE, useOrderHistory } from "~/api/queries/checkout";
import { PageHero } from "~/components/layout/PageHero";
import { StatusBadge } from "~/components/orders/StatusBadge";
import { Pagination } from "~/components/ui/Pagination";
import { t } from "~/i18n/id";
import { fmtDate, fmtDateTime } from "~/lib/admin/format";
import { formatRupiah } from "~/lib/formatRupiah";
import { storeNameFrom } from "~/lib/meta";
import { ORDER_GROUPS, parseGroup, parsePage } from "~/lib/orderHistory";
import { useSession } from "~/stores/session";

export function meta({ matches }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [{ title: `${t.orders.title} | ${store}` }, { name: "robots", content: "noindex" }];
}

const o = t.orders;

/** P10: my orders, newest first, with status tabs. Client-only like the rest of /akun (D2). */
export default function Orders() {
  const navigate = useNavigate();
  const [sp] = useSearchParams();
  const status = useSession((s) => s.status);
  const group = parseGroup(sp.get("status"));
  const page = parsePage(sp.get("hal"));
  const history = useOrderHistory(group, page);

  useEffect(() => {
    if (status === "anonymous") {
      const next = `/akun/pesanan${sp.size ? `?${sp.toString()}` : ""}`;
      void navigate(`/masuk?next=${encodeURIComponent(next)}`, { replace: true });
    }
  }, [status, navigate, sp]);

  const data = history.data;
  const pages = data ? Math.max(1, Math.ceil(data.total / HISTORY_PAGE_SIZE)) : 1;

  return (
    <>
      <PageHero
        title={o.title}
        crumbs={[{ label: t.account.title, to: "/akun" }, { label: o.title }]}
      />
      <section className="mx-auto max-w-4xl px-4 py-10">
        <nav aria-label={o.tabsLabel} className="-mx-4 overflow-x-auto px-4">
          <ul className="flex gap-2 pb-2">
            {ORDER_GROUPS.map((g) => (
              <li key={g} className="shrink-0">
                <Link
                  to={g === "all" ? "?" : `?status=${g}`}
                  aria-current={g === group ? "page" : undefined}
                  preventScrollReset
                  className={`inline-flex min-h-11 items-center rounded-full px-4 text-sm font-semibold ${
                    g === group
                      ? "bg-navy-900 text-white"
                      : "border border-navy-900/20 text-navy-900 hover:bg-card"
                  }`}
                >
                  {o.tabs[g]}
                </Link>
              </li>
            ))}
          </ul>
        </nav>

        <div className="mt-6">
          {status !== "authenticated" || history.isPending ? (
            <p role="status" className="text-muted">
              {o.loading}
            </p>
          ) : history.isError || !data ? (
            <div role="alert">
              <p className="text-red-700">{o.loadError}</p>
              <button
                type="button"
                onClick={() => void history.refetch()}
                className="mt-2 min-h-11 font-semibold text-navy-900 underline"
              >
                {o.retry}
              </button>
            </div>
          ) : data.items.length === 0 ? (
            <div className="rounded-card bg-card p-8 text-center">
              <p className="text-navy-700">{group === "all" ? o.empty : o.emptyTab}</p>
              <Link
                to="/belanja"
                className="mt-4 inline-flex min-h-11 items-center rounded-full bg-navy-900 px-6 font-semibold text-white"
              >
                {o.startShopping}
              </Link>
            </div>
          ) : (
            <>
              <p className="mb-3 text-sm text-muted">{o.count(data.total)}</p>
              <ul className={`space-y-3 ${history.isPlaceholderData ? "opacity-60" : ""}`}>
                {data.items.map((item) => (
                  <OrderRow key={item.id} order={item} />
                ))}
              </ul>
              <Pagination page={page} pages={pages} params={sp} />
            </>
          )}
        </div>
      </section>
    </>
  );
}

function OrderRow({ order }: { order: CustomerOrderListItem }) {
  const unpaid = order.status === "pending_payment";
  return (
    <li
      data-testid="order-row"
      className="grid gap-3 rounded-card bg-card p-5 md:grid-cols-[1fr_auto] md:items-center"
    >
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <Link
            to={`/akun/pesanan/${order.id}`}
            className="font-semibold text-navy-900 underline-offset-2 hover:underline"
          >
            {order.number}
          </Link>
          <StatusBadge status={order.status} />
        </div>
        <p className="mt-1 text-sm text-muted">{o.placedOn(fmtDate(order.created_at))}</p>
        <p className="mt-2 truncate text-navy-700">
          {o.items(order.first_item, order.other_items, order.item_count)}
        </p>
        {order.resi ? (
          <p className="mt-1 text-sm text-navy-700">
            {o.resi}: <span className="font-mono font-semibold">{order.resi}</span>
            {order.courier_service_name ? ` · ${order.courier_service_name}` : ""}
          </p>
        ) : null}
        {unpaid && order.expires_at ? (
          <p className="mt-1 text-sm font-semibold text-navy-900">
            {o.payBefore(fmtDateTime(order.expires_at))}
          </p>
        ) : null}
      </div>
      <div className="flex items-center justify-between gap-4 md:flex-col md:items-end">
        <p className="text-lg font-bold text-navy-900">
          <span className="sr-only">{o.total}: </span>
          {formatRupiah(order.total)}
        </p>
        <div className="flex gap-2">
          {unpaid ? (
            <Link
              to={`/checkout/bayar/${order.id}`}
              className="inline-flex min-h-11 items-center rounded-full bg-navy-900 px-5 text-sm font-semibold text-white"
            >
              {o.pay}
            </Link>
          ) : null}
          <Link
            to={`/akun/pesanan/${order.id}`}
            aria-label={`${o.view} ${order.number}`}
            className="inline-flex min-h-11 items-center rounded-full border border-navy-900 px-5 text-sm font-semibold text-navy-900"
          >
            {o.view}
          </Link>
        </div>
      </div>
    </li>
  );
}
