import { useState } from "react";
import { Link, useParams } from "react-router";

import { api } from "~/api/client";
import type { OrderRead, PackingSlip } from "~/api/generated/api";
import { adminKey, errorMessage, useAdminQuery } from "~/api/queries/admin/common";
import {
  useAdminNote,
  useCancelOrder,
  useOrder,
  useRefundOrder,
  useSetOrderStatus,
  useShipOrder,
  useUpdateResi,
} from "~/api/queries/admin/sales";
import { Can } from "~/components/admin/Guard";
import {
  Badge,
  Button,
  Checkbox,
  DataTable,
  ErrorNote,
  Field,
  FieldError,
  Input,
  Loading,
  Modal,
  PageHeader,
  Panel,
  Textarea,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { fmtDateTime } from "~/lib/admin/format";
import {
  adminNoteApi,
  cancelApi,
  refundApi,
  shippingApi,
  validateCancel,
  validateRefund,
  validateShipping,
} from "~/lib/admin/formRules";
import { ORDER_STATUS, PAYMENT_METHOD, PAYMENT_STATUS, SHIPPING_TIER } from "~/lib/admin/labels";
import { usePermissions } from "~/lib/admin/permissions";
import { formatRupiah } from "~/lib/formatRupiah";
import { useFormErrors } from "~/lib/useFormErrors";

const NEXT_LABEL: Record<string, string> = {
  processing: "Mulai kemas",
  delivered: "Tandai diterima",
  completed: "Tandai selesai",
};

/** A4 order detail. */
export default function OrderDetail() {
  const { orderId = "" } = useParams();
  const order = useOrder(orderId);
  return (
    <Can section="orders" action="view" page>
      {order.isPending ? (
        <Loading />
      ) : order.isError ? (
        <ErrorNote text={errorMessage(order.error)} />
      ) : (
        <Detail order={order.data} />
      )}
    </Can>
  );
}

function Detail({ order }: { order: OrderRead }) {
  const { can } = usePermissions();
  const canUpdate = can("orders", "update");
  const setStatus = useSetOrderStatus(order.id);
  const [dialog, setDialog] = useState<"ship" | "resi" | "cancel" | "refund" | "slip" | null>(null);
  const addr = order.shipping_address as Record<string, string | undefined>;
  const st = ORDER_STATUS[order.status];

  return (
    <>
      <PageHeader
        title={order.number}
        back={{ to: "/admin/orders", label: "Pesanan" }}
        lead={
          <>
            Dibuat {fmtDateTime(order.created_at)} ·{" "}
            <Badge tone={st?.tone}>{st?.label ?? order.status}</Badge>
          </>
        }
        actions={
          <>
            <Button onClick={() => setDialog("slip")}>Packing slip</Button>
            {canUpdate
              ? order.allowed_actions.map((a) =>
                  a in NEXT_LABEL ? (
                    <Button
                      key={a}
                      variant="primary"
                      busy={setStatus.isPending}
                      onClick={() =>
                        setStatus.mutate({ to: a as "processing" | "delivered" | "completed" })
                      }
                    >
                      {NEXT_LABEL[a]}
                    </Button>
                  ) : a === "ship" ? (
                    <Button key={a} variant="primary" onClick={() => setDialog("ship")}>
                      Kirim & isi resi
                    </Button>
                  ) : a === "cancel" ? (
                    <Button key={a} onClick={() => setDialog("cancel")}>
                      Batalkan
                    </Button>
                  ) : a === "refund" ? (
                    <Button key={a} onClick={() => setDialog("refund")}>
                      Tandai refund
                    </Button>
                  ) : null,
                )
              : null}
          </>
        }
      />
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="space-y-6">
          <Panel title="Barang">
            <DataTable
              rows={order.items}
              rowKey={(i) => i.id}
              columns={[
                {
                  key: "p",
                  header: "Produk",
                  cell: (i) => (
                    <div>
                      <p className="font-medium">{i.product_name}</p>
                      <p className="text-xs text-zinc-500">
                        {i.variant_name} · {i.sku}
                      </p>
                    </div>
                  ),
                },
                { key: "q", header: "Jml", align: "right", cell: (i) => i.quantity },
                {
                  key: "u",
                  header: "Harga",
                  align: "right",
                  cell: (i) => formatRupiah(i.unit_price),
                },
                {
                  key: "t",
                  header: "Subtotal",
                  align: "right",
                  cell: (i) => formatRupiah(i.line_total),
                },
              ]}
            />
            <dl className="mt-4 ml-auto max-w-xs space-y-1 text-sm">
              <Row label="Subtotal" value={formatRupiah(order.subtotal)} />
              {order.discount ? (
                <Row
                  label={`Diskon${order.voucher_code ? ` (${order.voucher_code})` : ""}`}
                  value={`− ${formatRupiah(order.discount)}`}
                />
              ) : null}
              <Row label="Ongkir" value={formatRupiah(order.shipping_cost)} />
              {order.shipping_discount ? (
                <Row label="Diskon ongkir" value={`− ${formatRupiah(order.shipping_discount)}`} />
              ) : null}
              <Row label="Total" value={<strong>{formatRupiah(order.total)}</strong>} />
            </dl>
          </Panel>
          <Panel title="Riwayat status">
            <ol className="space-y-3">
              {order.history.map((h) => (
                <li key={h.id} className="flex gap-3 text-sm">
                  <span className="mt-1.5 size-2 shrink-0 rounded-full bg-zinc-400" />
                  <div>
                    <p>
                      <strong>{ORDER_STATUS[h.to_status]?.label ?? h.to_status}</strong>
                      <span className="text-zinc-500">
                        {" "}
                        · {fmtDateTime(h.created_at)} ·{" "}
                        {h.source === "webhook"
                          ? "Midtrans"
                          : (h.user_email ?? (h.source === "customer" ? "Pelanggan" : "Sistem"))}
                      </span>
                    </p>
                    {h.note && h.source !== "webhook" ? (
                      <p className="text-zinc-600">{h.note}</p>
                    ) : null}
                  </div>
                </li>
              ))}
            </ol>
          </Panel>
          <Panel title="Pembayaran">
            {order.payments.length === 0 ? (
              <p className="text-sm text-zinc-500">Belum ada transaksi dari Midtrans.</p>
            ) : (
              <DataTable
                rows={order.payments}
                rowKey={(p) => p.id}
                columns={[
                  {
                    key: "m",
                    header: "Metode",
                    cell: (p) => (p.method ? (PAYMENT_METHOD[p.method] ?? p.method) : "–"),
                  },
                  {
                    key: "s",
                    header: ta.status,
                    cell: (p) => (
                      <Badge tone={PAYMENT_STATUS[p.status]?.tone}>
                        {PAYMENT_STATUS[p.status]?.label ?? p.status}
                      </Badge>
                    ),
                  },
                  {
                    key: "a",
                    header: "Jumlah",
                    align: "right",
                    cell: (p) => formatRupiah(p.gross_amount),
                  },
                  { key: "t", header: "Dibayar", cell: (p) => fmtDateTime(p.paid_at) },
                  {
                    key: "id",
                    header: "ID transaksi",
                    cell: (p) => <code className="text-xs">{p.transaction_id ?? "–"}</code>,
                  },
                ]}
              />
            )}
          </Panel>
        </div>
        <div className="space-y-6">
          <Panel title="Pelanggan">
            <p className="font-medium">{order.customer_name ?? "–"}</p>
            <p className="text-sm text-zinc-600">{order.customer_email}</p>
            {order.customer_phone ? (
              <p className="text-sm text-zinc-600">{order.customer_phone}</p>
            ) : null}
            <Can section="customers" action="view">
              <Link
                to={`/admin/customers/${order.user_id}`}
                className="mt-2 inline-block text-sm underline"
              >
                Lihat pelanggan
              </Link>
            </Can>
          </Panel>
          <Panel title="Pengiriman">
            <p className="text-sm">
              {addr.recipient} · {addr.phone}
            </p>
            <p className="text-sm text-zinc-600">
              {[addr.street, addr.district, addr.city, addr.province, addr.postal_code]
                .filter(Boolean)
                .join(", ")}
            </p>
            {addr.notes ? (
              <p className="mt-1 text-sm text-zinc-500">Catatan: {addr.notes}</p>
            ) : null}
            <dl className="mt-3 space-y-1 text-sm">
              <Row
                label="Layanan"
                value={`${order.shipping_tier ? (SHIPPING_TIER[order.shipping_tier] ?? order.shipping_tier) : "–"} · ${order.courier_service_name ?? [order.courier_code?.toUpperCase(), order.courier_service].filter(Boolean).join(" ")}`}
              />
              <Row label="Berat" value={`${(order.weight_grams / 1000).toFixed(2)} kg`} />
              <Row label="Resi" value={order.resi ? <code>{order.resi}</code> : "–"} />
            </dl>
            {order.resi && canUpdate ? (
              <Button size="sm" className="mt-3" onClick={() => setDialog("resi")}>
                Koreksi resi
              </Button>
            ) : null}
          </Panel>
          <Panel title="Sumber kunjungan">
            {order.attribution ? (
              <dl className="space-y-1 text-sm">
                <Row
                  label="Sumber / medium"
                  value={`${order.attribution.source} / ${order.attribution.medium}`}
                />
                <Row label="Kampanye" value={order.attribution.campaign ?? "–"} />
                {order.attribution.utm_content ? (
                  <Row label="Konten iklan" value={order.attribution.utm_content} />
                ) : null}
                {order.attribution.utm_term ? (
                  <Row label="Kata kunci" value={order.attribution.utm_term} />
                ) : null}
                {order.attribution.landing_path ? (
                  <Row
                    label="Halaman pertama"
                    value={<code>{order.attribution.landing_path}</code>}
                  />
                ) : null}
                {order.attribution.first_seen_at ? (
                  <Row
                    label="Pertama datang"
                    value={fmtDateTime(order.attribution.first_seen_at)}
                  />
                ) : null}
                <Row
                  label="ID klik"
                  value={
                    [
                      order.attribution.gclid && "Google",
                      order.attribution.fbclid && "Meta",
                      order.attribution.ttclid && "TikTok",
                    ]
                      .filter(Boolean)
                      .join(", ") || "–"
                  }
                />
              </dl>
            ) : (
              <p className="text-sm text-zinc-500">
                Langsung / tidak diketahui (tanpa tautan iklan berlabel UTM).
              </p>
            )}
          </Panel>
          {order.customer_note ? (
            <Panel title="Catatan pembeli">
              <p className="text-sm">{order.customer_note}</p>
            </Panel>
          ) : null}
          <AdminNote order={order} editable={canUpdate} />
        </div>
      </div>
      {dialog === "ship" || dialog === "resi" ? (
        <ShipDialog order={order} correcting={dialog === "resi"} onClose={() => setDialog(null)} />
      ) : null}
      {dialog === "cancel" ? <CancelDialog order={order} onClose={() => setDialog(null)} /> : null}
      {dialog === "refund" ? <RefundDialog order={order} onClose={() => setDialog(null)} /> : null}
      {dialog === "slip" ? <SlipDialog order={order} onClose={() => setDialog(null)} /> : null}
    </>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex justify-between gap-4">
      <dt className="text-zinc-500">{label}</dt>
      <dd className="text-right tabular-nums">{value}</dd>
    </div>
  );
}

function AdminNote({ order, editable }: { order: OrderRead; editable: boolean }) {
  const save = useAdminNote(order.id);
  const [note, setNote] = useState(order.admin_note);
  const errors = useFormErrors({}, note, adminNoteApi);
  return (
    <Panel title="Catatan internal">
      <Textarea
        aria-label="Catatan internal"
        value={note}
        maxLength={1000}
        disabled={!editable}
        aria-invalid={!!errors.of("admin_note")}
        onChange={(e) => setNote(e.target.value)}
      />
      <FieldError text={errors.of("admin_note")} />
      {editable ? (
        <Button
          size="sm"
          className="mt-2"
          busy={save.isPending}
          disabled={note === order.admin_note}
          onClick={() => void errors.submit(() => save.mutateAsync(note))}
        >
          {ta.save}
        </Button>
      ) : null}
    </Panel>
  );
}

function ShipDialog({
  order,
  correcting,
  onClose,
}: {
  order: OrderRead;
  correcting: boolean;
  onClose: () => void;
}) {
  const ship = useShipOrder(order.id);
  const fix = useUpdateResi(order.id);
  const [resi, setResi] = useState(order.resi ?? "");
  const [courier, setCourier] = useState(order.courier_code ?? "");
  const m = correcting ? fix : ship;
  const errors = useFormErrors(validateShipping({ resi, courier }), [resi, courier], shippingApi);
  return (
    <Modal
      open
      onOpenChange={(o) => !o && onClose()}
      title={correcting ? "Koreksi resi" : "Kirim pesanan"}
      footer={
        <>
          <Button onClick={onClose}>{ta.cancel}</Button>
          <Button
            variant="primary"
            busy={m.isPending}
            onClick={() =>
              void errors.submit(() =>
                m.mutateAsync({ resi, courier_code: courier || null }).then(onClose),
              )
            }
          >
            {ta.save}
          </Button>
        </>
      }
    >
      <Field
        label="Nomor resi"
        hint="Huruf, angka dan tanda hubung."
        required
        error={errors.of("resi")}
      >
        {(id) => (
          <Input id={id} value={resi} onChange={(e) => setResi(e.target.value.toUpperCase())} />
        )}
      </Field>
      <Field label="Kode kurir" hint="Contoh: jne, sicepat, jnt" error={errors.of("courier_code")}>
        {(id) => (
          <Input
            id={id}
            value={courier}
            onChange={(e) => setCourier(e.target.value.toLowerCase())}
          />
        )}
      </Field>
    </Modal>
  );
}

function CancelDialog({ order, onClose }: { order: OrderRead; onClose: () => void }) {
  const cancel = useCancelOrder(order.id);
  const [reason, setReason] = useState("");
  const errors = useFormErrors(validateCancel(reason), reason, cancelApi);
  return (
    <Modal
      open
      onOpenChange={(o) => !o && onClose()}
      title={`Batalkan ${order.number}?`}
      footer={
        <>
          <Button onClick={onClose}>{ta.cancel}</Button>
          <Button
            variant="danger"
            busy={cancel.isPending}
            onClick={() => void errors.submit(() => cancel.mutateAsync({ reason }).then(onClose))}
          >
            Batalkan pesanan
          </Button>
        </>
      }
    >
      <p className="mb-4 text-sm text-zinc-600">
        Stok yang dipesan dikembalikan, dan voucher bisa dipakai lagi oleh pembeli.
      </p>
      <Field label="Alasan" required error={errors.of("reason")}>
        {(id) => <Textarea id={id} value={reason} onChange={(e) => setReason(e.target.value)} />}
      </Field>
    </Modal>
  );
}

function RefundDialog({ order, onClose }: { order: OrderRead; onClose: () => void }) {
  const refund = useRefundOrder(order.id);
  const [note, setNote] = useState("");
  const [restock, setRestock] = useState(false);
  const errors = useFormErrors(validateRefund(note), note, refundApi);
  return (
    <Modal
      open
      onOpenChange={(o) => !o && onClose()}
      title={`Refund ${order.number}`}
      footer={
        <>
          <Button onClick={onClose}>{ta.cancel}</Button>
          <Button
            variant="danger"
            busy={refund.isPending}
            onClick={() =>
              void errors.submit(() => refund.mutateAsync({ note, restock }).then(onClose))
            }
          >
            Tandai refund {formatRupiah(order.total)}
          </Button>
        </>
      }
    >
      <p className="mb-4 text-sm text-zinc-600">
        Lakukan refund di dashboard Midtrans dulu. Ini hanya mencatatnya di toko dan mengurangi
        laporan penjualan.
      </p>
      <Field
        label="Catatan"
        hint="Contoh: refund Midtrans 12/11, barang rusak"
        required
        error={errors.of("note")}
      >
        {(id) => <Textarea id={id} value={note} onChange={(e) => setNote(e.target.value)} />}
      </Field>
      <Checkbox
        label="Barang kembali ke gudang (tambah stok)"
        checked={restock}
        onChange={setRestock}
      />
    </Modal>
  );
}

function SlipDialog({ order, onClose }: { order: OrderRead; onClose: () => void }) {
  const q = useAdminQuery(adminKey("orders", "slip", order.id), () =>
    api.adminOrders.adminOrdersPackingSlip({ orderId: order.id }),
  );
  const slip: PackingSlip | undefined = q.data;
  const to = (slip?.ship_to ?? {}) as Record<string, string | undefined>;
  return (
    <Modal
      open
      onOpenChange={(o) => !o && onClose()}
      title="Packing slip"
      wide
      footer={
        <>
          <Button onClick={onClose}>{ta.close}</Button>
          <Button variant="primary" disabled={!slip} onClick={() => window.print()}>
            Cetak
          </Button>
        </>
      }
    >
      {q.isError ? (
        <ErrorNote text={errorMessage(q.error)} />
      ) : !slip ? (
        <Loading />
      ) : (
        <div id="packing-slip" className="space-y-4 text-sm">
          <div className="flex justify-between">
            <div>
              <p className="text-lg font-semibold">{slip.store_name}</p>
              <p>
                {slip.number} · {fmtDateTime(slip.created_at)}
              </p>
            </div>
            <div className="text-right">
              <p className="font-semibold">
                {slip.courier_service_name ??
                  `${slip.courier_code?.toUpperCase() ?? ""} ${slip.courier_service ?? ""}`}
              </p>
              <p>{slip.resi ?? "Resi belum ada"}</p>
              <p>{(slip.weight_grams / 1000).toFixed(2)} kg</p>
            </div>
          </div>
          <div className="rounded border border-zinc-300 p-3">
            <p className="text-xs text-zinc-500">Kepada</p>
            <p className="font-semibold">
              {to.recipient} · {to.phone}
            </p>
            <p>
              {[to.street, to.district, to.city, to.province, to.postal_code]
                .filter(Boolean)
                .join(", ")}
            </p>
          </div>
          <table className="w-full">
            <thead>
              <tr className="border-b text-left">
                <th className="py-1">Barang</th>
                <th className="py-1">SKU</th>
                <th className="py-1 text-right">Jml</th>
              </tr>
            </thead>
            <tbody>
              {slip.items.map((i) => (
                <tr key={i.id} className="border-b border-zinc-100">
                  <td className="py-1">
                    {i.product_name} · {i.variant_name}
                  </td>
                  <td className="py-1">{i.sku}</td>
                  <td className="py-1 text-right">{i.quantity}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {slip.customer_note ? <p>Catatan pembeli: {slip.customer_note}</p> : null}
        </div>
      )}
    </Modal>
  );
}
