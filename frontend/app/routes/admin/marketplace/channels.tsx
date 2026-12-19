import { useState, type ReactNode } from "react";

import type { ChannelRead, ImportProductsResult, ListingRead, StockRow } from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import {
  useChannels,
  useConnectCredentials,
  useDisconnect,
  useStartConnect,
  useDailySales,
  useFakeOrder,
  useImportProducts,
  useListings,
  useMarketplaceOrders,
  useMarketplaceSettings,
  useSetMapping,
  useStockRows,
  useSync,
  useUpdateMarketplaceSettings,
  useUpdateStockRow,
} from "~/api/queries/admin/marketplace";
import { Can } from "~/components/admin/Guard";
import {
  Badge,
  Button,
  ConfirmButton,
  cx,
  DataTable,
  ErrorNote,
  Field,
  Input,
  Loading,
  Modal,
  MoneyInput,
  PageHeader,
  Pager,
  Panel,
  SearchBox,
  Select,
  Toolbar,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { clean, useUrlFilters } from "~/lib/admin/filters";
import { addDays, fmtDate, fmtDateTime, fmtNumber, todayWib } from "~/lib/admin/format";
import { isPlatform, PLATFORM_LABELS, PLATFORMS, type Platform } from "~/lib/admin/marketplace";
import { usePermissions } from "~/lib/admin/permissions";
import { formatRupiah } from "~/lib/formatRupiah";
import { useFormErrors } from "~/lib/useFormErrors";
import { numberError, textError } from "~/lib/validation";

const DEFAULTS = {
  tab: "kanal",
  page: 1,
  q: "",
  platform: "",
  mapped: "",
  mismatch: "",
  reorder_due: "",
  from: "",
  to: "",
  connected: "",
  connect_error: "",
};
type Filters = typeof DEFAULTS;
type SetFilters = ReturnType<typeof useUrlFilters<Filters>>[1];

const TABS = [
  ["kanal", "Kanal"],
  ["stok", "Stok & pesan ulang"],
  ["sku", "Pemetaan SKU"],
  ["penjualan", "Penjualan harian"],
] as const;

const STATUS: Record<string, { label: string; tone: "green" | "yellow" | "red" | "zinc" }> = {
  connected: { label: "Terhubung", tone: "green" },
  expired: { label: "Kedaluwarsa", tone: "yellow" },
  error: { label: "Error", tone: "red" },
  not_connected: { label: "Belum terhubung", tone: "zinc" },
};

const ORDER_STATUS: Record<string, string> = {
  unpaid: "Belum dibayar",
  paid: "Dibayar",
  shipped: "Dikirim",
  completed: "Selesai",
  cancelled: "Dibatalkan",
  returned: "Diretur",
};

const platformName = (p: string) => (isPlatform(p) ? PLATFORM_LABELS[p] : p);

/** A19 Marketplace channels and one stock balance (R24). Our stock is the only stock (D9). */
export default function MarketplaceChannels() {
  return (
    <Can section="marketplace" page>
      <ChannelsPage />
    </Can>
  );
}

function ChannelsPage() {
  const [f, set] = useUrlFilters(DEFAULTS);
  return (
    <>
      <PageHeader
        title="Kanal & Stok Marketplace"
        lead="Satu stok untuk toko dan semua marketplace. Penjualan di platform mengurangi stok kita, lalu saldo terbaru dikirim ke semua platform."
      />
      <div className="mb-4 flex gap-1 overflow-x-auto border-b border-zinc-200" role="tablist">
        {TABS.map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={f.tab === key}
            className={cx(
              "-mb-px border-b-2 px-4 py-2 text-sm font-medium whitespace-nowrap",
              f.tab === key
                ? "border-zinc-900 text-zinc-900"
                : "border-transparent text-zinc-500 hover:text-zinc-800",
            )}
            onClick={() => set({ tab: key, q: "", platform: "" })}
          >
            {label}
          </button>
        ))}
      </div>
      {f.tab === "stok" ? (
        <StockTab f={f} set={set} />
      ) : f.tab === "sku" ? (
        <MappingTab f={f} set={set} />
      ) : f.tab === "penjualan" ? (
        <SalesTab f={f} set={set} />
      ) : (
        <ChannelsTab f={f} set={set} />
      )}
    </>
  );
}

// ---------------------------------------------------------------- channels

/** What the platform's redirect back can report (`?connect_error=`), in plain words. */
const CONNECT_ERRORS: Record<string, string> = {
  MARKETPLACE_STATE_INVALID:
    "Tautan otorisasi kedaluwarsa atau sudah dipakai. Klik Hubungkan sekali lagi.",
  MARKETPLACE_SHOP_AMBIGUOUS:
    "Akun penjual ini punya beberapa toko. Developer perlu mengisi kode toko di server dulu.",
  MARKETPLACE_TOKEN_EXPIRED: "Platform menolak otorisasi. Coba hubungkan lagi.",
  MARKETPLACE_UNAVAILABLE: "Platform sedang tidak bisa dihubungi. Coba lagi nanti.",
  MARKETPLACE_CONNECTOR_MISSING: "Kunci aplikasi platform ini belum diisi di server.",
};

