import type { AttributionRow } from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import { useAttributionReport } from "~/api/queries/admin/reports";
import { BarChart } from "~/components/admin/charts/BarChart";
import { Can } from "~/components/admin/Guard";
import {
  DataTable,
  ErrorNote,
  Input,
  Loading,
  PageHeader,
  Panel,
  Stat,
  Toolbar,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { useUrlFilters } from "~/lib/admin/filters";
import { addDays, todayWib } from "~/lib/admin/format";
import { formatRupiah } from "~/lib/formatRupiah";

const today = todayWib();
const DEFAULTS = { from: addDays(today, -29), to: today };

/** Plain labels for the values the report fills in itself (D42). */
const LABELS: Record<string, string> = {
  "(direct)": "Langsung / tidak diketahui",
  "(none)": "–",
  cpc: "cpc (iklan berbayar)",
  paid_social: "paid_social (iklan media sosial)",
};
const label = (v: string) => LABELS[v] ?? v;
const rowName = (r: AttributionRow) =>
  [label(r.source), r.medium === "(none)" ? null : r.medium, r.campaign]
    .filter(Boolean)
    .join(" · ");

/** A21 Sumber Iklan: which ad links bring paid orders (R26). First touch, ad-blocker proof. */
export default function AttributionReport() {
  return (
    <Can section="reports" page>
      <Report />
    </Can>
  );
}

function Report() {
  const [f, set] = useUrlFilters(DEFAULTS);
  const r = useAttributionReport({ date_from: f.from, date_to: f.to });
  return (
    <>
      <PageHeader
        title="Sumber iklan"
        lead="Pesanan lunas menurut tautan pertama yang dibuka pembeli (UTM / ID klik, 30 hari). Refund tidak dihitung."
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
        </Toolbar>
      </Panel>
      {r.isPending ? (
        <Loading />
      ) : r.isError ? (
        <ErrorNote text={errorMessage(r.error)} />
      ) : (
        <>
          <div className="mb-6 grid gap-4 sm:grid-cols-3">
            <Stat label="Pesanan lunas" value={r.data.totals.orders} />
            <Stat label="Pendapatan" value={formatRupiah(r.data.totals.revenue)} />
            <Stat label="Dari tautan iklan" value={`${r.data.totals.attributed_orders} pesanan`} />
          </div>
          <div className="grid gap-6 xl:grid-cols-2">
            <Panel title="Pendapatan per sumber">
              {r.data.rows.length ? (
                <BarChart
                  label="Pendapatan per sumber"
                  bars={r.data.rows
                    .slice(0, 15)
                    .map((x) => ({ label: rowName(x), value: x.revenue }))}
                  format={(n) => formatRupiah(n)}
                />
              ) : (
                <p className="text-sm text-zinc-500">Belum ada pesanan lunas di rentang ini.</p>
              )}
            </Panel>
            <Panel title="Tabel">
              <DataTable
                rows={r.data.rows}
                rowKey={(x) => `${x.source}|${x.medium}|${x.campaign ?? ""}`}
                columns={[
                  { key: "s", header: "Sumber", cell: (x) => label(x.source) },
                  { key: "m", header: "Medium", cell: (x) => label(x.medium) },
                  { key: "c", header: "Kampanye", cell: (x) => x.campaign ?? "–" },
                  { key: "o", header: "Pesanan", align: "right", cell: (x) => x.orders },
                  {
                    key: "v",
                    header: "Pendapatan",
                    align: "right",
                    cell: (x) => formatRupiah(x.revenue),
                  },
                  {
                    key: "a",
                    header: "Rata-rata",
                    align: "right",
                    cell: (x) => formatRupiah(x.average_order_value),
                  },
                  {
                    key: "p",
                    header: "Porsi",
                    align: "right",
                    cell: (x) => `${Math.round(x.share * 100)}%`,
                  },
                ]}
              />
            </Panel>
          </div>
        </>
      )}
    </>
  );
}
