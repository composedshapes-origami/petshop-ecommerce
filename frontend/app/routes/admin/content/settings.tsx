import { useState } from "react";

import type {
  MediaRead,
  PaymentCheckRead,
  StoreSettingsData,
  StoreSettingsRead,
} from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import { useCheckPayment, useSaveSettings, useStoreSettings } from "~/api/queries/admin/content";
import { Can } from "~/components/admin/Guard";
import { SingleImageField } from "~/components/admin/SingleImageField";
import {
  Button,
  ErrorNote,
  Field,
  Input,
  Loading,
  PageHeader,
  Panel,
  Textarea,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { fmtDateTime } from "~/lib/admin/format";
import { settingsApi, validateSettings } from "~/lib/admin/formRules";
import { usePermissions } from "~/lib/admin/permissions";
import { useFormErrors } from "~/lib/useFormErrors";

/** A11 Store settings. Name, logo and colours are in Tampilan Toko (A17). */
export default function Settings() {
  const q = useStoreSettings();
  return (
    <Can section="content" action="view" page>
      {q.isPending ? (
        <Loading />
      ) : q.isError ? (
        <ErrorNote text={errorMessage(q.error)} />
      ) : (
        <Form key={q.data.updated_at ?? "new"} read={q.data} />
      )}
    </Can>
  );
}

const SOCIAL = ta.social;
const HERO = ta.homeHero;

function Form({ read }: { read: StoreSettingsRead }) {
  const { can } = usePermissions();
  const save = useSaveSettings();
  const editable = can("content", "update");
  const [d, setD] = useState<StoreSettingsData>(read.data);
  // The thumbnail needs URLs; `d.home_hero_image` holds only the ID that gets saved.
  const [hero, setHero] = useState<MediaRead | null>(read.home_hero_image ?? null);
  const origin = d.origin ?? {};
  const social = d.social ?? {};
  const set = <K extends keyof StoreSettingsData>(k: K, v: StoreSettingsData[K]) =>
    setD((x) => ({ ...x, [k]: v }));
  const errors = useFormErrors(validateSettings(d), d, settingsApi);
  return (
    <>
      <PageHeader
        title="Pengaturan toko"
        lead={
          read.updated_at
            ? `Terakhir diubah ${fmtDateTime(read.updated_at)} oleh ${read.updated_by_email ?? "–"}`
            : "Nama, logo dan warna toko ada di Tampilan Toko."
        }
      />
      <div className="grid gap-6 xl:grid-cols-2">
        <Panel title={HERO.panel} className="xl:col-span-2">
          <div className="grid gap-x-6 gap-y-4 md:grid-cols-2">
            <SingleImageField
              id="home-hero"
              label={HERO.label}
              hint={HERO.hint}
              purpose="hero"
              labels={HERO}
              background="#f4f4f5"
              image={hero}
              disabled={!editable}
              onChange={(m) => {
                setHero(m);
                set("home_hero_image", m?.id ?? null);
              }}
            />
            <div>
              <Field
                label={ta.fields.homeHeroAlt}
                hint={HERO.altHint}
                error={errors.of("home_hero_alt")}
              >
                {(id) => (
                  <Input
                    id={id}
                    maxLength={200}
                    value={d.home_hero_alt ?? ""}
                    disabled={!editable || !hero}
                    onChange={(e) => set("home_hero_alt", e.target.value)}
                  />
                )}
              </Field>
              {editable ? <p className="text-xs text-zinc-500">{HERO.saveNote}</p> : null}
            </div>
          </div>
        </Panel>
        <Panel title="Kontak">
          <Field label="Email kontak" error={errors.of("contact_email")}>
            {(id) => (
              <Input
                id={id}
                type="email"
                value={d.contact_email ?? ""}
                disabled={!editable}
                onChange={(e) => set("contact_email", e.target.value)}
              />
            )}
          </Field>
          <Field label="Telepon" hint="Format +62…" error={errors.of("phone")}>
            {(id) => (
              <Input
                id={id}
                value={d.phone ?? ""}
                disabled={!editable}
                onChange={(e) => set("phone", e.target.value.replace(/[^\d+]/g, ""))}
              />
            )}
          </Field>
          <Field
            label="WhatsApp"
            hint="Format 62… tanpa + (untuk tautan wa.me)"
            error={errors.of("whatsapp")}
          >
            {(id) => (
              <Input
                id={id}
                value={d.whatsapp ?? ""}
                disabled={!editable}
                onChange={(e) => set("whatsapp", e.target.value.replace(/\D/g, ""))}
              />
            )}
          </Field>
          <Field label="Pesan WhatsApp awal" error={errors.of("whatsapp_message")}>
            {(id) => (
              <Textarea
                id={id}
                maxLength={300}
                value={d.whatsapp_message ?? ""}
                disabled={!editable}
                onChange={(e) => set("whatsapp_message", e.target.value)}
              />
            )}
          </Field>
          <Field label="Jam operasional" error={errors.of("business_hours")}>
            {(id) => (
              <Input
                id={id}
                value={d.business_hours ?? ""}
                disabled={!editable}
                onChange={(e) => set("business_hours", e.target.value)}
              />
            )}
          </Field>
        </Panel>
        <Panel title="Alamat pengiriman (asal paket)">
          {(["province", "city", "district"] as const).map((k) => (
            <Field
              key={k}
              label={{ province: "Provinsi", city: "Kota/Kabupaten", district: "Kecamatan" }[k]}
              error={errors.of(`origin.${k}`)}
            >
              {(id) => (
                <Input
                  id={id}
                  value={origin[k] ?? ""}
                  disabled={!editable}
                  onChange={(e) => set("origin", { ...origin, [k]: e.target.value })}
                />
              )}
            </Field>
          ))}
          <div className="grid gap-x-4 sm:grid-cols-2">
            <Field
              label="ID kecamatan KiriminAja"
              hint="Dipakai untuk hitung ongkir (R16)"
              error={errors.of("origin.district_id")}
            >
              {(id) => (
                <Input
                  id={id}
                  value={origin.district_id ?? ""}
                  disabled={!editable}
                  onChange={(e) => set("origin", { ...origin, district_id: e.target.value })}
                />
              )}
            </Field>
            <Field label="Kode pos" error={errors.of("origin.postal_code")}>
              {(id) => (
                <Input
                  id={id}
                  inputMode="numeric"
                  maxLength={5}
                  value={origin.postal_code ?? ""}
                  disabled={!editable}
                  onChange={(e) =>
                    set("origin", { ...origin, postal_code: e.target.value.replace(/\D/g, "") })
                  }
                />
              )}
            </Field>
          </div>
          <Field label="Alamat" error={errors.of("origin.street")}>
            {(id) => (
              <Textarea
                id={id}
                value={origin.street ?? ""}
                disabled={!editable}
                onChange={(e) => set("origin", { ...origin, street: e.target.value })}
              />
            )}
          </Field>
          <Field label="Kargo mulai dari berat (gram)" error={errors.of("cargo_min_weight_grams")}>
            {(id) => (
              <Input
                id={id}
                type="number"
                min={0}
                value={d.cargo_min_weight_grams ?? 10000}
                disabled={!editable}
                onChange={(e) => set("cargo_min_weight_grams", Number(e.target.value))}
              />
            )}
          </Field>
        </Panel>
        <Panel title="Media sosial & marketplace">
          {(Object.keys(SOCIAL) as (keyof typeof SOCIAL)[]).map((k) => (
            <Field key={k} label={SOCIAL[k]} error={errors.of(`social.${k}`)}>
              {(id) => (
                <Input
                  id={id}
                  placeholder="https://…"
                  value={social[k] ?? ""}
                  disabled={!editable}
                  onChange={(e) => set("social", { ...social, [k]: e.target.value || null })}
                />
              )}
            </Field>
          ))}
        </Panel>
        <Panel title="Tracking & SEO">
          <Field
            label="GA4 Measurement ID"
            hint="Tidak dipakai toko. GA4 diatur lewat GA_MEASUREMENT_ID di server (Render), supaya uji coba dan salinan database tidak mengirim data ke Google (D42)."
            error={errors.of("ga4_measurement_id")}
          >
            {(id) => (
              <Input
                id={id}
                value={d.ga4_measurement_id ?? ""}
                disabled
                onChange={(e) => set("ga4_measurement_id", e.target.value.toUpperCase())}
              />
            )}
          </Field>
          <Field label="Meta Pixel ID" error={errors.of("meta_pixel_id")}>
            {(id) => (
              <Input
                id={id}
                inputMode="numeric"
                value={d.meta_pixel_id ?? ""}
                disabled={!editable}
                onChange={(e) => set("meta_pixel_id", e.target.value.replace(/\D/g, ""))}
              />
            )}
          </Field>
          <Field
            label="Google Search Console (kode verifikasi)"
            error={errors.of("google_site_verification")}
          >
            {(id) => (
              <Input
                id={id}
                value={d.google_site_verification ?? ""}
                disabled={!editable}
                onChange={(e) => set("google_site_verification", e.target.value)}
              />
            )}
          </Field>
        </Panel>
      </div>
      {editable ? <PaymentCheck /> : null}
      {editable ? (
        <div className="mt-6 flex justify-end">
          <Button
            variant="primary"
            busy={save.isPending}
            onClick={() =>
              void errors.submit(() =>
                save.mutateAsync({ ...d, contact_email: d.contact_email?.trim() }),
              )
            }
          >
            {ta.save}
          </Button>
        </div>
      ) : null}
    </>
  );
}

const KEY_KIND: Record<PaymentCheckRead["server_key"], string> = {
  sandbox: "key sandbox (SB-…)",
  standard: "terisi (format Mid-…)",
  unknown: "format tidak dikenal",
  missing: "belum diisi",
};

/** A11: "Tes koneksi Midtrans". Shows what kind of keys are set, never the keys. */
function PaymentCheck() {
  const check = useCheckPayment();
  const r = check.data;
  const tone =
    r?.auth_ok === true
      ? "border-green-700 bg-green-50"
      : r?.auth_ok === false
        ? "border-red-700 bg-red-50"
        : "border-amber-600 bg-amber-50";
  return (
    <Panel
      title="Pembayaran (Midtrans)"
      className="mt-6"
      actions={
        <Button busy={check.isPending} onClick={() => check.mutate()}>
          Tes koneksi Midtrans
        </Button>
      }
    >
      <p className="text-sm text-zinc-500">
        Mengecek apakah Midtrans menerima server key toko, tanpa membuat transaksi.
      </p>
      {check.isError ? <ErrorNote text={errorMessage(check.error)} /> : null}
      {r ? (
        <div role="status" className={`mt-3 rounded-md border-l-4 px-4 py-3 text-sm ${tone}`}>
          <p className="font-semibold">{r.message}</p>
          <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
            <dt className="text-zinc-500">Mode</dt>
            <dd>
              {r.provider === "fake" ? "palsu (lokal)" : r.sandbox ? "sandbox" : "production"}
            </dd>
            <dt className="text-zinc-500">Server key</dt>
            <dd>{KEY_KIND[r.server_key]}</dd>
            <dt className="text-zinc-500">Client key</dt>
            <dd>{KEY_KIND[r.client_key]}</dd>
          </dl>
          {r.hints.length ? (
            <ul className="mt-2 list-disc pl-5">
              {r.hints.map((h) => (
                <li key={h}>{h}</li>
              ))}
            </ul>
          ) : null}
          {r.last_snap_error ? (
            <div className="mt-3 border-t border-black/10 pt-2">
              <p className="font-semibold">
                Penolakan pembayaran terakhir ({fmtDateTime(r.last_snap_error.at)}
                {r.last_snap_error.http_status ? `, HTTP ${r.last_snap_error.http_status}` : ""})
              </p>
              <ul className="mt-1 list-disc pl-5">
                {r.last_snap_error.messages.map((m) => (
                  <li key={m} className="break-words">
                    {m}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      ) : null}
    </Panel>
  );
}
