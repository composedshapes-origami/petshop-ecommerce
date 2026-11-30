import { useState } from "react";

import type { PushBroadcastRead } from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import {
  useCancelPushBroadcast,
  useCreatePushBroadcast,
  usePushBroadcasts,
} from "~/api/queries/admin/push";
import { Can } from "~/components/admin/Guard";
import {
  Badge,
  Button,
  ConfirmButton,
  DataTable,
  ErrorNote,
  Field,
  Input,
  Loading,
  PageHeader,
  Panel,
  Stat,
  Textarea,
} from "~/components/admin/ui";
import { fmtDateTime, fmtNumber } from "~/lib/admin/format";
import { usePermissions } from "~/lib/admin/permissions";
import type { ApiFieldMap } from "~/lib/apiFieldErrors";
import { useFormErrors } from "~/lib/useFormErrors";
import { textError } from "~/lib/validation";

const STATUS: Record<PushBroadcastRead["status"], [string, "zinc" | "green" | "yellow" | "red"]> = {
  scheduled: ["Terjadwal", "yellow"],
  sending: ["Mengirim", "yellow"],
  sent: ["Terkirim", "green"],
  cancelled: ["Dibatalkan", "zinc"],
};

const broadcastApi: ApiFieldMap = {
  labels: { title: "Judul", body: "Isi", url: "Tautan", image_url: "Gambar", send_at: "Jadwal" },
  codes: {
    BROADCAST_DAILY_LIMIT: "send_at",
    BROADCAST_IN_PAST: "send_at",
    BROADCAST_TOO_FAR: "send_at",
  },
};

export interface BroadcastForm {
  title: string;
  body: string;
  url: string;
  image_url: string;
  when: "now" | "later";
  at: string; // datetime-local, read as WIB
}

/** A datetime-local value typed in WIB → an ISO instant. */
export function wibToIso(local: string): string | null {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(local)) return null;
  const d = new Date(`${local}:00+07:00`);
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}

export function broadcastErrors(f: BroadcastForm, now = new Date()) {
  const errors: Record<string, string | undefined> = {
    title: textError(f.title, "Judul", { required: true, min: 3, max: 60 }),
    body: textError(f.body, "Isi", { required: true, min: 3, max: 160 }),
    url:
      f.url.startsWith("/") && !f.url.startsWith("//")
        ? undefined
        : "Tautan harus halaman toko sendiri, diawali /",
    image_url:
      !f.image_url || f.image_url.startsWith("https://") || /^\/(?!\/)/.test(f.image_url)
        ? undefined
        : "Gambar harus https:// atau diawali /",
  };
  if (f.when === "later") {
    const iso = wibToIso(f.at);
    errors.send_at = !iso
      ? "Pilih tanggal dan jam kirim."
      : new Date(iso) <= now
        ? "Waktu kirim sudah lewat."
        : undefined;
  }
  return errors;
}

/** A24 Push broadcast (R27, D46): key `content`. One a day, only to "Promo & info toko". */
export default function PushBroadcasts() {
  return (
    <Can section="content" page>
      <Page />
    </Can>
  );
}

function Page() {
  const data = usePushBroadcasts();
  const { can } = usePermissions();
  const cancel = useCancelPushBroadcast();
  if (data.isPending) return <Loading />;
  if (data.isError) return <ErrorNote text={errorMessage(data.error)} />;
  const d = data.data;
  return (
    <>
      <PageHeader
        title="Push Broadcast"
        lead="Kirim promo atau kabar toko sebagai notifikasi ke pelanggan yang menyalakan “Promo & info toko”. Maksimal satu broadcast per hari. Setiap pengiriman tercatat di Log Aktivitas."
      />
      {!d.enabled ? (
        <Panel title="Belum aktif">
          <p className="text-sm text-zinc-600">
            Broadcast notifikasi belum diaktifkan di toko ini. Hubungi developer untuk
            mengaktifkannya.
          </p>
        </Panel>
      ) : (
        <>
          <div className="mb-6 grid gap-4 md:grid-cols-2">
            <Stat label="Pelanggan yang mau promo" value={fmtNumber(d.audience_customers)} />
            <Stat label="Perangkat" value={fmtNumber(d.audience_devices)} />
          </div>
          {can("content", "create") ? <Composer /> : null}
        </>
      )}
      <Panel title="Riwayat" className="mt-6">
        <DataTable
          rows={d.items}
          rowKey={(b) => b.id}
          empty="Belum ada broadcast."
          columns={[
            {
              key: "title",
              header: "Notifikasi",
              cell: (b) => (
                <span>
                  <span className="font-medium">{b.title}</span>
                  <span className="block text-xs text-zinc-500">{b.body}</span>
                </span>
              ),
            },
            { key: "at", header: "Jadwal (WIB)", cell: (b) => fmtDateTime(b.scheduled_at) },
            {
              key: "status",
              header: "Status",
              cell: (b) => <Badge tone={STATUS[b.status][1]}>{STATUS[b.status][0]}</Badge>,
            },
            { key: "sent", header: "Dikirim", cell: (b) => fmtNumber(b.recipients) },
            { key: "ok", header: "Diterima", cell: (b) => fmtNumber(b.delivered) },
            { key: "fail", header: "Gagal", cell: (b) => fmtNumber(b.failed) },
            { key: "by", header: "Oleh", cell: (b) => b.created_by_email ?? "–" },
            {
              key: "actions",
              header: "",
              cell: (b) =>
                b.status === "scheduled" && can("content", "update") ? (
                  <ConfirmButton
                    size="sm"
                    label="Batalkan"
                    title="Batalkan broadcast?"
                    body={`“${b.title}” tidak akan dikirim.`}
                    confirmLabel="Batalkan"
                    onConfirm={() => cancel.mutateAsync(b.id)}
                  />
                ) : null,
            },
          ]}
        />
      </Panel>
    </>
  );
}

