import { useMemo, useState, type CSSProperties, type ReactNode } from "react";

import { apiErrorCode } from "~/api/client";
import {
  type BrandAdminRead,
  useAdminBrand,
  useBrandVersions,
  useDiscardBrandDraft,
  usePublishBrand,
  useResetBrand,
  useRestoreBrandVersion,
  useSaveBrandDraft,
} from "~/api/queries/brand";
import type { BrandVersionRead, MediaRead } from "~/api/generated/api";
import { BrandLogoField } from "~/components/admin/BrandLogoField";
import { BrandLogo } from "~/components/brand/BrandLogo";
import { BrandFontFaces } from "~/components/brand/BrandStyle";
import { RequiredMark } from "~/components/ui/RequiredMark";
import { t } from "~/i18n/id";
import { brandApi, validateBrand } from "~/lib/admin/formRules";
import {
  brandVars,
  COLOR_KEYS,
  isHex,
  logosOf,
  normalizeBrand,
  RADII,
  type Brand,
  type BrandLogos,
  type ColorKey,
} from "~/lib/brand";
import { BRAND_FONTS, FONT_KEYS, type FontKey } from "~/lib/brandFonts";
import { checkContrast } from "~/lib/contrast";
import { formatRupiah } from "~/lib/formatRupiah";
import { PREVIEW_PARAM } from "~/lib/useBrand";
import { useFormErrors } from "~/lib/useFormErrors";

const s = t.admin.branding;

type Notice = { kind: "ok" | "error"; text: string } | null;

function errorText(err: unknown): string {
  const code = apiErrorCode(err);
  return (
    (code && code in s.errors ? s.errors[code as keyof typeof s.errors] : null) ?? s.errors.fallback
  );
}

const wib = new Intl.DateTimeFormat("id-ID", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "Asia/Jakarta",
});

/** A17 Store branding (D31). Needs `view` / `update` on `branding` (superadmin until M5). */
export default function AdminBranding() {
  const admin = useAdminBrand();
  // Lives above the editor so a message survives the editor's remount after a save.
  const [notice, setNotice] = useState<Notice>(null);
  if (admin.isError) return <p className="text-red-700">{errorText(admin.error)}</p>;
  if (!admin.data) return <p className="text-zinc-500">{t.admin.loading}</p>;
  const source = admin.data.draft ?? admin.data.published;
  // Remount (fresh form state) whenever the server copy changes: save, restore, reset, publish.
  return (
    <BrandingEditor
      key={`${source.id}:${JSON.stringify(source.data)}`}
      server={admin.data}
      notice={notice}
      setNotice={setNotice}
    />
  );
}

