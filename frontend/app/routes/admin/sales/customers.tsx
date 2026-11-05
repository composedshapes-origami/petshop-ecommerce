import { useNavigate, useParams } from "react-router";

import { api } from "~/api/client";
import type { AdminCustomersListParams } from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import { useCustomer, useCustomers } from "~/api/queries/admin/sales";
import { ExportButton } from "~/components/admin/ExportButton";
import { Can } from "~/components/admin/Guard";
import {
  Badge,
  DataTable,
  ErrorNote,
  Loading,
  PageHeader,
  Pager,
  Panel,
  SearchBox,
  Select,
  Stat,
  Toolbar,
} from "~/components/admin/ui";
import { clean, useUrlFilters } from "~/lib/admin/filters";
import { fmtDate, fmtDateTime } from "~/lib/admin/format";
import { ORDER_STATUS } from "~/lib/admin/labels";
import { formatRupiah } from "~/lib/formatRupiah";

const DEFAULTS = { page: 1, q: "", sort: "newest" };

/** A6 Customer database. */
export default function Customers() {
  return (
    <Can section="customers" page>
      <CustomerList />
    </Can>
  );
}

function CustomerList() {
  const navigate = useNavigate();
  const [f, set] = useUrlFilters(DEFAULTS);
  const query: AdminCustomersListParams = clean({
    page: f.page,
    q: f.q,
    sort: f.sort as AdminCustomersListParams["sort"],
  });
  const list = useCustomers(query);
  const { page: _p, ...exportQuery } = query;
  return (
    <>
      <PageHeader
        title="Pelanggan"
        lead="Total belanja dihitung dari pesanan yang sudah dibayar dan tidak direfund."
        actions={
          <ExportButton
            section="customers"
            file="pelanggan"
            call={() => api.adminExports.adminExportsCustomers(exportQuery, { format: "blob" })}
          />
        }
      />
      <Panel>
        <Toolbar>
          <SearchBox value={f.q} onSearch={(q) => set({ q })} placeholder="Nama, email, telepon…" />
          <Select
            aria-label="Urutkan"
            className="md:w-52"
            value={f.sort}
            onChange={(e) => set({ sort: e.target.value })}
          >
            <option value="newest">Terbaru daftar</option>
            <option value="spend_desc">Belanja terbanyak</option>
            <option value="orders_desc">Pesanan terbanyak</option>
            <option value="last_order_desc">Pesanan terakhir</option>
            <option value="email">Email A–Z</option>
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
              rowKey={(c) => c.id}
              onRowClick={(c) => void navigate(`/admin/customers/${c.id}`)}
              empty="Belum ada pelanggan."
              columns={[
                {
                  key: "c",
                  header: "Pelanggan",
                  cell: (c) => (
                    <div>
                      <p className="font-medium">{c.name ?? "–"}</p>
                      <p className="text-xs text-zinc-500">{c.email}</p>
                    </div>
                  ),
                },
                { key: "p", header: "Telepon", cell: (c) => c.phone ?? "–" },
                { key: "o", header: "Pesanan", align: "right", cell: (c) => c.order_count },
                {
                  key: "s",
                  header: "Total belanja",
                  align: "right",
                  cell: (c) => formatRupiah(c.total_spend),
                },
                { key: "l", header: "Pesanan terakhir", cell: (c) => fmtDate(c.last_order_at) },
                { key: "j", header: "Terdaftar", cell: (c) => fmtDate(c.created_at) },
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

/** A6 customer detail: /admin/customers/:userId */
export function CustomerDetailRoute() {
  const navigate = useNavigate();
  const { userId = "" } = useParams();
  const q = useCustomer(userId);
  return (
    <Can section="customers" action="view" page>
      {q.isPending ? (
        <Loading />
      ) : q.isError ? (
        <ErrorNote text={errorMessage(q.error)} />
      ) : (
        <>
          <PageHeader
            title={q.data.name ?? q.data.email}
            lead={`${q.data.email}${q.data.phone ? ` · ${q.data.phone}` : ""} · terdaftar ${fmtDate(q.data.created_at)}`}
            back={{ to: "/admin/customers", label: "Pelanggan" }}
          />
          <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Pesanan dibayar" value={q.data.order_count} />
            <Stat label="Total belanja" value={formatRupiah(q.data.total_spend)} />
            <Stat label="Rata-rata pesanan" value={formatRupiah(q.data.average_order_value)} />
            <Stat label="Refund" value={q.data.refunded_count} />
          </div>
          <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
            <Panel title="Pesanan terbaru">
              <DataTable
                rows={q.data.recent_orders}
                rowKey={(o) => o.id}
                onRowClick={(o) => void navigate(`/admin/orders/${o.id}`)}
                empty="Belum ada pesanan."
                columns={[
                  {
                    key: "n",
                    header: "No.",
                    cell: (o) => <span className="font-medium">{o.number}</span>,
                  },
                  { key: "t", header: "Tanggal", cell: (o) => fmtDateTime(o.created_at) },
                  {
                    key: "s",
                    header: "Status",
                    cell: (o) => (
                      <Badge tone={ORDER_STATUS[o.status]?.tone}>
                        {ORDER_STATUS[o.status]?.label ?? o.status}
                      </Badge>
                    ),
                  },
                  {
                    key: "tot",
                    header: "Total",
                    align: "right",
                    cell: (o) => formatRupiah(o.total),
                  },
                ]}
              />
            </Panel>
            <Panel title="Alamat">
              {q.data.addresses.length === 0 ? (
                <p className="text-sm text-zinc-500">Belum ada alamat tersimpan.</p>
              ) : (
                <ul className="space-y-3 text-sm">
                  {q.data.addresses.map((a) => (
                    <li key={a.id}>
                      <p className="font-medium">
                        {a.label || a.recipient}{" "}
                        {a.is_default ? <Badge tone="blue">Utama</Badge> : null}
                      </p>
                      <p className="text-zinc-600">
                        {a.recipient} · {a.phone}
                      </p>
                      <p className="text-zinc-600">
                        {[a.street, a.district, a.city, a.province, a.postal_code].join(", ")}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        </>
      )}
    </Can>
  );
}
