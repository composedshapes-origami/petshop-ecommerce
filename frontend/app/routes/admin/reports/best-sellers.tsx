import { api } from "~/api/client";
import type { AdminReportsBestSellersParams } from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import { useBestSellers } from "~/api/queries/admin/reports";
import { BarChart } from "~/components/admin/charts/BarChart";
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
  Toolbar,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { useUrlFilters } from "~/lib/admin/filters";
import { addDays, todayWib } from "~/lib/admin/format";
import { formatRupiah } from "~/lib/formatRupiah";

const today = todayWib();
const DEFAULTS = {
  from: addDays(today, -29),
  to: today,
  by: "quantity",
  level: "product",
  limit: 20,
};

/** A9 Best sellers. */
export default function BestSellers() {
  return (
    <Can section="reports" page>
      <Report />
    </Can>
  );
}

function Report() {
  const [f, set] = useUrlFilters(DEFAULTS);
  const q: AdminReportsBestSellersParams = {
    date_from: f.from,
    date_to: f.to,
    by: f.by as "quantity" | "revenue",
    level: f.level as "product" | "variant",
    limit: f.limit,
  };
  const r = useBestSellers(q);
  const byRevenue = f.by === "revenue";
  return (
    <>
      <PageHeader
        title="Produk terlaris"
        lead="Bersih dari refund."
        actions={
          <ExportButton
            section="reports"
            file="produk-terlaris"
            call={() => api.adminExports.adminExportsBestSellers(q, { format: "blob" })}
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
            aria-label="Berdasarkan"
            className="md:w-44"
            value={f.by}
            onChange={(e) => set({ by: e.target.value })}
          >
            <option value="quantity">Jumlah terjual</option>
            <option value="revenue">Pendapatan</option>
          </Select>
          <Select
            aria-label="Tingkat"
            className="md:w-36"
            value={f.level}
            onChange={(e) => set({ level: e.target.value })}
          >
            <option value="product">Per produk</option>
            <option value="variant">Per varian</option>
          </Select>
          <Select
            aria-label="Jumlah"
            className="md:w-28"
            value={String(f.limit)}
            onChange={(e) => set({ limit: Number(e.target.value) })}
          >
            {[10, 20, 50, 100].map((n) => (
              <option key={n} value={n}>
                Top {n}
              </option>
            ))}
          </Select>
        </Toolbar>
      </Panel>
      {r.isPending ? (
        <Loading />
      ) : r.isError ? (
        <ErrorNote text={errorMessage(r.error)} />
      ) : (
        <div className="grid gap-6 xl:grid-cols-2">
          <Panel title={byRevenue ? "Pendapatan" : "Terjual"}>
            {r.data.items.length ? (
              <BarChart
                label="Produk terlaris"
                bars={r.data.items.map((i) => ({
                  label: i.variant_name ? `${i.product_name} · ${i.variant_name}` : i.product_name,
                  value: byRevenue ? i.revenue : i.quantity,
                }))}
                format={(n) => (byRevenue ? formatRupiah(n) : String(n))}
              />
            ) : (
              <p className="text-sm text-zinc-500">Belum ada penjualan di rentang ini.</p>
            )}
          </Panel>
          <Panel title="Tabel">
            <DataTable
              rows={r.data.items}
              rowKey={(i) => `${i.product_id}-${i.variant_id ?? ""}`}
              columns={[
                { key: "r", header: "#", cell: (i) => i.rank },
                {
                  key: "p",
                  header: "Produk",
                  cell: (i) => (
                    <div>
                      <p className="font-medium">{i.product_name}</p>
                      {i.variant_name ? (
                        <p className="text-xs text-zinc-500">
                          {i.variant_name} · {i.sku}
                        </p>
                      ) : null}
                    </div>
                  ),
                },
                { key: "q", header: "Terjual", align: "right", cell: (i) => i.quantity },
                {
                  key: "v",
                  header: "Pendapatan",
                  align: "right",
                  cell: (i) => formatRupiah(i.revenue),
                },
              ]}
            />
          </Panel>
        </div>
      )}
    </>
  );
}