function BrandingEditor({
  server,
  notice,
  setNotice,
}: {
  server: BrandAdminRead;
  notice: Notice;
  setNotice: (n: Notice) => void;
}) {
  const save = useSaveBrandDraft();
  const discard = useDiscardBrandDraft();
  const publish = usePublishBrand();
  const reset = useResetBrand();

  const source = server.draft ?? server.published;
  const sourceBrand = useMemo(() => normalizeBrand(source.data), [source]);

  const [form, setForm] = useState<Brand>(sourceBrand);
  const [logos, setLogos] = useState<BrandLogos>(() => logosOf(source));
  const [colorText, setColorText] = useState<Partial<Record<ColorKey, string>>>({});

  const contrast = useMemo(() => checkContrast(form.colors), [form]);
  const errors = useFormErrors(validateBrand(form, colorText), [form, colorText], brandApi);

  const dirty = JSON.stringify(form) !== JSON.stringify(sourceBrand);
  const hasDraft = server.draft !== null && server.draft !== undefined;
  const contrastOk = contrast.every((c) => c.passes);
  const busy = save.isPending || publish.isPending || reset.isPending || discard.isPending;

  const set = <K extends keyof Brand>(key: K, value: Brand[K]) =>
    setForm({ ...form, [key]: value });
  // Functional updates: an upload finishes later, and the form may have changed by then.
  const setLogo = (key: keyof BrandLogos, image: MediaRead | null) => {
    setLogos((current) => ({ ...current, [key]: image }));
    setForm((current) => ({ ...current, [key]: image?.id ?? null }));
  };
  const setColor = (key: ColorKey, raw: string) => {
    const value = raw.trim().toLowerCase();
    setColorText({ ...colorText, [key]: raw });
    if (isHex(value)) setForm({ ...form, colors: { ...form.colors, [key]: value } });
  };

  const run = async (action: () => Promise<unknown>, ok: string) => {
    setNotice(null);
    try {
      await action();
      setNotice({ kind: "ok", text: ok });
      return true;
    } catch (err) {
      if (!errors.applyApi(err)) setNotice({ kind: "error", text: errorText(err) });
      return false;
    }
  };

  const onSave = () => {
    if (errors.check()) void run(() => save.mutateAsync(form), s.saved);
  };
  const onPublish = () => {
    if (!errors.check()) return;
    if (!window.confirm(s.confirmPublish)) return;
    void run(async () => {
      if (dirty || !hasDraft) await save.mutateAsync(form);
      await publish.mutateAsync(undefined);
    }, s.published);
  };
  const onDiscard = () => {
    if (window.confirm(s.confirmDiscard)) void run(() => discard.mutateAsync(undefined), "");
  };
  const onPreview = async () => {
    if (!errors.check()) return;
    if (dirty && !(await run(() => save.mutateAsync(form), s.saved))) return;
    window.open(`/?${PREVIEW_PARAM}=1`, "_blank", "noopener");
  };

  return (
    <div className="space-y-6">
      <BrandFontFaces brand={form} />
      <div>
        <h1 className="text-2xl font-semibold">{s.title}</h1>
        <p className="mt-1 text-zinc-600">{s.lead}</p>
        <p className="mt-2 text-sm text-zinc-500">
          {hasDraft ? s.statusDraft : s.statusPublished}
          {dirty ? ` ${s.unsaved}` : ""}
        </p>
      </div>

      {notice?.text ? (
        <p
          role={notice.kind === "error" ? "alert" : "status"}
          className={`rounded-md px-4 py-3 text-sm ${
            notice.kind === "error" ? "bg-red-50 text-red-800" : "bg-emerald-50 text-emerald-800"
          }`}
        >
          {notice.text}
        </p>
      ) : null}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_420px]">
        <div className="space-y-6">
          <Panel title={s.identity}>
            <Field
              label={s.storeName}
              required
              error={errors.of("store_name")}
              control="brand-store-name"
            >
              <input
                id="brand-store-name"
                aria-required
                aria-invalid={!!errors.of("store_name")}
                className={inputCls}
                value={form.store_name}
                minLength={2}
                maxLength={60}
                onChange={(e) => set("store_name", e.target.value)}
              />
            </Field>
            <Field label={s.tagline} error={errors.of("tagline")} control="brand-tagline">
              <input
                id="brand-tagline"
                aria-invalid={!!errors.of("tagline")}
                className={inputCls}
                value={form.tagline}
                maxLength={120}
                onChange={(e) => set("tagline", e.target.value)}
              />
            </Field>
            <Field label={s.legalName} error={errors.of("legal_name")} control="brand-legal-name">
              <input
                id="brand-legal-name"
                aria-invalid={!!errors.of("legal_name")}
                className={inputCls}
                value={form.legal_name}
                maxLength={120}
                onChange={(e) => set("legal_name", e.target.value)}
              />
            </Field>
          </Panel>

          <Panel title={s.logos}>
            <div className="grid gap-4 sm:grid-cols-2">
              <BrandLogoField
                id="brand-logo"
                label={s.logo}
                hint={s.logoHint}
                background="#ffffff"
                image={logos.logo}
                onChange={(image) => setLogo("logo", image)}
                disabled={busy}
              />
              <BrandLogoField
                id="brand-logo-inverse"
                label={s.logoInverse}
                hint={s.logoInverseHint}
                background={form.colors.navy_900}
                image={logos.logo_inverse}
                onChange={(image) => setLogo("logo_inverse", image)}
                disabled={busy}
              />
            </div>
            <p className="mt-3 text-xs text-zinc-500">{s.logoRules}</p>
          </Panel>

          <Panel title={s.colors}>
            <div className="grid gap-4 sm:grid-cols-2">
              {COLOR_KEYS.map((key) => {
                const text = colorText[key] ?? form.colors[key];
                const trimmed = text.trim();
                const invalid = !isHex(trimmed.toLowerCase());
                return (
                  <div key={key}>
                    <label className="text-sm font-medium" htmlFor={`c-${key}`}>
                      {s.colorLabels[key]}
                      <RequiredMark />
                    </label>
                    <div className="mt-1 flex items-center gap-2">
                      <input
                        type="color"
                        aria-label={s.colorLabels[key]}
                        className="h-10 w-12 cursor-pointer rounded border border-zinc-300 bg-white"
                        value={form.colors[key]}
                        onChange={(e) => setColor(key, e.target.value)}
                      />
                      <input
                        id={`c-${key}`}
                        data-testid={`color-${key}`}
                        className={`${inputCls} font-mono`}
                        value={text}
                        aria-required
                        aria-invalid={invalid}
                        onChange={(e) => setColor(key, e.target.value)}
                      />
                    </div>
                    {invalid ? (
                      <p
                        data-field-error
                        data-control={`c-${key}`}
                        className="mt-1 text-xs text-red-700"
                      >
                        {trimmed ? s.hexInvalid : t.validation.required(s.colorLabels[key])}
                      </p>
                    ) : null}
                  </div>
                );
              })}
            </div>
          </Panel>

          <Panel title={s.fonts}>
            <div className="grid gap-4 sm:grid-cols-2">
              <FontSelect
                label={s.fontDisplay}
                value={form.font_display}
                onChange={(v) => set("font_display", v)}
              />
              <FontSelect
                label={s.fontBody}
                value={form.font_body}
                onChange={(v) => set("font_body", v)}
              />
            </div>
            <fieldset className="mt-4">
              <legend className="text-sm font-medium">{s.radius}</legend>
              <div className="mt-2 flex gap-4">
                {RADII.map((r) => (
                  <label key={r} className="flex items-center gap-2 text-sm">
                    <input
                      type="radio"
                      name="radius"
                      checked={form.radius === r}
                      onChange={() => set("radius", r)}
                    />
                    {s.radii[r]}
                  </label>
                ))}
              </div>
            </fieldset>
          </Panel>
        </div>

        <div className="space-y-6 xl:sticky xl:top-6 xl:self-start">
          <Panel title={s.preview}>
            <BrandPreview brand={form} logos={logos} />
          </Panel>
          <Panel title={s.contrast}>
            <ul className="space-y-2" data-testid="contrast">
              {contrast.map((c) => (
                <li key={c.key} className="flex items-center justify-between gap-2 text-sm">
                  <span>{s.contrastPairs[c.key as keyof typeof s.contrastPairs]}</span>
                  <span
                    className={`rounded px-2 py-0.5 font-mono text-xs ${
                      c.passes ? "bg-emerald-100 text-emerald-900" : "bg-red-100 text-red-900"
                    }`}
                  >
                    {c.ratio.toFixed(2)}:1 {c.passes ? "✓" : "✗"}
                  </span>
                </li>
              ))}
            </ul>
            {!contrastOk ? <p className="mt-3 text-sm text-red-700">{s.contrastBlocks}</p> : null}
          </Panel>
        </div>
      </div>

      <div className="sticky bottom-0 -mx-4 flex flex-wrap gap-3 border-t border-zinc-200 bg-white/95 px-4 py-3 backdrop-blur">
        <button type="button" className={btnPrimary} disabled={busy || !dirty} onClick={onSave}>
          {save.isPending ? s.saving : s.save}
        </button>
        <button
          type="button"
          className={btnPrimary}
          disabled={busy || !contrastOk || (!dirty && !hasDraft)}
          onClick={onPublish}
        >
          {publish.isPending ? s.publishing : s.publish}
        </button>
        <button
          type="button"
          className={btnSecondary}
          disabled={busy}
          onClick={() => void onPreview()}
        >
          {s.openPreview}
        </button>
        {hasDraft ? (
          <button type="button" className={btnSecondary} disabled={busy} onClick={onDiscard}>
            {s.discard}
          </button>
        ) : null}
        <button
          type="button"
          className={`${btnSecondary} ml-auto`}
          disabled={busy}
          onClick={() => void run(() => reset.mutateAsync(undefined), s.saved)}
        >
          {s.reset}
        </button>
      </div>

      <VersionHistory publishedId={server.published.id} onNotice={setNotice} />
    </div>
  );
}