function ChannelsTab({ f, set }: { f: Filters; set: SetFilters }) {
  const { can, isSuper } = usePermissions();
  const channels = useChannels();
  const start = useStartConnect();
  const disconnect = useDisconnect();
  const [credentials, setCredentials] = useState<Platform | null>(null);
  const sync = useSync();

  const begin = async (platform: Platform) => {
    const res = await start.mutateAsync(platform);
    if (res.mode === "credentials") setCredentials(platform);
    else if (res.authorize_url) window.location.assign(res.authorize_url);
  };
  if (channels.isPending) return <Loading />;
  if (channels.isError) return <ErrorNote text={errorMessage(channels.error)} />;
  const anyConnected = channels.data.some((c) => c.status === "connected");
  const testOrders = channels.data.some((c) => c.test_orders);

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        {can("marketplace", "update") ? (
          <Button
            variant="primary"
            busy={sync.isPending}
            disabled={!anyConnected}
            onClick={() => void sync.mutateAsync(undefined)}
          >
            Sinkronkan sekarang
          </Button>
        ) : null}
        <p className="text-sm text-zinc-600">
          Pesanan diambil dan stok dikirim otomatis setiap 15 menit.
        </p>
      </div>
      {f.connected && isPlatform(f.connected) ? (
        <Notice tone="green" onClose={() => set({ connected: "" }, { keepPage: true })}>
          {PLATFORM_LABELS[f.connected]} terhubung. Sinkronkan untuk mengambil pesanan dan SKU.
        </Notice>
      ) : null}
      {f.connect_error ? (
        <Notice tone="red" onClose={() => set({ connect_error: "" }, { keepPage: true })}>
          Gagal menghubungkan:{" "}
          {CONNECT_ERRORS[f.connect_error] ?? "platform menolak. Coba lagi atau cek log server."}
        </Notice>
      ) : null}
      {testOrders ? (
        <p className="mb-4 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Mode uji: platform di bawah ini palsu (MARKETPLACE_CHANNELS=fake). Tidak ada data yang
          dikirim ke marketplace sungguhan.
        </p>
      ) : null}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {channels.data.map((c) => (
          <ChannelCard
            key={c.platform}
            c={c}
            isSuper={isSuper}
            busy={start.isPending}
            onConnect={() => void begin(c.platform as Platform)}
            onDisconnect={() => disconnect.mutateAsync(c.platform as Platform)}
          />
        ))}
      </div>
      {credentials ? (
        <CredentialsModal platform={credentials} onClose={() => setCredentials(null)} />
      ) : null}
      {testOrders && can("marketplace", "update") ? <FakeOrderPanel /> : null}
    </>
  );
}

function ChannelCard({
  c,
  isSuper,
  busy,
  onConnect,
  onDisconnect,
}: {
  c: ChannelRead;
  isSuper: boolean;
  busy: boolean;
  onConnect: () => void;
  onDisconnect: () => Promise<unknown>;
}) {
  const st = STATUS[c.status] ?? { label: c.status, tone: "zinc" as const };
  return (
    <Panel title={c.label} actions={<Badge tone={st.tone}>{st.label}</Badge>}>
      <dl className="grid grid-cols-2 gap-y-1 text-sm">
        <dt className="text-zinc-500">Toko</dt>
        <dd>{c.shop_name ?? "–"}</dd>
        <dt className="text-zinc-500">Sinkron terakhir</dt>
        <dd>{fmtDateTime(c.last_sync_at)}</dd>
        <dt className="text-zinc-500">SKU terhubung</dt>
        <dd>{fmtNumber(c.mapped_skus)}</dd>
        <dt className="text-zinc-500">SKU belum dipetakan</dt>
        <dd className={c.unmapped_skus ? "font-semibold text-amber-800" : ""}>
          {fmtNumber(c.unmapped_skus)}
        </dd>
        <dt className="text-zinc-500">Stok beda</dt>
        <dd className={c.mismatched_skus ? "font-semibold text-red-700" : ""}>
          {fmtNumber(c.mismatched_skus)}
        </dd>
      </dl>
      {c.last_error ? <p className="mt-2 text-xs text-red-700">{c.last_error}</p> : null}
      {!c.connector_available ? (
        <details className="mt-3 text-xs text-zinc-600">
          <summary className="cursor-pointer">Konektor belum aktif: yang dibutuhkan</summary>
          <p className="mt-1">{c.connector_notes}</p>
        </details>
      ) : null}
      {isSuper ? (
        <div className="mt-3">
          {c.status === "connected" ? (
            <ConfirmButton
              size="sm"
              label="Putuskan"
              title={`Putuskan ${c.label}?`}
              body="Sinkron berhenti dan token dihapus dari server. Cabut juga akses aplikasi di Seller Center platformnya."
              confirmLabel="Putuskan"
              onConfirm={onDisconnect}
            />
          ) : (
            <Button
              size="sm"
              variant="primary"
              busy={busy}
              disabled={!c.connector_available}
              onClick={onConnect}
            >
              {c.status === "expired" || c.status === "error" ? "Hubungkan ulang" : "Hubungkan"}
            </Button>
          )}
          {c.connect_mode === "oauth" && c.connector_available && c.status !== "connected" ? (
            <p className="mt-2 text-xs text-zinc-500">
              Anda akan dibawa ke halaman {c.label} untuk menyetujui akses, lalu kembali ke sini.
            </p>
          ) : null}
        </div>
      ) : (
        <p className="mt-3 text-xs text-zinc-500">Hanya SUPERADMIN yang bisa menghubungkan.</p>
      )}
    </Panel>
  );
}

