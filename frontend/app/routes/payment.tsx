import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router";

import type { Route } from "./+types/payment";
import type { CustomerOrderRead, PaymentSession } from "~/api/generated/api";
import { useOrder, usePaymentSession, useSimulatePayment } from "~/api/queries/checkout";
import { OrderSummary } from "~/components/orders/OrderSummary";
import { PushOptInCard } from "~/components/push/PushOptInCard";
import { t } from "~/i18n/id";
import { fmtDateTime } from "~/lib/admin/format";
import { trackPurchaseOnce } from "~/lib/analytics";
import { formatRupiah } from "~/lib/formatRupiah";
import { storeNameFrom } from "~/lib/meta";
import { openSnap } from "~/lib/snap";
import { useSession } from "~/stores/session";

export function meta({ matches }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [{ title: `${t.payment.title} | ${store}` }, { name: "robots", content: "noindex" }];
}

const p = t.payment;
const PAID = new Set(["paid", "processing", "shipped", "delivered", "completed"]);

/**
 * P8 (R15, D8). Opens Midtrans Snap for a pending order and shows what the *server*
 * says about it. Snap's own callbacks only mean "the popup closed"; the status here
 * changes when the Midtrans webhook has been verified, and the page polls for it.
 */
export default function Payment() {
  const { orderId = "" } = useParams();
  const navigate = useNavigate();
  const status = useSession((s) => s.status);
  const order = useOrder(orderId);

  useEffect(() => {
    if (status === "anonymous") {
      void navigate(`/masuk?next=${encodeURIComponent(`/checkout/bayar/${orderId}`)}`, {
        replace: true,
      });
    }
  }, [status, navigate, orderId]);

  return (
    <>
      <section className="hero-wave pb-20 text-center">
        <h1 className="pt-14 text-4xl text-navy-900 md:text-5xl">{p.title}</h1>
        {order.data ? <p className="mt-2 text-navy-700">{p.order(order.data.number)}</p> : null}
      </section>
      <section className="mx-auto max-w-3xl px-4 py-10">
        {status !== "authenticated" || order.isPending ? (
          <p role="status" className="text-muted">
            {p.loading}
          </p>
        ) : order.isError || !order.data ? (
          <div role="alert">
            <p className="text-red-700">{p.notFound}</p>
            <Link to="/belanja" className="mt-3 inline-block font-semibold text-navy-900 underline">
              {p.shopAgain}
            </Link>
          </div>
        ) : (
          <>
            <StatusPanel order={order.data} />
            {/* After the order is placed (R27): offer updates for it, never prompt on load. */}
            {["cancelled", "expired", "refunded"].includes(order.data.status) ? null : (
              <PushOptInCard />
            )}
            <OrderSummary order={order.data} />
          </>
        )}
      </section>
    </>
  );
}

function StatusPanel({ order }: { order: CustomerOrderRead }) {
  // GA4 purchase: paid orders only, once per order in this browser (M2, R26, D42).
  useEffect(() => {
    trackPurchaseOnce(order);
  }, [order]);
  if (order.status === "pending_payment") return <PendingPanel order={order} />;
  const [title, lead, tone] = PAID.has(order.status)
    ? [p.paidTitle, p.paidLead, "border-green-700 bg-green-50"]
    : order.status === "expired"
      ? [p.expiredTitle, p.expiredLead, "border-red-700 bg-red-50"]
      : order.status === "cancelled"
        ? [p.cancelledTitle, p.cancelledLead, "border-red-700 bg-red-50"]
        : [p.otherTitle, p.statuses[order.status], "border-navy-700 bg-card"];
  return (
    <div role="status" className={`rounded-card border-2 p-6 ${tone}`}>
      <h2 className="text-2xl text-navy-900">{title}</h2>
      <p className="mt-2 text-navy-700">{lead}</p>
      <div className="mt-4 flex flex-wrap gap-3">
        <Link
          to={`/akun/pesanan/${order.id}`}
          className="inline-flex min-h-11 items-center rounded-full bg-navy-900 px-6 font-semibold text-white"
        >
          {p.viewOrder}
        </Link>
        <Link
          to="/belanja"
          className="inline-flex min-h-11 items-center rounded-full border border-navy-900 px-6 font-semibold text-navy-900"
        >
          {p.shopAgain}
        </Link>
      </div>
    </div>
  );
}

