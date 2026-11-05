import { useNavigate } from "react-router";

import { api } from "~/api/client";
import type { AdminOrdersListParams } from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import { useOrders } from "~/api/queries/admin/sales";
import { ExportButton } from "~/components/admin/ExportButton";
import { Can } from "~/components/admin/Guard";
import {
  Badge,
  DataTable,
  ErrorNote,
  Input,
  Loading,
  PageHeader,
  Pager,
  Panel,
  SearchBox,
  Select,
  Toolbar,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { clean, useUrlFilters } from "~/lib/admin/filters";
import { addDays, fmtDateTime, wibDayStartUtc } from "~/lib/admin/format";
import { ORDER_STATUS, PAYMENT_METHOD, SHIPPING_TIER } from "~/lib/admin/labels";
import { formatRupiah } from "~/lib/formatRupiah";

const DEFAULTS = {
  page: 1,
  q: "",
  status: "",
  payment_method: "",
  shipping_tier: "",
  from: "",
  to: "",
  sort: "newest",
};

/** A4 Orders. */
export default function Orders() {
  return (
    <Can section="orders" page>
      <OrderList />
    </Can>
  );
}

function OrderList() {
  const navigate = useNavigate();
  const [f, set] = useUrlFilters(DEFAULTS);
  const query: AdminOrdersListParams = clean({
    page: f.page,
    q: f.q,
    status: (f.status || undefined) as AdminOrdersListParams["status"],
    payment_method: f.payment_method,
    shipping_tier: (f.shipping_tier || undefined) as AdminOrdersListParams["shipping_tier"],
    date_from: f.from ? wibDayStartUtc(f.from) : undefined,
    date_to: f.to ? wibDayStartUtc(addDays(f.to, 1)) : undefined,
    sort: f.sort as AdminOrdersListParams["sort"],
  });
  const list = useOrders(query);
  const { page: _p, ...exportQuery } = query;

  return (
    <>
      <PageHeader
        title="Pesanan"
        lead="Status “Dibayar” hanya datang dari Midtrans. Admin melanjutkan: dikemas, dikirim, diterima, selesai."
        actions={
          <ExportButton
            section="orders"
            file="pesanan"
            call={() => api.adminExports.adminExportsOrders(exportQuery, { format: "blob" })}
          />
        }
      />
      <Panel>
        <Toolbar>
          <SearchBox
            value={f.q}
            onSearch={(q) => set({ q })}
            placeholder="No. pesanan, nama, email, resi…"
          />
          <Select
            aria-label={ta.status}
            className="md:w-44"
            value={f.status}
            onChange={(e) => set({ status: e.target.value })}
          >
            <option value="">Semua status</option>
            {Object.entries(ORDER_STATUS).map(([k, v]) => (
              <option key={k} value={k}>
                {v.label}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Pembayaran"
            className="md:w-40"
            value={f.payment_method}
            onChange={(e) => set({ payment_method: e.target.value })}
          >
            <option value="">Semua metode</option>
            {Object.entries(PAYMENT_METHOD).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Pengiriman"
            className="md:w-40"
            value={f.shipping_tier}
            onChange={(e) => set({ shipping_tier: e.target.value })}
          >
            <option value="">Semua pengiriman</option>
            {Object.entries(SHIPPING_TIER).map(([k, v]) => (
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
          <Select
            aria-label="Urutkan"
            className="md:w-40"
            value={f.sort}
            onChange={(e) => set({ sort: e.target.value })}
          >
            <option value="newest">Terbaru</option>
            <option value="oldest">Terlama</option>
            <option value="total_desc">Total terbesar</option>
            <option value="total_asc">Total terkecil</option>
          </Select>
        </Toolbar>
        {list.isPending ? (
          <Loading />
        ) : list.isError ? (
          <ErrorNote text={errorMessage(list.error)} />
        ) : (
          <>
            <DataTable
              rows={list.data.items}
              rowKey={(o) => o.id}
              onRowClick={(o) => void navigate(`/admin/orders/${o.id}`)}
              empty="Belum ada pesanan."
              columns={[
                {
                  key: "n",
                  header: "No. pesanan",
                  cell: (o) => <span className="font-medium">{o.number}</span>,
                },
                { key: "t", header: "Tanggal", cell: (o) => fmtDateTime(o.created_at) },
                {
                  key: "c",
                  header: "Pelanggan",
                  cell: (o) => (
                    <div>
                      <p>{o.customer_name ?? "–"}</p>
                      <p className="text-xs text-zinc-500">{o.customer_email}</p>
                    </div>
                  ),
                },
                {
                  key: "s",
                  header: ta.status,
                  cell: (o) => (
                    <Badge tone={ORDER_STATUS[o.status]?.tone}>
                      {ORDER_STATUS[o.status]?.label ?? o.status}
                    </Badge>
                  ),
                },
                {
                  key: "pm",
                  header: "Bayar",
                  cell: (o) =>
                    o.payment_method ? (PAYMENT_METHOD[o.payment_method] ?? o.payment_method) : "–",
                },
                { key: "i", header: "Barang", align: "right", cell: (o) => o.item_count },
                { key: "tot", header: "Total", align: "right", cell: (o) => formatRupiah(o.total) },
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
    </>
  );
}