function VersionHistory({
  publishedId,
  onNotice,
}: {
  publishedId: string;
  onNotice: (n: Notice) => void;
}) {
  const versions = useBrandVersions();
  const restore = useRestoreBrandVersion();
  if (!versions.data) return null;
  const onRestore = async (v: BrandVersionRead) => {
    try {
      await restore.mutateAsync(v.id);
      onNotice({ kind: "ok", text: s.saved });
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      onNotice({ kind: "error", text: errorText(err) });
    }
  };
  return (
    <Panel title={s.history}>
      <ul className="divide-y divide-zinc-200" data-testid="history">
        {versions.data.map((v) => {
          const brand = normalizeBrand(v.data);
          return (
            <li key={v.id} className="flex flex-wrap items-center gap-3 py-3 text-sm">
              <span className="flex gap-1" aria-hidden>
                {(["navy_900", "sun_400", "aqua_300"] as const).map((k) => (
                  <span
                    key={k}
                    className="size-4 rounded-full border border-zinc-300"
                    style={{ backgroundColor: brand.colors[k] }}
                  />
                ))}
              </span>
              <span className="font-medium">{brand.store_name}</span>
              <span className="text-zinc-500">
                {v.published_at ? wib.format(new Date(v.published_at)) : ""} ·{" "}
                {s.by(v.published_by_email)}
              </span>
              {v.id === publishedId ? (
                <span className="rounded bg-emerald-100 px-2 py-0.5 text-xs text-emerald-900">
                  {s.live}
                </span>
              ) : (
                <button
                  type="button"
                  className={`${btnSecondary} ml-auto py-1`}
                  disabled={restore.isPending}
                  onClick={() => void onRestore(v)}
                >
                  {s.restore}
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </Panel>
  );
}

/**
 * A scaled-down storefront using the form's values. The brand's CSS variables
 * are set on this element only, so the Tailwind tokens inside follow the draft
 * while the admin around it stays neutral.
 */
function BrandPreview({ brand, logos }: { brand: Brand; logos: BrandLogos }) {
  const style = brandVars(brand) as CSSProperties;
  return (
    <div
      data-testid="brand-preview"
      style={style}
      className="overflow-hidden rounded-lg border border-zinc-200 font-sans text-ink"
    >
      <div className="flex items-center justify-between bg-white px-4 py-3">
        <span className="font-display text-lg font-bold text-navy-900">
          <BrandLogo
            image={logos.logo}
            name={brand.store_name}
            sizes="128px"
            className="h-7 w-auto max-w-32 object-contain"
          />
        </span>
        <span className="rounded-full bg-sun-400 px-2 text-xs font-semibold text-navy-950">2</span>
      </div>
      <div className="hero-wave px-4 pt-6 pb-10">
        <p className="font-display text-xl leading-tight font-bold text-navy-900">
          {s.previewHero}
        </p>
        <p className="mt-1 text-sm text-navy-700">{brand.tagline}</p>
        <span className="mt-3 inline-block rounded-full bg-sun-400 px-4 py-2 text-sm font-semibold text-navy-950">
          {s.previewCta}
        </span>
      </div>
      <div className="grid grid-cols-2 gap-3 bg-white p-4">
        <div className="rounded-card bg-card p-3">
          <div className="rounded-card aspect-square bg-lavender" />
          <p className="mt-2 text-sm font-medium text-ink">{s.previewProduct}</p>
          <p className="text-xs text-muted">{formatRupiah(s.previewPrice)}</p>
          <span className="rounded-card mt-2 block bg-navy-900 py-1 text-center text-xs font-semibold text-white">
            {s.previewAdd}
          </span>
        </div>
        <div className="rounded-card bg-sage p-3">
          <div className="rounded-card aspect-square bg-aqua-100" />
          <p className="mt-2 text-sm font-medium text-ink">{s.previewProduct}</p>
          <p className="text-xs text-muted">{formatRupiah(s.previewPrice)}</p>
        </div>
      </div>
      <div className="bg-navy-900 px-4 py-4 text-white">
        <p className="font-display font-bold">
          <BrandLogo
            image={logos.logo_inverse}
            name={brand.store_name}
            sizes="128px"
            className="h-7 w-auto max-w-32 object-contain"
          />
        </p>
        <p className="text-xs text-white/80">{brand.tagline}</p>
      </div>
    </div>
  );
}

function FontSelect({
  label,
  value,
  onChange,
}: {
  label: string;
  value: FontKey;
  onChange: (v: FontKey) => void;
}) {
  return (
    <Field label={label}>
      <select
        className={inputCls}
        value={value}
        onChange={(e) => onChange(e.target.value as FontKey)}
      >
        {FONT_KEYS.map((k) => (
          <option key={k} value={k}>
            {BRAND_FONTS[k].family}
          </option>
        ))}
      </select>
    </Field>
  );
}

function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="rounded-lg border border-zinc-200 bg-white p-4 md:p-5">
      <h2 className="mb-4 font-semibold">{title}</h2>
      {children}
    </section>
  );
}

function Field({
  label,
  required,
  error,
  control,
  children,
}: {
  label: string;
  required?: boolean;
  error?: string;
  /** The input's id, to focus it on a failed save. */
  control?: string;
  children: ReactNode;
}) {
  return (
    <div className="mb-4 last:mb-0">
      <label className="block">
        <span className="text-sm font-medium">
          {label}
          {required ? <RequiredMark /> : null}
        </span>
        <span className="mt-1 block">{children}</span>
      </label>
      {error ? (
        <p data-field-error data-control={control} className="mt-1 text-xs text-red-700">
          {error}
        </p>
      ) : null}
    </div>
  );
}

const inputCls =
  "block w-full rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-zinc-900 aria-invalid:border-red-600";
const btnPrimary =
  "rounded-md bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-700 disabled:cursor-not-allowed disabled:opacity-40";
const btnSecondary =
  "rounded-md border border-zinc-300 bg-white px-4 py-2 text-sm font-medium text-zinc-800 hover:bg-zinc-100 disabled:cursor-not-allowed disabled:opacity-40";
