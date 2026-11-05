import { api } from "~/api/client";
import { errorMessage } from "~/api/queries/admin/common";
import { useSalesReport } from "~/api/queries/admin/reports";
import { LineChart } from "~/components/admin/charts/LineChart";
import { ExportButton } from "~/components/admin/ExportButton";
import { Can } from "~/components/admin/Guard";
import {
  DataTable,
  ErrorNote,
  Input,
  Loading,
  PageHeader,
  Panel,
  Select,
  Stat,
  Toolbar,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { useUrlFilters } from "~/lib/admin/filters";
import { addDays, todayWib } from "~/lib/admin/format";
import { formatRupiah } from "~/lib/formatRupiah";

const today = todayWib();
const DEFAULTS = { from: addDays(today, -29), to: today, g: "day" };
const GRAN = { day: "Harian", week: "Mingguan", month: "Bulanan" } as const;

/** A8 Sales report (continuous aggregates, D5). Dates are WIB days. */
export default function SalesReport() {
  return (
    <Can section="reports" page>
      <Report />
    </Can>
  );
}

function Report() {
  const [f, set] = useUrlFilters(DEFAULTS);
  const q = { date_from: f.from, date_to: f.to, granularity: f.g as keyof typeof GRAN };
  const r = useSalesReport(q);
  return (
    <>
      <PageHeader
        title="Laporan penjualan"
        lead="Bersih dari refund. Pendapatan termasuk ongkir; pendapatan produk sudah dikurangi diskon voucher."
        actions={
          <ExportButton
            section="reports"
            file="laporan-penjualan"
            call={() => api.adminExports.adminExportsSales(q, { format: "blob" })}
          />
        }
      />
      <Panel className="mb-6">
        <Toolbar>
          <label className="text-xs text-zinc-500">
            {ta.dateFrom}
            <Input
              type="date"
              value={f.from}
              max={f.to}
              onChange={(e) => set({ from: e.target.value })}
            />
          </label>
          <label className="text-xs text-zinc-500">
            {ta.dateTo}
            <Input
              type="date"
              value={f.to}
              min={f.from}
              onChange={(e) => set({ to: e.target.value })}
            />
          </label>
          <Select
            aria-label="Periode"
            className="md:w-36"
            value={f.g}
            onChange={(e) => set({ g: e.target.value })}
          >
            {Object.entries(GRAN).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </Select>
          <div className="flex gap-1">
            {[7, 30, 90].map((n) => (
              <button
                key={n}
                type="button"
                className="rounded-md border border-zinc-300 px-3 py-2 text-xs hover:bg-zinc-100"
                onClick={() => set({ from: addDays(today, -(n - 1)), to: today })}
              >
                {n} hari
              </button>
            ))}
          </div>
        </Toolbar>
      </Panel>
      {r.isPending ? (
        <Loading />
      ) : r.isError ? (
        <ErrorNote text={errorMessage(r.error)} />
      ) : (
        <>
          <div className="mb-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Stat label="Pendapatan" value={formatRupiah(r.data.totals.revenue)} />
            <Stat
              label="Pesanan"
              value={r.data.totals.orders}
              hint={`${r.data.totals.items} barang`}
            />
            <Stat
              label="Rata-rata pesanan"
              value={formatRupiah(r.data.totals.average_order_value)}
            />
            <Stat label="Diskon voucher" value={formatRupiah(r.data.totals.discount)} />
          </div>
          <Panel title="Pendapatan" className="mb-6">
            <LineChart
              label="Pendapatan per periode"
              points={r.data.points.map((p) => ({ date: p.period, value: p.revenue }))}
            />
          </Panel>
          <Panel title="Rincian">
            <DataTable
              rows={r.data.points}
              rowKey={(p) => p.period}
              columns={[
                { key: "p", header: "Periode", cell: (p) => p.period },
                { key: "o", header: "Pesanan", align: "right", cell: (p) => p.orders },
                { key: "i", header: "Barang", align: "right", cell: (p) => p.items },
                {
                  key: "r",
                  header: "Pendapatan",
                  align: "right",
                  cell: (p) => formatRupiah(p.revenue),
                },
                {
                  key: "pr",
                  header: "Produk",
                  align: "right",
                  cell: (p) => formatRupiah(p.product_revenue),
                },
                {
                  key: "d",
                  header: "Diskon",
                  align: "right",
                  cell: (p) => formatRupiah(p.discount),
                },
                {
                  key: "a",
                  header: "Rata-rata",
                  align: "right",
                  cell: (p) => formatRupiah(p.average_order_value),
                },
              ]}
            />
          </Panel>
        </>
      )}
    </>
  );
}
