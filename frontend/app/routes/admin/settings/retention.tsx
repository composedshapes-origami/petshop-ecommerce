import { useState } from "react";

import type { RetentionRead } from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import { useRetention, useUpdateRetention } from "~/api/queries/admin/retention";
import { Can } from "~/components/admin/Guard";
import {
  Button,
  DataTable,
  ErrorNote,
  Field,
  Input,
  Loading,
  PageHeader,
  Panel,
  Stat,
} from "~/components/admin/ui";
import { fmtDate, fmtDateTime, fmtNumber } from "~/lib/admin/format";
import { retentionApi, validateRetention } from "~/lib/admin/formRules";
import { useFormErrors } from "~/lib/useFormErrors";

const TABLES: Record<string, string> = {
  orders: "Pesanan selesai/batal (beserta item, pembayaran, riwayat status)",
  payment_notifications: "Log notifikasi Midtrans",
  shipping_notifications: "Log notifikasi KiriminAja",
  marketplace_orders: "Pesanan marketplace",
  stock_movements: "Riwayat stok",
  sales_events: "Data penjualan (laporan)",
};

/** A20 Data retention (R25): SUPERADMIN only, every change in the activity log (D27). */
export default function Retention() {
  return (
    <Can superOnly page>
      <Loader />
    </Can>
  );
}

function Loader() {
  const data = useRetention();
  if (data.isPending) return <Loading />;
  if (data.isError) return <ErrorNote text={errorMessage(data.error)} />;
  return <Editor key={`${data.data.years}-${data.data.updated_at ?? ""}`} data={data.data} />;
}

function Editor({ data }: { data: RetentionRead }) {
  const update = useUpdateRetention();
  const [years, setYears] = useState<number | null>(data.years);
  const errors = useFormErrors(validateRetention({ years }, data.min_years), [years], retentionApi);
  const due = Object.entries(data.due);
  const last = data.last_run_result as { removed?: Record<string, number> } | null;

  return (
    <>
      <PageHeader
        title="Retensi Data"
        lead="Berapa lama data bisnis disimpan. Data yang lebih tua dihapus otomatis setiap bulan. Log aktivitas admin punya aturannya sendiri (18 bulan)."
      />
      <div className="mb-6 grid gap-4 md:grid-cols-3">
        <Stat label="Masa simpan sekarang" value={`${data.years} tahun`} />
        <Stat
          label="Garansi terpanjang"
          value={
            data.longest_warranty_months ? `${data.longest_warranty_months} bulan` : "Tidak ada"
          }
          hint={data.longest_warranty_product ?? "Belum ada produk bergaransi"}
        />
        <Stat
          label="Dihapus jika lebih tua dari"
          value={fmtDate(data.cutoff)}
          hint="Dijalankan tanggal 1 setiap bulan"
        />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <Panel title="Ubah masa simpan">
          <Field
            label="Masa simpan data (tahun)"
            required
            hint={`Minimal ${data.min_years} tahun (garansi terpanjang). Tanyakan juga ke akuntan berapa lama catatan pajak wajib disimpan.`}
            error={errors.of("years")}
          >
            {(id) => (
              <Input
                id={id}
                type="number"
                min={data.min_years}
                max={50}
                className="md:w-40"
                value={years ?? ""}
                onChange={(e) => setYears(e.target.value === "" ? null : Number(e.target.value))}
              />
            )}
          </Field>
          <p className="mb-4 text-sm text-zinc-600">
            Mencakup pesanan, pembayaran, pesanan marketplace, riwayat stok dan data penjualan.
            Perubahan tercatat di Log Aktivitas.
          </p>
          <Button
            variant="primary"
            busy={update.isPending}
            disabled={years === data.years}
            onClick={() => void errors.submit(() => update.mutateAsync({ years: years ?? 0 }))}
          >
            Simpan
          </Button>
          {data.updated_at ? (
            <p className="mt-3 text-xs text-zinc-500">
              Terakhir diubah {fmtDateTime(data.updated_at)}
              {data.updated_by_email ? ` oleh ${data.updated_by_email}` : ""}.
            </p>
          ) : null}
        </Panel>
        <Panel title="Penghapusan berikutnya">
          <DataTable
            rows={due}
            rowKey={([k]) => k}
            columns={[
              { key: "t", header: "Data", cell: ([k]) => TABLES[k] ?? k },
              {
                key: "n",
                header: "Akan dihapus",
                align: "right",
                cell: ([, n]) => fmtNumber(n),
              },
              {
                key: "l",
                header: "Dihapus terakhir",
                align: "right",
                cell: ([k]) => fmtNumber(last?.removed?.[k] ?? null),
              },
            ]}
          />
          <p className="mt-3 text-xs text-zinc-500">
            {data.last_run_at
              ? `Terakhir dijalankan ${fmtDateTime(data.last_run_at)}.`
              : "Belum pernah dijalankan."}{" "}
            Pesanan yang belum selesai (mis. masih dikirim) tidak pernah dihapus.
          </p>
        </Panel>
      </div>
    </>
  );
}