function PendingPanel({ order }: { order: CustomerOrderRead }) {
  const location = useLocation();
  const session = usePaymentSession();
  const [snapError, setSnapError] = useState<string | null>(null);
  const [opening, setOpening] = useState(false);
  const autoOpened = useRef(false);
  const pay: PaymentSession | undefined = session.data;
  const wantsAuto = (location.state as { openSnap?: boolean } | null)?.openSnap === true;

  // Ask for the Snap token once (the server creates it if Midtrans was down at checkout).
  const { mutate } = session;
  useEffect(() => {
    mutate(order.id);
  }, [mutate, order.id]);

  const open = useCallback(
    async (s: PaymentSession) => {
      if (!s.snap_token || !s.snap_js_url || !s.client_key) return;
      setSnapError(null);
      setOpening(true);
      try {
        await openSnap(s.snap_js_url, s.client_key, s.snap_token);
        mutate(order.id); // popup closed: ask the server, which asks Midtrans
      } catch {
        setSnapError(p.snapError);
      } finally {
        setOpening(false);
      }
    },
    [mutate, order.id],
  );

  // Straight from checkout: open Snap right away, once.
  useEffect(() => {
    if (wantsAuto && pay?.snap_token && pay.snap_js_url && !autoOpened.current) {
      autoOpened.current = true;
      void open(pay);
    }
  }, [wantsAuto, pay, open]);

  const fake = pay !== undefined && pay.snap_js_url === null;
  return (
    <div className="rounded-card border-2 border-sun-500 bg-sun-400/15 p-6">
      <h2 className="text-2xl text-navy-900">{p.pendingTitle}</h2>
      <p className="mt-2 text-navy-700">{p.pendingLead}</p>
      {order.expires_at ? (
        <p className="mt-2 font-semibold text-navy-900">
          {p.payBefore(fmtDateTime(order.expires_at))}
        </p>
      ) : null}
      <p className="mt-1 text-sm text-muted">{p.methods}</p>
      <p className="mt-4 text-3xl font-bold text-navy-900">{formatRupiah(order.total)}</p>
      {session.isError || (pay && !pay.snap_token) ? (
        <div role="alert" className="mt-3">
          <p className="text-red-700">{p.unavailable}</p>
          <button
            type="button"
            onClick={() => mutate(order.id)}
            className="mt-2 min-h-11 font-semibold text-navy-900 underline"
          >
            {p.retry}
          </button>
        </div>
      ) : null}
      {snapError ? (
        <p role="alert" className="mt-3 text-red-700">
          {snapError}
        </p>
      ) : null}
      {pay?.snap_token && !fake ? (
        <button
          type="button"
          disabled={opening}
          onClick={() => void open(pay)}
          className="mt-4 inline-flex h-12 w-full items-center justify-center rounded-full bg-navy-900 font-semibold text-white hover:bg-navy-950 disabled:opacity-60 md:w-auto md:px-10"
        >
          {opening ? p.opening : p.payNow}
        </button>
      ) : null}
      <p className="mt-3 text-sm text-muted" aria-live="polite">
        {p.checking}
      </p>
      {pay?.snap_token && !fake ? (
        <button
          type="button"
          disabled={session.isPending}
          onClick={() => mutate(order.id)}
          className="mt-1 min-h-11 text-sm font-semibold text-navy-900 underline disabled:opacity-50"
        >
          {p.checkNow}
        </button>
      ) : null}
      {fake && pay?.snap_token ? <DevPayment orderId={order.id} /> : null}
    </div>
  );
}

/** Local runs with PAYMENT_GATEWAY=fake: stand-in for Snap, through the real webhook code. */
function DevPayment({ orderId }: { orderId: string }) {
  const simulate = useSimulatePayment(orderId);
  const btn =
    "min-h-11 rounded-full border border-navy-900 px-4 text-sm font-semibold text-navy-900 disabled:opacity-50";
  return (
    <div className="mt-5 rounded-xl border border-dashed border-navy-700 bg-white p-4">
      <p className="font-semibold text-navy-900">{p.devTitle}</p>
      <p className="mt-1 text-sm text-muted">{p.devLead}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        <button
          type="button"
          className={btn}
          disabled={simulate.isPending}
          onClick={() => simulate.mutate({ status: "settlement", payment_type: "qris" })}
        >
          {p.devPay}
        </button>
        <button
          type="button"
          className={btn}
          disabled={simulate.isPending}
          onClick={() => simulate.mutate({ status: "pending", payment_type: "bank_transfer" })}
        >
          {p.devPending}
        </button>
        <button
          type="button"
          className={btn}
          disabled={simulate.isPending}
          onClick={() => simulate.mutate({ status: "expire", payment_type: "qris" })}
        >
          {p.devExpire}
        </button>
      </div>
    </div>
  );
}
