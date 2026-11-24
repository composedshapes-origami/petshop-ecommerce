import type { SearchTermRow } from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import { useSearchTermsReport } from "~/api/queries/admin/reports";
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

const today = todayWib();
const DEFAULTS = { from: addDays(today, -29), to: today };

const columns = [
  { key: "t", header: "Kata kunci", cell: (x: SearchTermRow) => x.term },
  { key: "n", header: "Dicari", align: "right" as const, cell: (x: SearchTermRow) => x.searches },
  {
    key: "r",
    header: "Hasil terakhir",
    align: "right" as const,
    cell: (x: SearchTermRow) => `${x.last_result_count} produk`,
  },
];

/** A22 Kata kunci populer: what shoppers search for in the shop, and what finds nothing (R26). */
export default function SearchTermsReport() {
  return (
    <Can section="reports" page>
      <Report />
    </Can>
  );
}

function Report() {
  const [f, set] = useUrlFilters(DEFAULTS);
  const r = useSearchTermsReport({ date_from: f.from, date_to: f.to, limit: 50 });
  return (
    <>
      <PageHeader
        title="Kata kunci populer"
        lead="Pencarian di toko ini saja. Kata kunci Google (pencarian organik) ada di Google Search Console, bukan di sini atau di GA4."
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
          <div className="mb-6 grid gap-4 sm:grid-cols-2">
            <Stat label="Pencarian" value={r.data.total_searches} />
            <Stat
              label="Tanpa hasil"
              value={r.data.zero_result_searches}
              hint="Produk yang dicari tapi tidak ada, atau perlu tag/nama lain"
            />
          </div>
          <div className="grid gap-6 xl:grid-cols-2">
            <Panel title="Paling sering dicari">
              {r.data.top.length ? (
                <>
                  <BarChart
                    label="Paling sering dicari"
                    bars={r.data.top
                      .slice(0, 15)
                      .map((x) => ({ label: x.term, value: x.searches }))}
                    format={(n) => String(n)}
                  />
                  <div className="mt-4">
                    <DataTable rows={r.data.top} rowKey={(x) => x.term} columns={columns} />
                  </div>
                </>
              ) : (
                <p className="text-sm text-zinc-500">Belum ada pencarian di rentang ini.</p>
              )}
            </Panel>
            <Panel title="Tanpa hasil">
              <DataTable
                rows={r.data.zero_results}
                rowKey={(x) => x.term}
                columns={columns}
                empty="Semua pencarian menemukan produk."
              />
            </Panel>
          </div>
        </>
      )}
    </>
  );
}