const EMPTY: BroadcastForm = {
  title: "",
  body: "",
  url: "/belanja",
  image_url: "",
  when: "now",
  at: "",
};

function Composer() {
  const create = useCreatePushBroadcast();
  const [f, setF] = useState<BroadcastForm>(EMPTY);
  const errors = useFormErrors(broadcastErrors(f), f, broadcastApi);
  const set = <K extends keyof BroadcastForm>(k: K, v: BroadcastForm[K]) =>
    setF((old) => ({ ...old, [k]: v }));

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_22rem]">
      <Panel title="Tulis broadcast">
        <Field label="Judul" required hint={`${f.title.length}/60`} error={errors.of("title")}>
          {(id) => (
            <Input
              id={id}
              maxLength={60}
              value={f.title}
              onChange={(e) => set("title", e.target.value)}
            />
          )}
        </Field>
        <Field label="Isi" required hint={`${f.body.length}/160`} error={errors.of("body")}>
          {(id) => (
            <Textarea
              id={id}
              rows={3}
              maxLength={160}
              value={f.body}
              onChange={(e) => set("body", e.target.value)}
            />
          )}
        </Field>
        <Field
          label="Tautan saat diketuk"
          required
          hint="Halaman toko, misalnya /belanja atau /blog/promo-akhir-tahun"
          error={errors.of("url")}
        >
          {(id) => <Input id={id} value={f.url} onChange={(e) => set("url", e.target.value)} />}
        </Field>
        <Field
          label="Gambar (opsional)"
          hint="Alamat gambar https://. Tidak semua perangkat menampilkannya."
          error={errors.of("image_url")}
        >
          {(id) => (
            <Input id={id} value={f.image_url} onChange={(e) => set("image_url", e.target.value)} />
          )}
        </Field>
        <fieldset className="mb-4">
          <legend className="mb-1 text-sm font-medium text-zinc-800">Kapan dikirim</legend>
          <div className="flex flex-wrap gap-4 text-sm">
            <label className="inline-flex items-center gap-2">
              <input
                type="radio"
                name="when"
                checked={f.when === "now"}
                onChange={() => set("when", "now")}
              />
              Kirim sekarang
            </label>
            <label className="inline-flex items-center gap-2">
              <input
                type="radio"
                name="when"
                checked={f.when === "later"}
                onChange={() => set("when", "later")}
              />
              Jadwalkan
            </label>
          </div>
        </fieldset>
        {f.when === "later" ? (
          <Field label="Tanggal dan jam (WIB)" required error={errors.of("send_at")}>
            {(id) => (
              <Input
                id={id}
                type="datetime-local"
                className="md:w-64"
                value={f.at}
                onChange={(e) => set("at", e.target.value)}
              />
            )}
          </Field>
        ) : errors.of("send_at") ? (
          <p role="alert" className="mb-4 text-sm text-red-700">
            {errors.of("send_at")}
          </p>
        ) : null}
        <Button
          variant="primary"
          busy={create.isPending}
          onClick={() =>
            void errors.submit(async () => {
              await create.mutateAsync({
                title: f.title.trim(),
                body: f.body.trim(),
                url: f.url.trim(),
                image_url: f.image_url.trim() || null,
                send_at: f.when === "later" ? wibToIso(f.at) : null,
              });
              setF(EMPTY);
            })
          }
        >
          {f.when === "later" ? "Jadwalkan" : "Kirim sekarang"}
        </Button>
      </Panel>
      <Panel title="Pratinjau">
        <div aria-label="Pratinjau notifikasi" className="rounded-xl bg-zinc-100 p-3 shadow-inner">
          <div className="flex gap-3 rounded-lg bg-white p-3 shadow">
            <img src="/favicon.ico" alt="" className="size-10 rounded" />
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-zinc-900">
                {f.title || "Judul notifikasi"}
              </p>
              <p className="line-clamp-3 text-sm text-zinc-700">
                {f.body || "Isi singkat notifikasi muncul di sini."}
              </p>
            </div>
          </div>
        </div>
        <p className="mt-3 text-xs text-zinc-500">
          Tampilan asli berbeda per perangkat. Muncul juga di layar kunci, jadi jangan tulis data
          pribadi.
        </p>
      </Panel>
    </div>
  );
}