function Notice({
  tone,
  onClose,
  children,
}: {
  tone: "green" | "red";
  onClose: () => void;
  children: ReactNode;
}) {
  return (
    <div
      role="status"
      className={cx(
        "mb-4 flex items-start justify-between gap-3 rounded-md px-3 py-2 text-sm",
        tone === "green" ? "bg-emerald-50 text-emerald-900" : "bg-red-50 text-red-900",
      )}
    >
      <p>{children}</p>
      <button type="button" className="text-xs underline" onClick={onClose}>
        {ta.close}
      </button>
    </div>
  );
}

const CREDENTIAL_FIELDS = {
  api_seller_key: "API Seller Key",
  business_partner_code: "Kode seller",
  username: "Username Seller Center",
  signature_key: "Signature Key",
} as const;
type CredentialField = keyof typeof CREDENTIAL_FIELDS;

/** Blibli has no OAuth: the seller's own API key from Seller Center (D44). */
function CredentialsModal({ platform, onClose }: { platform: Platform; onClose: () => void }) {
  const save = useConnectCredentials();
  const [form, setForm] = useState<Record<CredentialField, string>>({
    api_seller_key: "",
    business_partner_code: "",
    username: "",
    signature_key: "",
  });
  const fields = CREDENTIAL_FIELDS;
  const errors = useFormErrors(
    {
      api_seller_key: textError(form.api_seller_key, fields.api_seller_key, {
        required: true,
        min: 8,
        max: 200,
      }),
      business_partner_code: textError(form.business_partner_code, fields.business_partner_code, {
        required: true,
        min: 2,
        max: 40,
        pattern: /^[A-Za-z0-9-]+$/,
        patternMessage: "Kode seller hanya huruf, angka dan tanda hubung. Contoh: TOQ-15130",
      }),
      username: textError(form.username, fields.username, { required: true, min: 3, max: 200 }),
      signature_key: textError(form.signature_key, fields.signature_key, { max: 200 }),
    },
    [form],
    { labels: { ...fields } },
  );
  return (
    <Modal
      open
      onOpenChange={(o) => !o && onClose()}
      title={`Hubungkan ${PLATFORM_LABELS[platform]}`}
      footer={
        <>
          <Button onClick={onClose}>{ta.cancel}</Button>
          <Button
            variant="primary"
            busy={save.isPending}
            onClick={() =>
              void errors.submit(async () => {
                await save.mutateAsync({ platform, body: form });
                onClose();
              })
            }
          >
            Hubungkan
          </Button>
        </>
      }
    >
      <p className="mb-4 text-sm text-zinc-600">
        Buat API Seller Key di Seller Center Blibli → Seller API Manager. Kunci disimpan terenkripsi
        dan tidak pernah ditampilkan lagi. Kami cek dulu dengan satu panggilan ke Blibli.
      </p>
      {(Object.keys(fields) as CredentialField[]).map((k) => (
        <Field
          key={k}
          label={fields[k]}
          required={k !== "signature_key"}
          hint={k === "signature_key" ? "Isi hanya jika Anda membuat Signature Key." : undefined}
          error={errors.of(k)}
        >
          {(id) => (
            <Input
              id={id}
              autoComplete="off"
              spellCheck={false}
              value={form[k]}
              onChange={(e) => setForm((x) => ({ ...x, [k]: e.target.value }))}
            />
          )}
        </Field>
      ))}
    </Modal>
  );
}

