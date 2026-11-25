import { useSendTestPush, useStaffPushEvents } from "~/api/queries/admin/push";
import { errorMessage } from "~/api/queries/admin/common";
import { useDeletePushDevice } from "~/api/queries/push";
import { usePushDevice } from "~/components/push/usePushDevice";
import { Badge, Button, Empty, ErrorNote, Loading, PageHeader, Panel } from "~/components/admin/ui";
import { fmtDateTime } from "~/lib/admin/format";
import { currentSubscription } from "~/lib/push";

/**
 * A23 Notifikasi (R27, D46): every staff member, own settings only. Push for this
 * device, events for the sections they can List, own devices, "Kirim tes".
 */
export default function Notifications() {
  const events = useStaffPushEvents();
  const push = usePushDevice("staff");
  const test = useSendTestPush();
  const remove = useDeletePushDevice();

  if (events.isPending) return <Loading />;
  if (events.isError) return <ErrorNote text={errorMessage(events.error)} />;
  const allowed = events.data;
  const mine = new Set(push.device?.categories ?? []);

  return (
    <>
      <PageHeader
        title="Notifikasi"
        lead="Notifikasi push di perangkat ini untuk kejadian penting toko. Hanya kejadian dari menu yang boleh Anda buka. Email tetap dikirim seperti biasa."
      />
      {!push.enabled ? (
        <Panel title="Belum aktif">
          <p className="text-sm text-zinc-600">
            Notifikasi push belum diaktifkan di toko ini (kunci VAPID belum diisi di server).
          </p>
        </Panel>
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <Panel title="Perangkat ini">
            {push.support === "ios-home-screen" ? (
              <p className="text-sm text-zinc-700">
                Di iPhone dan iPad, notifikasi hanya jalan dari aplikasi di Layar Utama (iOS 16.4 ke
                atas): ketuk Bagikan di Safari, pilih “Tambah ke Layar Utama”, buka dari ikon itu,
                lalu aktifkan di sini.
              </p>
            ) : push.support === "unsupported" ? (
              <p className="text-sm text-zinc-700">Browser ini belum mendukung notifikasi web.</p>
            ) : push.blocked ? (
              <div role="status" className="rounded-md bg-red-50 p-3 text-sm text-red-800">
                <p className="font-semibold">Diblokir di browser</p>
                <p className="mt-1">
                  Buka pengaturan situs (ikon gembok di samping alamat), ubah Notifikasi menjadi
                  Izinkan, lalu muat ulang halaman.
                </p>
              </div>
            ) : (
              <div className="flex flex-wrap items-center gap-3">
                <Badge tone={push.on ? "green" : "zinc"}>{push.on ? "Aktif" : "Mati"}</Badge>
                {push.on ? (
                  <>
                    <Button busy={push.busy} onClick={() => void push.disable()}>
                      Matikan di perangkat ini
                    </Button>
                    <Button
                      variant="primary"
                      busy={test.isPending}
                      onClick={() =>
                        void currentSubscription().then((sub) =>
                          test.mutate({ endpoint: sub?.endpoint ?? null }),
                        )
                      }
                    >
                      Kirim tes
                    </Button>
                  </>
                ) : (
                  <Button
                    variant="primary"
                    busy={push.busy}
                    disabled={allowed.length === 0}
                    onClick={() => void push.enable()}
                  >
                    Aktifkan notifikasi
                  </Button>
                )}
              </div>
            )}
            {push.failed ? (
              <p role="alert" className="mt-3 text-sm text-red-700">
                Notifikasi belum bisa diaktifkan. Coba lagi.
              </p>
            ) : null}
          </Panel>

          <Panel title="Kejadian">
            {allowed.length === 0 ? (
              <Empty>Tidak ada kejadian untuk menu yang boleh Anda buka.</Empty>
            ) : (
              <fieldset disabled={!push.on || push.busy}>
                <legend className="mb-2 text-sm text-zinc-600">
                  {push.on
                    ? "Pilih kejadian yang dikirim ke perangkat ini."
                    : "Aktifkan notifikasi dulu untuk memilih kejadian."}
                </legend>
                <ul className="flex flex-col gap-2">
                  {allowed.map((e) => (
                    <li key={e.key}>
                      <label className="flex items-start gap-2 text-sm text-zinc-800">
                        <input
                          type="checkbox"
                          role="switch"
                          className="mt-0.5 size-4"
                          checked={push.on && mine.has(e.key)}
                          onChange={(ev) => {
                            const next = new Set(
                              [...mine].filter((k) => allowed.some((a) => a.key === k)),
                            );
                            if (ev.target.checked) next.add(e.key);
                            else next.delete(e.key);
                            void push.setCategories([...next]);
                          }}
                        />
                        <span>
                          {e.label}
                          <span className="block text-xs text-zinc-500">
                            Menu {e.section_label}
                          </span>
                        </span>
                      </label>
                    </li>
                  ))}
                </ul>
              </fieldset>
            )}
          </Panel>

          <Panel title="Perangkat saya" className="lg:col-span-2">
            {push.devices.length === 0 ? (
              <Empty>Belum ada perangkat yang menerima notifikasi.</Empty>
            ) : (
              <ul className="divide-y divide-zinc-200">
                {push.devices.map((d) => (
                  <li key={d.id} className="flex flex-wrap items-center justify-between gap-3 py-2">
                    <span className="text-sm">
                      <span className="font-medium text-zinc-900">
                        {d.device_label || "Perangkat"}
                      </span>{" "}
                      {d.device_key === push.deviceKey ? (
                        <Badge tone="blue">Perangkat ini</Badge>
                      ) : null}{" "}
                      <Badge>{d.audience === "staff" ? "Admin" : "Toko"}</Badge>{" "}
                      {d.disabled ? <Badge tone="red">Nonaktif</Badge> : null}
                      <span className="block text-xs text-zinc-500">
                        Terakhir terkirim {fmtDateTime(d.last_sent_at)}
                      </span>
                    </span>
                    <Button
                      size="sm"
                      busy={remove.isPending}
                      onClick={() =>
                        d.device_key === push.deviceKey ? void push.disable() : remove.mutate(d.id)
                      }
                    >
                      Hapus
                    </Button>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      )}
    </>
  );
}
