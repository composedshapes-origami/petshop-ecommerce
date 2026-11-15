import type { CustomerOrderRead } from "~/api/generated/api";
import { t } from "~/i18n/id";
import { formatRupiah } from "~/lib/formatRupiah";

/** Items, totals and where it ships: the payment page (P8) and order detail (P10). */
export function OrderSummary({ order }: { order: CustomerOrderRead }) {
  const addr = order.shipping_address;
  const c = t.checkout;
  const p = t.payment;
  return (
    <div className="mt-6 grid gap-4 md:grid-cols-2">
      <div className="rounded-card bg-card p-5">
        <h2 className="mb-3 text-lg text-navy-900">{p.items}</h2>
        <ul className="space-y-2 text-sm text-navy-700">
          {order.items.map((i) => (
            <li key={i.sku} className="flex justify-between gap-3">
              <span>
                {i.product_name} · {i.variant_name} × {i.quantity}
              </span>
              <span className="font-semibold text-navy-900">{formatRupiah(i.line_total)}</span>
            </li>
          ))}
        </ul>
        <dl className="mt-4 space-y-1 border-t border-navy-900/10 pt-3 text-sm text-navy-700">
          <SumRow label={c.subtotal} value={order.subtotal} />
          {order.discount ? <SumRow label={c.discount} value={-order.discount} /> : null}
          <SumRow label={c.shipping} value={order.shipping_cost} />
          {order.shipping_discount ? (
            <SumRow label={c.shippingDiscount} value={-order.shipping_discount} />
          ) : null}
          <div className="flex justify-between pt-2 text-base font-bold text-navy-900">
            <dt>{c.total}</dt>
            <dd>{formatRupiah(order.total)}</dd>
          </div>
        </dl>
      </div>
      <div className="rounded-card bg-card p-5 text-sm text-navy-700">
        <h2 className="mb-3 text-lg text-navy-900">{p.shipTo}</h2>
        <p className="font-semibold text-navy-900">
          {addr.recipient} · {addr.phone}
        </p>
        <p>
          {addr.street}, {addr.district}, {addr.city}, {addr.province} {addr.postal_code}
        </p>
        {addr.notes ? <p className="mt-1 text-muted">{addr.notes}</p> : null}
        <p className="mt-3">
          <span className="text-muted">{p.courier}: </span>
          {order.courier_service_name ??
            `${order.courier_code?.toUpperCase() ?? ""} ${order.courier_service ?? ""}`}
          {order.shipping_tier ? ` (${c.tiers[order.shipping_tier as keyof typeof c.tiers]})` : ""}
        </p>
        {order.payment_method ? (
          <p>
            <span className="text-muted">{p.method}: </span>
            {order.payment_method}
          </p>
        ) : null}
      </div>
    </div>
  );
}

function SumRow({ label, value }: { label: string; value: number }) {
  return (
    <div className="flex justify-between">
      <dt>{label}</dt>
      <dd>{formatRupiah(value)}</dd>
    </div>
  );
}
