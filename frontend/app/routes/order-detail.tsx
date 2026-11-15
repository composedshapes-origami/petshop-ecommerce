import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import type { Route } from "./+types/order-detail";
import type { CustomerOrderRead } from "~/api/generated/api";
import { useOrder } from "~/api/queries/checkout";
import { PageHero } from "~/components/layout/PageHero";
import { OrderSummary } from "~/components/orders/OrderSummary";
import { StatusBadge } from "~/components/orders/StatusBadge";
import { t } from "~/i18n/id";
import { fmtDateTime } from "~/lib/admin/format";
import { storeNameFrom } from "~/lib/meta";
import { timelineSteps } from "~/lib/orderHistory";
import { useSession } from "~/stores/session";

export function meta({ matches }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [{ title: `${t.orders.title} | ${store}` }, { name: "robots", content: "noindex" }];
}

const o = t.orders;

/** P10 detail: status timeline, resi, items and address. Status is the server's (D8). */
export default function OrderDetail() {
  const { orderId = "" } = useParams();
  const navigate = useNavigate();
  const status = useSession((s) => s.status);
  const order = useOrder(orderId);

  useEffect(() => {
    if (status === "anonymous") {
      void navigate(`/masuk?next=${encodeURIComponent(`/akun/pesanan/${orderId}`)}`, {
        replace: true,
      });
    }
  }, [status, navigate, orderId]);

  const title = order.data ? o.detailTitle(order.data.number) : o.title;
  return (
    <>
      <PageHero
        title={title}
        crumbs={[
          { label: t.account.title, to: "/akun" },
          { label: o.title, to: "/akun/pesanan" },
          { label: order.data?.number ?? "…" },
        ]}
      />
      <section className="mx-auto max-w-4xl px-4 py-10">
        <Link
          to="/akun/pesanan"
          className="inline-flex min-h-11 items-center font-semibold text-navy-900 underline-offset-2 hover:underline"
        >
          ‹ {o.back}
        </Link>
        {status !== "authenticated" || order.isPending ? (
          <p role="status" className="mt-4 text-muted">
            {o.loading}
          </p>
        ) : order.isError || !order.data ? (
          <p role="alert" className="mt-4 text-red-700">
            {t.payment.notFound}
          </p>
        ) : (
          <Detail order={order.data} />
        )}
      </section>
    </>
  );
}

function Detail({ order }: { order: CustomerOrderRead }) {
  return (
    <>
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-card bg-card p-5">
        <div>
          <p className="text-sm text-muted">{o.placedOn(fmtDateTime(order.created_at))}</p>
          <div className="mt-1">
            <StatusBadge status={order.status} />
          </div>
        </div>
        {order.status === "pending_payment" ? (
          <div className="text-right">
            {order.expires_at ? (
              <p className="mb-2 text-sm font-semibold text-navy-900">
                {o.payBefore(fmtDateTime(order.expires_at))}
              </p>
            ) : null}
            <Link
              to={`/checkout/bayar/${order.id}`}
              className="inline-flex min-h-11 items-center rounded-full bg-navy-900 px-6 font-semibold text-white"
            >
              {o.payNow}
            </Link>
          </div>
        ) : null}
      </div>

      <div className="mt-6 grid gap-4 md:grid-cols-2">
        <Timeline order={order} />
        <Shipping order={order} />
      </div>
      <OrderSummary order={order} />
    </>
  );
}

function Timeline({ order }: { order: CustomerOrderRead }) {
  const steps = timelineSteps(order);
  return (
    <div className="rounded-card bg-card p-5">
      <h2 className="mb-4 text-lg text-navy-900">{o.timeline}</h2>
      <ol data-testid="order-timeline" className="space-y-0">
        {steps.map((s, i) => {
          const last = i === steps.length - 1;
          const dot =
            s.state === "todo"
              ? "border-2 border-navy-900/20 bg-white"
              : s.state === "current"
                ? "bg-sun-500 ring-4 ring-sun-400/40"
                : "bg-navy-900";
          return (
            <li
              key={s.status}
              aria-current={s.state === "current" ? "step" : undefined}
              className="relative flex gap-3 pb-5 last:pb-0"
            >
              {!last ? (
                <span
                  aria-hidden
                  className={`absolute top-4 left-[7px] h-full w-0.5 ${
                    s.state === "done" ? "bg-navy-900" : "bg-navy-900/15"
                  }`}
                />
              ) : null}
              <span aria-hidden className={`relative mt-1 size-4 shrink-0 rounded-full ${dot}`} />
              <div>
                <p className={s.state === "todo" ? "text-muted" : "font-semibold text-navy-900"}>
                  {o.steps[s.status]}
                </p>
                {s.at ? <p className="text-sm text-muted">{fmtDateTime(s.at)}</p> : null}
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

function Shipping({ order }: { order: CustomerOrderRead }) {
  const [copied, setCopied] = useState(false);
  const copy = (resi: string) => {
    void navigator.clipboard?.writeText(resi).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };
  return (
    <div className="rounded-card bg-card p-5 text-sm text-navy-700">
      <h2 className="mb-3 text-lg text-navy-900">{o.shipping}</h2>
      <p>
        <span className="text-muted">{t.payment.courier}: </span>
        {order.courier_service_name ??
          `${order.courier_code?.toUpperCase() ?? ""} ${order.courier_service ?? ""}`}
      </p>
      {order.resi ? (
        <>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <span className="text-muted">{o.resi}:</span>
            <span data-testid="order-resi" className="font-mono text-base font-bold text-navy-900">
              {order.resi}
            </span>
            <button
              type="button"
              onClick={() => copy(order.resi ?? "")}
              className="min-h-11 rounded-full border border-navy-900 px-4 text-sm font-semibold text-navy-900"
            >
              <span aria-live="polite">{copied ? o.copied : o.copyResi}</span>
            </button>
          </div>
          {order.shipped_at ? (
            <p className="mt-1 text-muted">
              {o.steps.shipped} {fmtDateTime(order.shipped_at)}
            </p>
          ) : null}
          <p className="mt-2 text-muted">{o.trackingSoon}</p>
        </>
      ) : (
        <p className="mt-3 text-muted">{o.noResi}</p>
      )}
    </div>
  );
}