function FakeOrderPanel() {
  const fake = useFakeOrder();
  const [platform, setPlatform] = useState<Platform>("shopee");
  const [sku, setSku] = useState("");
  const [qty, setQty] = useState(1);
  const [price, setPrice] = useState<number | null>(50_000);
  const [status, setStatus] = useState<"paid" | "cancelled">("paid");
  const [orderId, setOrderId] = useState("");
  const errors = useFormErrors(
    {
      platform_sku: sku.trim() ? undefined : "SKU platform wajib diisi",
      quantity: numberError(qty, "Jumlah", { required: true, min: 1, max: 1000 }),
      unit_price: numberError(price, "Harga", { required: true, min: 0 }),
    },
    [sku, qty, price],
  );
  return (
    <Panel title="Buat pesanan uji (hanya mode uji)" className="mt-6">
      <div className="grid gap-x-4 md:grid-cols-3 lg:grid-cols-6">
        <Field label="Platform">
          {(id) => (
            <Select
              id={id}
              value={platform}
              onChange={(e) => isPlatform(e.target.value) && setPlatform(e.target.value)}
            >
              {PLATFORMS.map((p) => (
                <option key={p} value={p}>
                  {PLATFORM_LABELS[p]}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label="SKU platform" required error={errors.of("platform_sku")}>
          {(id) => <Input id={id} value={sku} onChange={(e) => setSku(e.target.value)} />}
        </Field>
        <Field label="Jumlah" required error={errors.of("quantity")}>
          {(id) => (
            <Input
              id={id}
              type="number"
              min={1}
              value={qty}
              onChange={(e) => setQty(Number(e.target.value))}
            />
          )}
        </Field>
        <Field label="Harga satuan" required error={errors.of("unit_price")}>
          {(id) => <MoneyInput id={id} value={price} onChange={setPrice} />}
        </Field>
        <Field label="Status">
          {(id) => (
            <Select
              id={id}
              value={status}
              onChange={(e) => setStatus(e.target.value === "cancelled" ? "cancelled" : "paid")}
            >
              <option value="paid">Dibayar</option>
              <option value="cancelled">Dibatalkan</option>
            </Select>
          )}
        </Field>
        <Field label="No. pesanan" hint="Kosong = baru. Isi yang lama untuk mengubah status.">
          {(id) => <Input id={id} value={orderId} onChange={(e) => setOrderId(e.target.value)} />}
        </Field>
      </div>
      <Button
        busy={fake.isPending}
        onClick={() =>
          void errors.submit(() =>
            fake.mutateAsync({
              platform,
              platform_order_id: orderId.trim() || `UJI-${Date.now()}`,
              platform_sku: sku.trim(),
              quantity: qty,
              unit_price: price ?? 0,
              status,
            }),
          )
        }
      >
        Buat & sinkronkan
      </Button>
    </Panel>
  );
}

// ---------------------------------------------------------------- stock

function StockTab({ f, set }: { f: Filters; set: SetFilters }) {
  const { can } = usePermissions();
  const rows = useStockRows(
    clean({
      page: f.page,
      q: f.q,
      mismatch: f.mismatch === "true" ? true : undefined,
      reorder_due: f.reorder_due === "true" ? true : undefined,
    }),
  );
  const [edit, setEdit] = useState<StockRow | null>(null);
  return (
    <>
      <SettingsPanel />
      <Panel>
        <Toolbar>
          <SearchBox
            value={f.q}
            onSearch={(q) => set({ q })}
            placeholder="Cari produk, varian, SKU…"
          />
          <Select
            aria-label="Tampilkan"
            className="md:w-56"
            value={f.reorder_due === "true" ? "due" : f.mismatch === "true" ? "mismatch" : ""}
            onChange={(e) =>
              set({
                reorder_due: e.target.value === "due" ? "true" : "",
                mismatch: e.target.value === "mismatch" ? "true" : "",
              })
            }
          >
            <option value="">Semua varian</option>
            <option value="due">Waktunya pesan ulang</option>
            <option value="mismatch">Stok platform beda / oversold</option>
          </Select>
        </Toolbar>
        {rows.isPending ? (
          <Loading />
        ) : rows.isError ? (
          <ErrorNote text={errorMessage(rows.error)} />
        ) : (
          <>
            <DataTable
              rows={rows.data.items}
              rowKey={(r) => r.variant_id}
              empty="Tidak ada varian."
              columns={[
                {
                  key: "p",
                  header: "Produk",
                  cell: (r) => (
                    <div>
                      <p className="font-medium">{r.product_name}</p>
                      <p className="text-xs text-zinc-500">
                        {r.variant_name} · <code>{r.sku}</code>
                      </p>
                    </div>
                  ),
                },
                {
                  key: "s",
                  header: "Stok kita",
                  align: "right",
                  cell: (r) => (
                    <div>
                      <p className="font-semibold">{r.stock}</p>
                      {r.oversold_units ? (
                        <Badge tone="red">Oversold {r.oversold_units}</Badge>
                      ) : null}
                    </div>
                  ),
                },
                {
                  key: "pl",
                  header: "Di platform",
                  cell: (r) =>
                    r.platforms.length === 0 ? (
                      <span className="text-xs text-zinc-500">Belum dipetakan</span>
                    ) : (
                      <ul className="space-y-0.5 text-xs">
                        {r.platforms.map((p) => (
                          <li key={p.platform} className={p.mismatch ? "text-red-700" : ""}>
                            {platformName(p.platform)}: {p.listed_stock ?? "–"}
                            {p.mismatch ? " (beda)" : ""}
                          </li>
                        ))}
                      </ul>
                    ),
                },
                {
                  key: "a",
                  header: "Terjual/hari",
                  align: "right",
                  cell: (r) => (
                    <span title={`Toko ${r.sold_shop}, marketplace ${r.sold_marketplaces}`}>
                      {r.avg_daily_sales.toLocaleString("id-ID")}
                    </span>
                  ),
                },
                {
                  key: "m",
                  header: "Minimum",
                  align: "right",
                  cell: (r) => (
                    <span className={r.reorder_point_set ? "" : "text-zinc-500"}>
                      {r.reorder_point}
                    </span>
                  ),
                },
                {
                  key: "l",
                  header: "Waktu tunggu",
                  align: "right",
                  cell: (r) => (r.lead_time_days == null ? "–" : `${r.lead_time_days} hari`),
                },
                {
                  key: "d",
                  header: "Pesan ulang",
                  cell: (r) =>
                    r.reorder_date ? (
                      <div>
                        {r.reorder_due ? (
                          <Badge tone="yellow">{fmtDate(r.reorder_date)}</Badge>
                        ) : (
                          fmtDate(r.reorder_date)
                        )}
                        <p className="text-xs text-zinc-500">
                          habis ke minimum {fmtDate(r.stock_min_date)}
                        </p>
                      </div>
                    ) : (
                      <span className="text-xs text-zinc-500">Belum ada penjualan</span>
                    ),
                },
                {
                  key: "x",
                  header: "",
                  cell: (r) =>
                    can("marketplace", "update") ? (
                      <Button size="sm" onClick={() => setEdit(r)}>
                        Atur
                      </Button>
                    ) : null,
                },
              ]}
            />
            <Pager
              page={rows.data.page}
              pageSize={rows.data.page_size}
              total={rows.data.total}
              onPage={(page) => set({ page }, { keepPage: true })}
            />
          </>
        )}
      </Panel>
      {edit ? (
        <ReorderModal key={edit.variant_id} row={edit} onClose={() => setEdit(null)} />
      ) : null}
    </>
  );
}

function ReorderModal({ row, onClose }: { row: StockRow; onClose: () => void }) {
  const save = useUpdateStockRow();
  const [min, setMin] = useState<number | null>(row.reorder_point_set ? row.reorder_point : null);
  const [lead, setLead] = useState<number | null>(row.lead_time_days ?? null);
  const errors = useFormErrors(
    {
      reorder_point: numberError(min, ta.fields.minStock, { min: 0, max: 1_000_000 }),
      lead_time_days: numberError(lead, ta.fields.leadTime, { min: 0, max: 365 }),
    },
    [min, lead],
    { labels: { reorder_point: ta.fields.minStock, lead_time_days: ta.fields.leadTime } },
  );
  const num = (v: string) => (v === "" ? null : Number(v));
  return (
    <Modal
      open
      onOpenChange={(o) => !o && onClose()}
      title={`Pesan ulang: ${row.sku}`}
      footer={
        <>
          <Button onClick={onClose}>{ta.cancel}</Button>
          <Button
            variant="primary"
            busy={save.isPending}
            onClick={() =>
              void errors.submit(async () => {
                await save.mutateAsync({
                  variantId: row.variant_id,
                  body: { reorder_point: min, lead_time_days: lead },
                });
                onClose();
              })
            }
          >
            {ta.save}
          </Button>
        </>
      }
    >
      <p className="mb-4 text-sm text-zinc-600">
        {row.product_name} · {row.variant_name}. Stok sekarang <strong>{row.stock}</strong>.
      </p>
      <Field
        label="Stok minimum (titik pesan ulang)"
        hint="Kosong = pakai batas stok rendah dari menu Stok."
        error={errors.of("reorder_point")}
      >
        {(id) => (
          <Input
            id={id}
            type="number"
            min={0}
            value={min ?? ""}
            onChange={(e) => setMin(num(e.target.value))}
          />
        )}
      </Field>
      <Field
        label="Waktu tunggu pemasok (hari)"
        hint="Dari pesan ke pemasok sampai barang datang."
        error={errors.of("lead_time_days")}
      >
        {(id) => (
          <Input
            id={id}
            type="number"
            min={0}
            value={lead ?? ""}
            onChange={(e) => setLead(num(e.target.value))}
          />
        )}
      </Field>
    </Modal>
  );
}

function SettingsPanel() {
  const { can } = usePermissions();
  const settings = useMarketplaceSettings();
  if (!settings.data) return null;
  return (
    <SettingsForm
      key={`${settings.data.sales_window_days}-${settings.data.reminder_days}`}
      window={settings.data.sales_window_days}
      reminder={settings.data.reminder_days}
      editable={can("marketplace", "update")}
    />
  );
}

function SettingsForm(props: { window: number; reminder: number; editable: boolean }) {
  const save = useUpdateMarketplaceSettings();
  const [win, setWin] = useState(props.window);
  const [rem, setRem] = useState(props.reminder);
  const errors = useFormErrors(
    {
      sales_window_days: numberError(win, "Rentang rata-rata", {
        required: true,
        min: 7,
        max: 365,
      }),
      reminder_days: numberError(rem, "Pengingat", { required: true, min: 0, max: 90 }),
    },
    [win, rem],
    { labels: { sales_window_days: "Rentang rata-rata", reminder_days: "Pengingat" } },
  );
  return (
    <Panel className="mb-4">
      <div className="flex flex-wrap items-end gap-4">
        <Field
          label="Rata-rata penjualan dari (hari terakhir)"
          className="mb-0 w-60"
          error={errors.of("sales_window_days")}
        >
          {(id) => (
            <Input
              id={id}
              type="number"
              disabled={!props.editable}
              value={win}
              onChange={(e) => setWin(Number(e.target.value))}
            />
          )}
        </Field>
        <Field
          label="Ingatkan (hari sebelum tanggal pesan)"
          className="mb-0 w-60"
          error={errors.of("reminder_days")}
        >
          {(id) => (
            <Input
              id={id}
              type="number"
              disabled={!props.editable}
              value={rem}
              onChange={(e) => setRem(Number(e.target.value))}
            />
          )}
        </Field>
        {props.editable ? (
          <Button
            busy={save.isPending}
            disabled={win === props.window && rem === props.reminder}
            onClick={() =>
              void errors.submit(() =>
                save.mutateAsync({ sales_window_days: win, reminder_days: rem }),
              )
            }
          >
            {ta.save}
          </Button>
        ) : null}
      </div>
      <p className="mt-2 text-xs text-zinc-500">
        Tanggal pesan ulang = tanggal stok diperkirakan sampai minimum (rata-rata penjualan toko +
        semua marketplace) dikurangi waktu tunggu pemasok. Varian tanpa penjualan tidak punya
        tanggal.
      </p>
    </Panel>
  );
}

// ---------------------------------------------------------------- SKU mapping

function MappingTab({ f, set }: { f: Filters; set: SetFilters }) {
  const { can } = usePermissions();
  const list = useListings(
    clean({
      page: f.page,
      q: f.q,
      platform: isPlatform(f.platform) ? f.platform : undefined,
      mapped: f.mapped === "" ? undefined : f.mapped === "true",
    }),
  );
  const [map, setMap] = useState<ListingRead | null>(null);
  const importProducts = useImportProducts();
  const [imported, setImported] = useState<ImportProductsResult | null>(null);
  const platform = isPlatform(f.platform) ? f.platform : null;
  return (
    <Panel>
      {can("marketplace", "update") && can("products", "create") ? (
        <div className="mb-4 rounded-lg border border-zinc-200 bg-zinc-50 p-3 text-sm text-zinc-700">
          {platform ? (
            <div className="flex flex-wrap items-center gap-3">
              <p className="min-w-0 flex-1">
                Belum punya produknya di toko? Setiap SKU {PLATFORM_LABELS[platform]} yang belum
                dipetakan dibuat jadi produk <strong>draf</strong> (nama, harga, stok dari{" "}
                {PLATFORM_LABELS[platform]}, berat sementara 1 kg) lalu langsung dipetakan. Lengkapi
                foto, kategori, deskripsi dan berat sebelum produk diaktifkan.
              </p>
              <ConfirmButton
                size="sm"
                variant="primary"
                label={`Buat produk dari ${PLATFORM_LABELS[platform]}`}
                title={`Buat produk dari ${PLATFORM_LABELS[platform]}?`}
                body={`Stok awal tiap varian sama dengan stok di ${PLATFORM_LABELS[platform]} sekarang. Setelah ini stok toko yang berlaku dan dikirim ke ${PLATFORM_LABELS[platform]} setiap sinkron, jadi hitung ulang stok gudang setelahnya.`}
                confirmLabel="Buat produk draf"
                onConfirm={async () => setImported(await importProducts.mutateAsync(platform))}
              />
            </div>
          ) : (
            <p>Pilih satu platform di filter untuk membuat produk draf dari SKU-nya.</p>
          )}
          {imported?.skipped.length ? (
            <div className="mt-3">
              <p className="font-medium">Dilewati ({imported.skipped.length}):</p>
              <ul className="mt-1 list-disc pl-5 text-xs">
                {imported.skipped.map((x) => (
                  <li key={x.platform_sku}>
                    <code>{x.platform_sku}</code>: {x.reason}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      ) : null}
      <Toolbar>
        <SearchBox
          value={f.q}
          onSearch={(q) => set({ q })}
          placeholder="Cari SKU platform, nama, SKU kita…"
        />
        <Select
          aria-label="Platform"
          className="md:w-44"
          value={f.platform}
          onChange={(e) => set({ platform: e.target.value })}
        >
          <option value="">Semua platform</option>
          {PLATFORMS.map((p) => (
            <option key={p} value={p}>
              {PLATFORM_LABELS[p]}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Pemetaan"
          className="md:w-48"
          value={f.mapped}
          onChange={(e) => set({ mapped: e.target.value })}
        >
          <option value="">Semua SKU</option>
          <option value="false">Belum dipetakan</option>
          <option value="true">Sudah dipetakan</option>
        </Select>
      </Toolbar>
      {list.isPending ? (
        <Loading />
      ) : list.isError ? (
        <ErrorNote text={errorMessage(list.error)} />
      ) : (
        <>
          <DataTable
            rows={list.data.items}
            rowKey={(l) => l.id}
            empty="Belum ada SKU dari platform. Hubungkan platform lalu sinkronkan."
            columns={[
              { key: "p", header: "Platform", cell: (l) => platformName(l.platform) },
              {
                key: "s",
                header: "SKU platform",
                cell: (l) => (
                  <div>
                    <code className="text-xs">{l.platform_sku}</code>
                    <p className="text-xs text-zinc-500">{l.name}</p>
                  </div>
                ),
              },
              {
                key: "v",
                header: "Varian kita",
                cell: (l) =>
                  l.variant_id ? (
                    <div>
                      <p>{l.product_name}</p>
                      <p className="text-xs text-zinc-500">
                        {l.variant_name} · <code>{l.sku}</code>
                      </p>
                    </div>
                  ) : (
                    <Badge tone="yellow">Belum dipetakan</Badge>
                  ),
              },
              {
                key: "st",
                header: "Stok platform / kita",
                align: "right",
                cell: (l) => (
                  <span className={l.mismatch ? "font-semibold text-red-700" : ""}>
                    {l.listed_stock ?? "–"} / {l.our_stock ?? "–"}
                  </span>
                ),
              },
              {
                key: "w",
                header: "Menunggu",
                align: "right",
                cell: (l) => (l.pending_units ? `${l.pending_units} unit` : "–"),
              },
              {
                key: "a",
                header: "",
                cell: (l) =>
                  can("marketplace", "update") ? (
                    <Button size="sm" onClick={() => setMap(l)}>
                      {l.variant_id ? "Ubah" : "Petakan"}
                    </Button>
                  ) : null,
              },
            ]}
          />
          <Pager
            page={list.data.page}
            pageSize={list.data.page_size}
            total={list.data.total}
            onPage={(page) => set({ page }, { keepPage: true })}
          />
        </>
      )}
      {map ? <MapModal key={map.id} listing={map} onClose={() => setMap(null)} /> : null}
    </Panel>
  );
}

function MapModal({ listing, onClose }: { listing: ListingRead; onClose: () => void }) {
  const save = useSetMapping();
  const [q, setQ] = useState(listing.sku ?? "");
  const [picked, setPicked] = useState<string | null>(listing.variant_id ?? null);
  const options = useStockRows(clean({ q, page_size: 10 }));
  const send = async (variantId: string | null) => {
    await save.mutateAsync({
      platform: listing.platform,
      platform_sku: listing.platform_sku ?? "",
      variant_id: variantId,
    });
    onClose();
  };
  return (
    <Modal
      open
      wide
      onOpenChange={(o) => !o && onClose()}
      title={`Petakan ${platformName(listing.platform)} ${listing.platform_sku ?? ""}`}
      footer={
        <>
          {listing.variant_id ? (
            <Button variant="ghost" busy={save.isPending} onClick={() => void send(null)}>
              Lepas pemetaan
            </Button>
          ) : null}
          <Button onClick={onClose}>{ta.cancel}</Button>
          <Button
            variant="primary"
            busy={save.isPending}
            disabled={!picked || picked === listing.variant_id}
            onClick={() => void send(picked)}
          >
            {ta.save}
          </Button>
        </>
      }
    >
      <p className="mb-3 text-sm text-zinc-600">
        {listing.name || "Tanpa nama"}.{" "}
        {listing.pending_units
          ? `${listing.pending_units} unit dari pesanan platform menunggu SKU ini; stoknya langsung dikurangi setelah disimpan.`
          : ""}
      </p>
      <Field label="Cari varian kita" className="mb-3">
        {(id) => (
          <Input
            id={id}
            value={q}
            placeholder="Nama produk atau SKU"
            onChange={(e) => setQ(e.target.value)}
          />
        )}
      </Field>
      {options.isPending ? (
        <Loading />
      ) : options.isError ? (
        <ErrorNote text={errorMessage(options.error)} />
      ) : (
        <ul className="max-h-72 divide-y divide-zinc-100 overflow-y-auto rounded-md border border-zinc-200">
          {options.data.items.map((v) => (
            <li key={v.variant_id}>
              <label className="flex cursor-pointer items-center gap-3 px-3 py-2 text-sm hover:bg-zinc-50">
                <input
                  type="radio"
                  name="variant"
                  checked={picked === v.variant_id}
                  onChange={() => setPicked(v.variant_id)}
                />
                <span className="flex-1">
                  {v.product_name} · {v.variant_name} <code className="text-xs">{v.sku}</code>
                </span>
                <span className="text-xs text-zinc-500">stok {v.stock}</span>
              </label>
            </li>
          ))}
          {options.data.items.length === 0 ? (
            <li className="px-3 py-2 text-sm text-zinc-500">Tidak ditemukan.</li>
          ) : null}
        </ul>
      )}
    </Modal>
  );
}

// ---------------------------------------------------------------- daily sales

const CHANNELS = ["shop", ...PLATFORMS] as const;
const channelName = (c: string) => (c === "shop" ? "Toko kita" : platformName(c));

function SalesTab({ f, set }: { f: Filters; set: SetFilters }) {
  const to = f.to || todayWib();
  const from = f.from || addDays(to, -13);
  const daily = useDailySales({ date_from: from, date_to: to });
  const orders = useMarketplaceOrders(
    clean({ page: f.page, platform: isPlatform(f.platform) ? f.platform : undefined }),
  );
  const days: string[] = [];
  for (let d = to; d >= from; d = addDays(d, -1)) days.push(d);
  const cell = (day: string, ch: string) =>
    daily.data?.rows.find((r) => r.day === day && r.channel === ch);

  return (
    <>
      <Panel className="mb-4">
        <Toolbar>
          <Field label={ta.dateFrom} className="mb-0">
            {(id) => (
              <Input
                id={id}
                type="date"
                value={from}
                onChange={(e) => set({ from: e.target.value })}
              />
            )}
          </Field>
          <Field label={ta.dateTo} className="mb-0">
            {(id) => (
              <Input id={id} type="date" value={to} onChange={(e) => set({ to: e.target.value })} />
            )}
          </Field>
        </Toolbar>
        {daily.isPending ? (
          <Loading />
        ) : daily.isError ? (
          <ErrorNote text={errorMessage(daily.error)} />
        ) : (
          <DataTable
            rows={days}
            rowKey={(d) => d}
            columns={[
              { key: "d", header: "Tanggal (WIB)", cell: (d) => fmtDate(`${d}T00:00:00+07:00`) },
              ...CHANNELS.map((ch) => ({
                key: ch,
                header: channelName(ch),
                align: "right" as const,
                cell: (d: string) => {
                  const r = cell(d, ch);
                  return r ? (
                    <div>
                      <p>{formatRupiah(r.revenue)}</p>
                      <p className="text-xs text-zinc-500">
                        {r.orders} pesanan · {r.quantity} unit
                      </p>
                    </div>
                  ) : (
                    <span className="text-zinc-400">–</span>
                  );
                },
              })),
            ]}
          />
        )}
        <p className="mt-2 text-xs text-zinc-500">
          Toko kita: total pesanan yang dibayar. Marketplace: yang dibayar pembeli untuk barang,
          tanpa pesanan batal atau retur.
        </p>
      </Panel>
      <Panel title="Pesanan marketplace terbaru">
        <Toolbar>
          <Select
            aria-label="Platform"
            className="md:w-44"
            value={f.platform}
            onChange={(e) => set({ platform: e.target.value })}
          >
            <option value="">Semua platform</option>
            {PLATFORMS.map((p) => (
              <option key={p} value={p}>
                {PLATFORM_LABELS[p]}
              </option>
            ))}
          </Select>
        </Toolbar>
        {orders.isPending ? (
          <Loading />
        ) : orders.isError ? (
          <ErrorNote text={errorMessage(orders.error)} />
        ) : (
          <>
            <DataTable
              rows={orders.data.items}
              rowKey={(o) => o.id}
              empty="Belum ada pesanan dari marketplace."
              columns={[
                { key: "t", header: "Waktu", cell: (o) => fmtDateTime(o.ordered_at) },
                { key: "p", header: "Platform", cell: (o) => platformName(o.platform) },
                {
                  key: "n",
                  header: "No. pesanan",
                  cell: (o) => <code className="text-xs">{o.platform_order_id}</code>,
                },
                {
                  key: "s",
                  header: ta.status,
                  cell: (o) => (
                    <Badge
                      tone={o.status === "cancelled" || o.status === "returned" ? "red" : "green"}
                    >
                      {ORDER_STATUS[o.status] ?? o.status}
                    </Badge>
                  ),
                },
                {
                  key: "i",
                  header: "Barang",
                  cell: (o) => (
                    <ul className="text-xs">
                      {o.items.map((i, n) => (
                        <li key={n}>
                          {i.quantity}× {i.sku ?? <em>{i.platform_sku} (belum dipetakan)</em>}
                          {i.stock_short ? (
                            <span className="text-red-700"> · kurang {i.stock_short}</span>
                          ) : null}
                        </li>
                      ))}
                    </ul>
                  ),
                },
                { key: "x", header: "Total", align: "right", cell: (o) => formatRupiah(o.total) },
              ]}
            />
            <Pager
              page={orders.data.page}
              pageSize={orders.data.page_size}
              total={orders.data.total}
              onPage={(page) => set({ page }, { keepPage: true })}
            />
          </>
        )}
      </Panel>
    </>
  );
}
