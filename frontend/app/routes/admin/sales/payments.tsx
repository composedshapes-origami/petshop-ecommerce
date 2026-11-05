import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { api } from "~/api/client";
import type { AdminPaymentsListParams, NotificationRead } from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import { useNotifications, usePayment, usePayments } from "~/api/queries/admin/sales";
import { ExportButton } from "~/components/admin/ExportButton";
import { Can } from "~/components/admin/Guard";
import {
  Badge,
  Button,
  DataTable,
  ErrorNote,
  Input,
  Loading,
  Modal,
  PageHeader,
  Pager,
  Panel,
  SearchBox,
  Select,
  Toolbar,
  cx,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { clean, useUrlFilters } from "~/lib/admin/filters";
import { addDays, fmtDateTime, wibDayStartUtc } from "~/lib/admin/format";
import { NOTIFICATION_RESULT, PAYMENT_METHOD, PAYMENT_STATUS } from "~/lib/admin/labels";
import { formatRupiah } from "~/lib/formatRupiah";

const DEFAULTS = {
  page: 1,
  tab: "payments",
  q: "",
  status: "",
  method: "",
  from: "",
  to: "",
  result: "",
  sig: "",
};

/** A5 Payment monitoring. Read-only: no button here changes money (D8). */
export default function Payments() {
  return (
    <Can section="payments" page>
      <PaymentsPage />
    </Can>
  );
}

function PaymentsPage() {
  const [f, set] = useUrlFilters(DEFAULTS);
  return (
    <>
      <PageHeader
        title="Pembayaran"
        lead="Transaksi Midtrans dan log notifikasi mentahnya. Hanya baca: refund dilakukan di dashboard Midtrans."
      />
      <div className="mb-4 flex gap-1 border-b border-zinc-200">
        {[
          ["payments", "Transaksi"],
          ["notifications", "Log notifikasi"],
        ].map(([k, label]) => (
          <button
            key={k}
            type="button"
            onClick={() => set({ tab: k })}
            className={cx(
              "-mb-px border-b-2 px-4 py-2 text-sm font-medium",
              f.tab === k
                ? "border-zinc-900 text-zinc-900"
                : "border-transparent text-zinc-500 hover:text-zinc-800",
            )}
          >
            {label}
          </button>
        ))}
      </div>
      {f.tab === "notifications" ? (
        <NotificationList f={f} set={set} />
      ) : (
        <PaymentList f={f} set={set} />
      )}
    </>
  );
}

type Filters = typeof DEFAULTS;
type Setter = (
  p: Partial<Record<keyof Filters, string | number | null>>,
  o?: { keepPage?: boolean },
) => void;

function PaymentList({ f, set }: { f: Filters; set: Setter }) {
  const navigate = useNavigate();
  const query: AdminPaymentsListParams = clean({
    page: f.page,
    q: f.q,
    status: f.status,
    method: f.method,
    date_from: f.from ? wibDayStartUtc(f.from) : undefined,
    date_to: f.to ? wibDayStartUtc(addDays(f.to, 1)) : undefined,
  });
  const list = usePayments(query);
  const { page: _p, ...exportQuery } = query;
  return (
    <Panel
      actions={
        <ExportButton
          section="payments"
          file="pembayaran"
          call={() => api.adminExports.adminExportsPayments(exportQuery, { format: "blob" })}
        />
      }
    >
      <Toolbar>
        <SearchBox
          value={f.q}
          onSearch={(q) => set({ q })}
          placeholder="No. pesanan atau ID transaksi…"
        />
        <Select
          aria-label={ta.status}
          className="md:w-40"
          value={f.status}
          onChange={(e) => set({ status: e.target.value })}
        >
          <option value="">Semua status</option>
          {Object.entries(PAYMENT_STATUS).map(([k, v]) => (
            <option key={k} value={k}>
              {v.label}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Metode"
          className="md:w-40"
          value={f.method}
          onChange={(e) => set({ method: e.target.value })}
        >
          <option value="">Semua metode</option>
          {Object.entries(PAYMENT_METHOD).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </Select>
        <label className="text-xs text-zinc-500">
          {ta.dateFrom}
          <Input type="date" value={f.from} onChange={(e) => set({ from: e.target.value })} />
        </label>
        <label className="text-xs text-zinc-500">
          {ta.dateTo}
          <Input type="date" value={f.to} onChange={(e) => set({ to: e.target.value })} />
        </label>
      </Toolbar>
      {list.isPending ? (
        <Loading />
      ) : list.isError ? (
        <ErrorNote text={errorMessage(list.error)} />
      ) : (
        <>
          <DataTable
            rows={list.data.items}
            rowKey={(p) => p.id}
            onRowClick={(p) => void navigate(`/admin/payments/${p.id}`)}
            empty="Belum ada transaksi."
            columns={[
              {
                key: "o",
                header: "Pesanan",
                cell: (p) => <span className="font-medium">{p.order_number}</span>,
              },
              { key: "t", header: "Waktu", cell: (p) => fmtDateTime(p.created_at) },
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
            ]}
          />
          <Pager
            page={list.data.page}
            pageSize={list.data.page_size}
            total={list.data.total}
            onPage={(page) => set({ page }, { keepPage: true })}
          />
        </>
      )}
    </Panel>
  );
}

function NotificationList({ f, set }: { f: Filters; set: Setter }) {
  const list = useNotifications(
    clean({
      page: f.page,
      q: f.q,
      result: f.result,
      signature_valid: f.sig === "" ? undefined : f.sig === "true",
    }),
  );
  const [open, setOpen] = useState<NotificationRead | null>(null);
  return (
    <Panel>
      <Toolbar>
        <SearchBox value={f.q} onSearch={(q) => set({ q })} placeholder="No. pesanan…" />
        <Select
          aria-label="Hasil"
          className="md:w-48"
          value={f.result}
          onChange={(e) => set({ result: e.target.value })}
        >
          <option value="">Semua hasil</option>
          {Object.entries(NOTIFICATION_RESULT).map(([k, v]) => (
            <option key={k} value={k}>
              {v.label}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Tanda tangan"
          className="md:w-48"
          value={f.sig}
          onChange={(e) => set({ sig: e.target.value })}
        >
          <option value="">Semua tanda tangan</option>
          <option value="false">Tidak valid saja</option>
          <option value="true">Valid saja</option>
        </Select>
      </Toolbar>
      {list.isPending ? (
        <Loading />
      ) : list.isError ? (
        <ErrorNote text={errorMessage(list.error)} />
      ) : (
        <>
          <NotificationTable rows={list.data.items} onOpen={setOpen} />
          <Pager
            page={list.data.page}
            pageSize={list.data.page_size}
            total={list.data.total}
            onPage={(page) => set({ page }, { keepPage: true })}
          />
        </>
      )}
      {open ? <PayloadModal n={open} onClose={() => setOpen(null)} /> : null}
    </Panel>
  );
}

function NotificationTable({
  rows,
  onOpen,
}: {
  rows: NotificationRead[];
  onOpen: (n: NotificationRead) => void;
}) {
  return (
    <DataTable
      rows={rows}
      rowKey={(n) => n.id}
      onRowClick={onOpen}
      empty="Belum ada notifikasi."
      columns={[
        { key: "t", header: "Diterima", cell: (n) => fmtDateTime(n.received_at) },
        { key: "o", header: "Pesanan", cell: (n) => n.order_number ?? "–" },
        { key: "s", header: "Status Midtrans", cell: (n) => n.transaction_status ?? "–" },
        {
          key: "sig",
          header: "Tanda tangan",
          cell: (n) =>
            n.signature_valid ? (
              <Badge tone="green">Valid</Badge>
            ) : (
              <Badge tone="red">Tidak valid</Badge>
            ),
        },
        {
          key: "r",
          header: "Hasil",
          cell: (n) => (
            <Badge tone={NOTIFICATION_RESULT[n.result]?.tone}>
              {NOTIFICATION_RESULT[n.result]?.label ?? n.result}
            </Badge>
          ),
        },
      ]}
    />
  );
}

function PayloadModal({ n, onClose }: { n: NotificationRead; onClose: () => void }) {
  return (
    <Modal
      open
      onOpenChange={(o) => !o && onClose()}
      title="Isi notifikasi"
      wide
      footer={<Button onClick={onClose}>{ta.close}</Button>}
    >
      {n.error ? <p className="mb-2 text-sm text-red-700">{n.error}</p> : null}
      <pre className="max-h-96 overflow-auto rounded bg-zinc-100 p-3 text-xs">
        {JSON.stringify(n.payload, null, 2)}
      </pre>
    </Modal>
  );
}

/** A5 payment detail: /admin/payments/:paymentId */
export function PaymentDetailRoute() {
  const { paymentId = "" } = useParams();
  const q = usePayment(paymentId);
  const [open, setOpen] = useState<NotificationRead | null>(null);
  return (
    <Can section="payments" action="view" page>
      {q.isPending ? (
        <Loading />
      ) : q.isError ? (
        <ErrorNote text={errorMessage(q.error)} />
      ) : (
        <>
          <PageHeader
            title={`Pembayaran ${q.data.payment.order_number ?? ""}`}
            back={{ to: "/admin/payments", label: "Pembayaran" }}
          />
          <div className="grid gap-6 lg:grid-cols-2">
            <Panel title="Transaksi">
              <dl className="space-y-2 text-sm">
                {[
                  [
                    "Status",
                    <Badge key="s" tone={PAYMENT_STATUS[q.data.payment.status]?.tone}>
                      {PAYMENT_STATUS[q.data.payment.status]?.label ?? q.data.payment.status}
                    </Badge>,
                  ],
                  [
                    "Metode",
                    q.data.payment.method
                      ? (PAYMENT_METHOD[q.data.payment.method] ?? q.data.payment.method)
                      : "–",
                  ],
                  ["Jumlah", formatRupiah(q.data.payment.gross_amount)],
                  [
                    "ID transaksi",
                    <code key="id" className="text-xs">
                      {q.data.payment.transaction_id ?? "–"}
                    </code>,
                  ],
                  ["Nomor VA", q.data.payment.va_number ?? "–"],
                  ["Fraud status", q.data.payment.fraud_status ?? "–"],
                  ["Dibuat", fmtDateTime(q.data.payment.created_at)],
                  ["Dibayar", fmtDateTime(q.data.payment.paid_at)],
                ].map(([k, v]) => (
                  <div key={String(k)} className="flex justify-between gap-4">
                    <dt className="text-zinc-500">{k}</dt>
                    <dd className="text-right">{v}</dd>
                  </div>
                ))}
              </dl>
              <Link
                to={`/admin/orders/${q.data.payment.order_id}`}
                className="mt-4 inline-block text-sm underline"
              >
                Buka pesanan
              </Link>
            </Panel>
            <Panel title="Notifikasi untuk pesanan ini">
              <NotificationTable rows={q.data.notifications} onOpen={setOpen} />
            </Panel>
          </div>
          {open ? <PayloadModal n={open} onClose={() => setOpen(null)} /> : null}
        </>
      )}
    </Can>
  );
}
