import { Link } from "react-router";

import { errorMessage } from "~/api/queries/admin/common";
import { useDashboard } from "~/api/queries/admin/reports";
import { LineChart } from "~/components/admin/charts/LineChart";
import { Can } from "~/components/admin/Guard";
import { ErrorNote, Loading, PageHeader, Panel, Stat } from "~/components/admin/ui";
import { fmtDate } from "~/lib/admin/format";
import { usePermissions } from "~/lib/admin/permissions";
import { formatRupiah } from "~/lib/formatRupiah";

/** A12 Dashboard home. */
export default function Dashboard() {
  const { can, me } = usePermissions();
  if (!can("dashboard")) {
    return (
      <>
        <PageHeader
          title={`Halo, ${me.data?.name ?? me.data?.email ?? ""}`}
          lead="Pilih menu di samping untuk mulai bekerja."
        />
      </>
    );
  }
  return (
    <Can section="dashboard" page>
      <Home />
    </Can>
  );
}

function Home() {
  const { can } = usePermissions();
  const d = useDashboard();
  if (d.isPending) return <Loading />;
  if (d.isError) return <ErrorNote text={errorMessage(d.error)} />;
  const x = d.data;
  return (
    <>
      <PageHeader title="Dasbor" lead="Angka hari ini dihitung langsung (WIB)." />
      <div className="mb-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Stat
          label="Pendapatan hari ini"
          value={formatRupiah(x.today_revenue)}
          hint={`${x.today_orders} pesanan`}
        />
        <Stat
          label="Pendapatan bulan ini"
          value={formatRupiah(x.month_revenue)}
          hint={`${x.month_orders} pesanan`}
        />
        <Link to="/admin/orders?status=paid" className="block">
          <Stat
            label="Menunggu dikemas"
            value={x.awaiting_processing}
            hint={`${x.pending_payment} menunggu pembayaran`}
          />
        </Link>
        <Link to="/admin/inventory?low_stock=true" className="block">
          <Stat label="Varian stok rendah" value={x.low_stock_variants} hint="Klik untuk melihat" />
        </Link>
      </div>
      {(x.reorder_due ?? 0) > 0 ? (
        <Panel
          title={`Waktunya pesan ulang: ${x.reorder_due} varian`}
          className="mb-6 border-amber-300 bg-amber-50"
          actions={
            can("marketplace") ? (
              <Link
                to="/admin/marketplace?tab=stok&reorder_due=true"
                className="text-sm font-medium text-zinc-800 underline"
              >
                Lihat semua
              </Link>
            ) : null
          }
        >
          <ul className="space-y-1 text-sm">
            {(x.reorder_reminders ?? []).map((r) => (
              <li key={r.variant_id} className="flex flex-wrap justify-between gap-2">
                <span>
                  {r.product_name} · {r.variant_name} <code className="text-xs">{r.sku}</code>
                </span>
                <span className="text-zinc-700">
                  stok {r.stock}, pesan sebelum <strong>{fmtDate(r.reorder_date)}</strong>
                </span>
              </li>
            ))}
          </ul>
        </Panel>
      ) : null}
      <Panel title="Penjualan 30 hari terakhir">
        <LineChart
          label="Pendapatan harian 30 hari terakhir"
          points={x.last_30_days.map((p) => ({ date: p.period, value: p.revenue }))}
        />
        <details className="mt-3 text-sm">
          <summary className="cursor-pointer text-zinc-600">Lihat angka</summary>
          <table className="mt-2 w-full text-xs">
            <thead>
              <tr className="text-left text-zinc-500">
                <th className="py-1">Tanggal</th>
                <th className="py-1 text-right">Pesanan</th>
                <th className="py-1 text-right">Pendapatan</th>
              </tr>
            </thead>
            <tbody>
              {x.last_30_days.map((p) => (
                <tr key={p.period} className="border-t border-zinc-100">
                  <td className="py-1">{p.period}</td>
                  <td className="py-1 text-right">{p.orders}</td>
                  <td className="py-1 text-right">{formatRupiah(p.revenue)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      </Panel>
    </>
  );
}
