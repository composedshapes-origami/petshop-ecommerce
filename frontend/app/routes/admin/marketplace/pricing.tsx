import { useState } from "react";

import { api } from "~/api/client";
import type {
  AdminMarketplacePricingListParams,
  FeeSetIn,
  FeeSetRead,
  PlatformPrice,
  VariantPricing,
} from "~/api/generated/api";
import { useCategories } from "~/api/queries/admin/catalog";
import { errorMessage } from "~/api/queries/admin/common";
import {
  useDeleteFeeSet,
  useFeeSets,
  usePricing,
  useQuote,
  useSaveFeeSet,
  useSetListedPrice,
} from "~/api/queries/admin/marketplace";
import { ExportButton } from "~/components/admin/ExportButton";
import { Can } from "~/components/admin/Guard";
import {
  Badge,
  Button,
  ConfirmButton,
  cx,
  DataTable,
  ErrorNote,
  Field,
  FieldError,
  Input,
  Loading,
  Modal,
  MoneyInput,
  PageHeader,
  Pager,
  Panel,
  SearchBox,
  Select,
  Textarea,
  Toolbar,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { clean, useUrlFilters } from "~/lib/admin/filters";
import { fmtDate, todayWib } from "~/lib/admin/format";
import { feeSetApi, validateFeeSet, type FeeSetInput } from "~/lib/admin/formRules";
import {
  bpToPercent,
  FEE_GROUPS,
  feeGroupLabel,
  fmtPercentBp,
  isPlatform,
  percentToBp,
  PLATFORM_LABELS,
  PLATFORMS,
  type FeeGroup,
  type Platform,
} from "~/lib/admin/marketplace";
import { usePermissions } from "~/lib/admin/permissions";
import { formatRupiah } from "~/lib/formatRupiah";
import { useFormErrors } from "~/lib/useFormErrors";

const rp = (n: number | null | undefined) => (n == null ? "–" : formatRupiah(n));

const DEFAULTS = {
  tab: "harga",
  page: 1,
  q: "",
  platform: "",
  profit_mode: "percent",
  profit_value: 2000,
  seller_voucher: 0,
  own_costs: 0,
  adjustment: 0,
  as_of: "",
};

type Filters = typeof DEFAULTS;

const ERRORS: Record<string, string> = {
  NO_COST_PRICE: "HPP belum diisi",
  NO_FEE_SET: "Belum ada tarif",
  RATE_TOO_HIGH: "Potongan ≥ 100%",
};

/** A18 marketplace pricing (R23): recommended prices worked back from HPP and dated fee rates. */
export default function MarketplacePricing() {
  return (
    <Can section="marketplace" page>
      <PricingPage />
    </Can>
  );
}

function PricingPage() {
  const [f, set] = useUrlFilters(DEFAULTS);
  return (
    <>
      <PageHeader
        title="Harga Jual Marketplace"
        lead="Harga yang disarankan per varian dan platform, dihitung mundur dari HPP, target laba dan tarif potongan platform yang berlaku. Harga tidak dikirim ke platform; ubah listing Anda sendiri."
      />
      <div className="mb-4 flex gap-1 border-b border-zinc-200" role="tablist">
        {[
          ["harga", "Harga per varian"],
          ["tarif", "Tarif platform"],
        ].map(([key, label]) => (
          <button
            key={key}
            type="button"
            role="tab"
            aria-selected={f.tab === key}
            className={cx(
              "-mb-px border-b-2 px-4 py-2 text-sm font-medium",
              f.tab === key
                ? "border-zinc-900 text-zinc-900"
                : "border-transparent text-zinc-500 hover:text-zinc-800",
            )}
            onClick={() => set({ tab: key })}
          >
            {label}
          </button>
        ))}
      </div>
      {f.tab === "tarif" ? <FeeSets f={f} set={set} /> : <PriceTable f={f} set={set} />}
    </>
  );
}

type SetFilters = ReturnType<typeof useUrlFilters<Filters>>[1];

function queryOf(f: Filters): AdminMarketplacePricingListParams {
  return clean({
    page: f.page,
    q: f.q,
    platform: isPlatform(f.platform) ? f.platform : undefined,
    profit_mode: f.profit_mode === "amount" ? "amount" : "percent",
    profit_value: f.profit_value,
    seller_voucher: f.seller_voucher,
    own_costs: f.own_costs,
    adjustment: f.adjustment,
    as_of: f.as_of,
  }) as AdminMarketplacePricingListParams;
}

// ---------------------------------------------------------------- prices

function PriceTable({ f, set }: { f: Filters; set: SetFilters }) {
  const query = queryOf(f);
  const list = usePricing(query);
  const [openId, setOpenId] = useState<string | null>(null);
  // Follow the live row, so a saved listed price shows its warning straight away.
  const open = list.data?.items.find((v) => v.variant_id === openId) ?? null;
  const { page: _p, ...exportQuery } = query;
  const platforms: Platform[] = isPlatform(f.platform) ? [f.platform] : [...PLATFORMS];

  return (
    <>
      <Assumptions f={f} set={set} />
      <Panel>
        <Toolbar>
          <SearchBox
            value={f.q}
            onSearch={(q) => set({ q })}
            placeholder="Cari produk, varian, SKU…"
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
          <div className="md:ml-auto">
            <ExportButton
              section="marketplace"
              file="harga-marketplace"
              call={() =>
                api.adminExports.adminExportsMarketplacePricing(exportQuery, { format: "blob" })
              }
            />
          </div>
        </Toolbar>
        {list.isPending ? (
          <Loading />
        ) : list.isError ? (
          <ErrorNote text={errorMessage(list.error)} />
        ) : (
          <>
            <DataTable
              rows={list.data.items}
              rowKey={(v) => v.variant_id}
              empty="Belum ada varian."
              onRowClick={(v) => setOpenId(v.variant_id)}
              columns={[
                {
                  key: "p",
                  header: "Produk",
                  cell: (v) => (
                    <div>
                      <p className="font-medium">{v.product_name}</p>
                      <p className="text-xs text-zinc-500">
                        {v.variant_name} · <code>{v.sku}</code>
                      </p>
                    </div>
                  ),
                },
                { key: "hpp", header: "HPP", align: "right", cell: (v) => rp(v.hpp) },
                {
                  key: "t",
                  header: "Target diterima",
                  align: "right",
                  cell: (v) => rp(v.target_payout),
                },
                ...platforms.map((pl) => ({
                  key: pl,
                  header: PLATFORM_LABELS[pl],
                  align: "right" as const,
                  cell: (v: VariantPricing) => (
                    <PriceCell p={v.platforms.find((x) => x.platform === pl)} />
                  ),
                })),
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
      </Panel>
      {open ? <VariantModal v={open} f={f} onClose={() => setOpenId(null)} /> : null}
    </>
  );
}

function PriceCell({ p }: { p: PlatformPrice | undefined }) {
  if (!p) return "–";
  if (p.error) return <span className="text-xs text-zinc-500">{ERRORS[p.error] ?? p.error}</span>;
  return (
    <div>
      <p className="font-semibold">{rp(p.recommended_price)}</p>
      <p className="text-xs text-zinc-500">
        Laba {rp(p.profit)} · {fmtPercentBp(p.margin_bp)}
      </p>
      {p.below_recommendation ? (
        <Badge tone="red">Tayang {rp(p.listed_price)}</Badge>
      ) : p.listed_price != null ? (
        <Badge tone="green">Tayang {rp(p.listed_price)}</Badge>
      ) : null}
    </div>
  );
}

/** The calculation inputs. Kept in the URL like any filter, applied together. */
function Assumptions({ f, set }: { f: Filters; set: SetFilters }) {
  const [mode, setMode] = useState(f.profit_mode);
  const [profitAmount, setProfitAmount] = useState<number | null>(
    f.profit_mode === "amount" ? f.profit_value : 0,
  );
  const [profitPct, setProfitPct] = useState(
    f.profit_mode === "amount" ? "20" : bpToPercent(f.profit_value),
  );
  const [voucher, setVoucher] = useState<number | null>(f.seller_voucher);
  const [own, setOwn] = useState<number | null>(f.own_costs);
  const [adjustment, setAdjustment] = useState(String(f.adjustment));
  const [asOf, setAsOf] = useState(f.as_of || todayWib());
  const pctBp = percentToBp(profitPct);
  const adj = /^-?\d{1,10}$/.test(adjustment.trim()) ? Number(adjustment) : null;
  const pctError = mode === "percent" && pctBp === null ? ta.rules.percent : undefined;
  const adjError = adj === null ? "Biaya penyesuaian harus angka rupiah (boleh minus)" : undefined;

  const apply = () => {
    if (pctError || adjError) return;
    set({
      profit_mode: mode,
      profit_value: mode === "amount" ? (profitAmount ?? 0) : (pctBp ?? 0),
      seller_voucher: voucher ?? 0,
      own_costs: own ?? 0,
      adjustment: adj ?? 0,
      as_of: asOf === todayWib() ? "" : asOf,
    });
  };

  return (
    <Panel title="Asumsi perhitungan" className="mb-4">
      <div className="grid gap-x-4 md:grid-cols-3 lg:grid-cols-6">
        <Field label="Target laba">
          {(id) => (
            <Select id={id} value={mode} onChange={(e) => setMode(e.target.value)}>
              <option value="percent">% dari HPP</option>
              <option value="amount">Rupiah per unit</option>
            </Select>
          )}
        </Field>
        {mode === "percent" ? (
          <Field label="Laba (% HPP)" error={pctError}>
            {(id) => (
              <Input
                id={id}
                inputMode="decimal"
                value={profitPct}
                onChange={(e) => setProfitPct(e.target.value)}
              />
            )}
          </Field>
        ) : (
          <Field label="Laba (Rp)">
            {(id) => <MoneyInput id={id} value={profitAmount} onChange={setProfitAmount} />}
          </Field>
        )}
        <Field label="Voucher toko" hint="Ditanggung penjual">
          {(id) => <MoneyInput id={id} value={voucher} onChange={setVoucher} />}
        </Field>
        <Field label="Biaya sendiri" hint="Mis. kemasan, per unit">
          {(id) => <MoneyInput id={id} value={own} onChange={setOwn} />}
        </Field>
        <Field label="Biaya penyesuaian" hint="Perkiraan, Rp (boleh minus)" error={adjError}>
          {(id) => (
            <Input
              id={id}
              inputMode="numeric"
              value={adjustment}
              onChange={(e) => setAdjustment(e.target.value)}
            />
          )}
        </Field>
        <Field label="Tarif per tanggal">
          {(id) => (
            <Input id={id} type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} />
          )}
        </Field>
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-3">
        <Button variant="primary" onClick={apply}>
          Hitung ulang
        </Button>
        <p className="text-xs text-zinc-500">
          Harga = voucher + (HPP + laba + biaya sendiri + biaya tetap) ÷ (1 − total persen),
          dibulatkan ke atas.
        </p>
      </div>
    </Panel>
  );
}

function VariantModal({ v, f, onClose }: { v: VariantPricing; f: Filters; onClose: () => void }) {
  return (
    <Modal
      open
      wide
      onOpenChange={(o) => !o && onClose()}
      title={`${v.product_name} · ${v.variant_name}`}
      footer={<Button onClick={onClose}>{ta.close}</Button>}
    >
      <p className="mb-4 text-sm text-zinc-600">
        SKU <code>{v.sku}</code> · HPP {rp(v.hpp)} · harga di toko {rp(v.shop_price)} · target
        diterima {rp(v.target_payout)}
      </p>
      <div className="space-y-5">
        {v.platforms.map((p) => (
          <PlatformBreakdown key={p.platform} v={v} p={p} f={f} />
        ))}
      </div>
    </Modal>
  );
}

function PlatformBreakdown({ v, p, f }: { v: VariantPricing; p: PlatformPrice; f: Filters }) {
  const { can } = usePermissions();
  const quote = useQuote(
    p.fee_set && p.recommended_price != null
      ? {
          fee_set_id: p.fee_set.id,
          price: p.recommended_price,
          seller_voucher: f.seller_voucher,
          adjustment: f.adjustment,
          hpp: v.hpp,
          own_costs: f.own_costs,
        }
      : null,
  );
  const save = useSetListedPrice();
  const [listed, setListed] = useState<number | null>(p.listed_price);
  const platform = p.platform as Platform;

  return (
    <section className="rounded-md border border-zinc-200 p-3">
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-semibold">{PLATFORM_LABELS[platform]}</h3>
        {p.fee_set ? (
          <p className="text-xs text-zinc-500">
            Tarif: {p.fee_set.name}
            {p.fee_set.seller_program ? ` (${p.fee_set.seller_program})` : ""}, berlaku{" "}
            {fmtDate(p.fee_set.effective_from)}
          </p>
        ) : null}
      </div>
      {p.error ? (
        <p className="text-sm text-zinc-600">{ERRORS[p.error] ?? p.error}</p>
      ) : quote.isPending ? (
        <Loading />
      ) : quote.isError ? (
        <ErrorNote text={errorMessage(quote.error)} />
      ) : (
        <table className="w-full text-sm">
          <tbody className="[&_td]:py-1">
            <tr>
              <td>Harga jual disarankan</td>
              <td className="text-right font-semibold tabular-nums">{rp(quote.data.price)}</td>
            </tr>
            <tr>
              <td>Voucher toko ditanggung penjual</td>
              <td className="text-right tabular-nums">−{rp(quote.data.seller_voucher)}</td>
            </tr>
            {quote.data.lines.map((l, i) => (
              <tr key={i}>
                <td>
                  {l.label}{" "}
                  <span className="text-xs text-zinc-500">
                    {feeGroupLabel(l.fee_group)}
                    {l.percent_bp
                      ? ` · ${fmtPercentBp(l.percent_bp)} × ${rp(quote.data.base)}`
                      : ""}
                    {l.fixed_amount ? ` · tetap ${rp(l.fixed_amount)}` : ""}
                    {l.cap != null ? ` · maks ${rp(l.cap)}` : ""}
                  </span>
                </td>
                <td className="text-right tabular-nums">−{rp(l.amount)}</td>
              </tr>
            ))}
            <tr className="border-t border-zinc-200 font-medium">
              <td>Estimasi total penghasilan</td>
              <td className="text-right tabular-nums">{rp(quote.data.estimated_payout)}</td>
            </tr>
            <tr>
              <td>Biaya penyesuaian</td>
              <td className="text-right tabular-nums">−{rp(quote.data.adjustment)}</td>
            </tr>
            <tr className="font-semibold">
              <td>Penghasilan akhir</td>
              <td className="text-right tabular-nums">{rp(quote.data.final_payout)}</td>
            </tr>
            <tr>
              <td>Laba (setelah HPP {rp(quote.data.hpp)} dan biaya sendiri)</td>
              <td className="text-right tabular-nums">
                {rp(quote.data.profit)} · {fmtPercentBp(quote.data.margin_bp)}
              </td>
            </tr>
          </tbody>
        </table>
      )}
      <div className="mt-3 flex flex-wrap items-end gap-2">
        <Field label="Harga tayang di platform" className="mb-0 w-48">
          {(id) => (
            <MoneyInput
              id={id}
              allowEmpty
              value={listed}
              disabled={!can("marketplace", "update")}
              onChange={setListed}
            />
          )}
        </Field>
        {can("marketplace", "update") ? (
          <Button
            busy={save.isPending}
            disabled={listed === p.listed_price}
            onClick={() =>
              void save.mutateAsync({ variantId: v.variant_id, platform, price: listed })
            }
          >
            Simpan
          </Button>
        ) : null}
        {p.below_recommendation ? <Badge tone="red">Di bawah harga disarankan</Badge> : null}
      </div>
    </section>
  );
}

// ---------------------------------------------------------------- fee sets

function FeeSets({ f, set }: { f: Filters; set: SetFilters }) {
  const { can } = usePermissions();
  const list = useFeeSets(
    clean({ page: f.page, platform: isPlatform(f.platform) ? f.platform : undefined }),
  );
  const del = useDeleteFeeSet();
  const [edit, setEdit] = useState<{ fs: FeeSetRead | null; copy: boolean } | null>(null);

  return (
    <Panel>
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
        {can("marketplace", "create") ? (
          <Button
            variant="primary"
            className="md:ml-auto"
            onClick={() => setEdit({ fs: null, copy: false })}
          >
            + Tambah tarif
          </Button>
        ) : null}
      </Toolbar>
      <p className="mb-3 text-xs text-zinc-500">
        Tarif berubah? Pakai “Salin jadi tarif baru” dengan tanggal berlaku baru, supaya tarif lama
        tetap tersimpan. Untuk tiap varian dipakai tarif terbaru yang sudah berlaku, yang paling
        cocok dengan kategorinya.
      </p>
      {list.isPending ? (
        <Loading />
      ) : list.isError ? (
        <ErrorNote text={errorMessage(list.error)} />
      ) : (
        <>
          <DataTable
            rows={list.data.items}
            rowKey={(s) => s.id}
            empty="Belum ada tarif. Isi dari halaman rincian penghasilan pesanan di platform."
            columns={[
              {
                key: "p",
                header: "Platform",
                cell: (s) => PLATFORM_LABELS[s.platform as Platform] ?? s.platform,
              },
              {
                key: "n",
                header: "Tarif",
                cell: (s) => (
                  <div>
                    <p className="font-medium">{s.name}</p>
                    <p className="text-xs text-zinc-500">
                      {s.seller_program || "Tanpa program"} · {s.category_name ?? "Semua kategori"}
                    </p>
                  </div>
                ),
              },
              { key: "d", header: "Berlaku", cell: (s) => fmtDate(s.effective_from) },
              {
                key: "r",
                header: "Total %",
                align: "right",
                cell: (s) => fmtPercentBp(s.total_rate_bp),
              },
              { key: "x", header: "Biaya tetap", align: "right", cell: (s) => rp(s.fixed_total) },
              {
                key: "a",
                header: "",
                cell: (s) => (
                  <div className="flex justify-end gap-1">
                    {can("marketplace", "update") ? (
                      <Button size="sm" onClick={() => setEdit({ fs: s, copy: false })}>
                        {ta.edit}
                      </Button>
                    ) : null}
                    {can("marketplace", "create") ? (
                      <Button size="sm" onClick={() => setEdit({ fs: s, copy: true })}>
                        Salin jadi tarif baru
                      </Button>
                    ) : null}
                    {can("marketplace", "delete") ? (
                      <ConfirmButton
                        size="sm"
                        label={ta.delete}
                        title="Hapus tarif ini?"
                        body="Harga yang memakai tarif ini akan dihitung dengan tarif lain yang berlaku."
                        confirmLabel={ta.delete}
                        onConfirm={() => del.mutateAsync(s.id)}
                      />
                    ) : null}
                  </div>
                ),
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
      {edit ? (
        <FeeSetModal
          key={(edit.fs?.id ?? "new") + String(edit.copy)}
          fs={edit.fs}
          copy={edit.copy}
          onClose={() => setEdit(null)}
        />
      ) : null}
    </Panel>
  );
}

function formOf(
  fs: FeeSetRead | null,
  copy: boolean,
): FeeSetInput & {
  category_id: string;
  percent_base: FeeSetIn["percent_base"];
} {
  return {
    platform: fs?.platform ?? "shopee",
    name: fs?.name ?? "",
    category_id: fs?.category_id ?? "",
    seller_program: fs?.seller_program ?? "",
    effective_from: copy || !fs ? todayWib() : fs.effective_from,
    percent_base: fs?.percent_base ?? "after_seller_voucher",
    rounding_step: fs?.rounding_step ?? 0,
    notes: fs?.notes ?? "",
    lines: fs?.lines.map((l) => ({
      fee_group: l.fee_group,
      label: l.label,
      fixed_amount: l.fixed_amount ?? 0,
      percent: l.percent_bp ? bpToPercent(l.percent_bp) : "",
      cap: l.cap ?? null,
    })) ?? [
      {
        fee_group: "platform",
        label: "Biaya Administrasi",
        fixed_amount: 0,
        percent: "",
        cap: null,
      },
    ],
  };
}

function FeeSetModal({
  fs,
  copy,
  onClose,
}: {
  fs: FeeSetRead | null;
  copy: boolean;
  onClose: () => void;
}) {
  const categories = useCategories();
  const save = useSaveFeeSet(copy ? null : (fs?.id ?? null));
  const [form, setForm] = useState(() => formOf(fs, copy));
  const errors = useFormErrors(validateFeeSet(form), [form], feeSetApi);
  const setF = <K extends keyof typeof form>(k: K, v: (typeof form)[K]) =>
    setForm((x) => ({ ...x, [k]: v }));
  const setLine = (i: number, patch: Partial<(typeof form.lines)[number]>) =>
    setForm((x) => ({ ...x, lines: x.lines.map((l, j) => (j === i ? { ...l, ...patch } : l)) }));
  const totalBp = form.lines.reduce((s, l) => s + (percentToBp(l.percent) ?? 0), 0);

  const submit = () =>
    errors.submit(async () => {
      await save.mutateAsync({
        platform: form.platform as Platform,
        name: form.name,
        category_id: form.category_id || null,
        seller_program: form.seller_program,
        effective_from: form.effective_from,
        percent_base: form.percent_base,
        rounding_step: form.rounding_step,
        notes: form.notes,
        lines: form.lines.map((l) => ({
          fee_group: l.fee_group as FeeGroup,
          label: l.label,
          fixed_amount: l.fixed_amount,
          percent_bp: percentToBp(l.percent) ?? 0,
          cap: l.cap,
        })),
      });
      onClose();
    });

  return (
    <Modal
      open
      wide
      onOpenChange={(o) => !o && onClose()}
      title={copy ? "Tarif baru (salinan)" : fs ? "Ubah tarif" : "Tambah tarif"}
      footer={
        <>
          <Button onClick={onClose}>{ta.cancel}</Button>
          <Button variant="primary" busy={save.isPending} onClick={() => void submit()}>
            {ta.save}
          </Button>
        </>
      }
    >
      <div className="grid gap-x-4 md:grid-cols-2">
        <Field label="Platform" required error={errors.of("platform")}>
          {(id) => (
            <Select
              id={id}
              value={form.platform}
              onChange={(e) => setF("platform", e.target.value)}
            >
              {PLATFORMS.map((p) => (
                <option key={p} value={p}>
                  {PLATFORM_LABELS[p]}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label="Nama tarif" required error={errors.of("name")}>
          {(id) => (
            <Input
              id={id}
              maxLength={120}
              placeholder="Contoh: Shopee Star, Makanan Hewan"
              value={form.name}
              onChange={(e) => setF("name", e.target.value)}
            />
          )}
        </Field>
        <Field label="Program penjual" error={errors.of("seller_program")}>
          {(id) => (
            <Input
              id={id}
              maxLength={120}
              placeholder="Contoh: Gratis Ongkir XTRA + Promo XTRA+"
              value={form.seller_program}
              onChange={(e) => setF("seller_program", e.target.value)}
            />
          )}
        </Field>
        <Field label="Kategori" hint="Kosong = semua kategori" error={errors.of("category_id")}>
          {(id) => (
            <Select
              id={id}
              value={form.category_id}
              onChange={(e) => setF("category_id", e.target.value)}
            >
              <option value="">Semua kategori</option>
              {categories.data?.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.parent_id ? "— " : ""}
                  {c.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label="Berlaku mulai" required error={errors.of("effective_from")}>
          {(id) => (
            <Input
              id={id}
              type="date"
              value={form.effective_from}
              onChange={(e) => setF("effective_from", e.target.value)}
            />
          )}
        </Field>
        <Field label="Persen dihitung dari">
          {(id) => (
            <Select
              id={id}
              value={form.percent_base}
              onChange={(e) => setF("percent_base", e.target.value as FeeSetIn["percent_base"])}
            >
              <option value="after_seller_voucher">Harga setelah voucher toko (Shopee)</option>
              <option value="price">Harga penuh</option>
            </Select>
          )}
        </Field>
        <Field
          label="Pembulatan harga"
          hint="0 = tidak dibulatkan. Contoh: 500 → Rp 138.250 jadi Rp 138.500"
          error={errors.of("rounding_step")}
        >
          {(id) => (
            <MoneyInput
              id={id}
              value={form.rounding_step}
              onChange={(v) => setF("rounding_step", v ?? 0)}
            />
          )}
        </Field>
        <Field label="Catatan" error={errors.of("notes")}>
          {(id) => (
            <Textarea
              id={id}
              rows={2}
              maxLength={500}
              value={form.notes}
              onChange={(e) => setF("notes", e.target.value)}
            />
          )}
        </Field>
      </div>

      <h3 className="mt-2 mb-2 font-semibold">Baris biaya</h3>
      <p className="mb-3 text-xs text-zinc-500">
        Isi persis seperti rincian penghasilan platform. Satu baris bisa berupa persen, biaya tetap,
        atau keduanya. Total persen sekarang <strong>{fmtPercentBp(totalBp)}</strong>.
      </p>
      <FieldError text={errors.of("lines")} />
      <div className="space-y-3">
        {form.lines.map((l, i) => (
          <div
            key={i}
            className="grid gap-x-3 rounded-md border border-zinc-200 p-3 md:grid-cols-[10rem_1fr_7rem_9rem_9rem_auto]"
          >
            <Field label="Jenis" className="mb-2 md:mb-0">
              {(id) => (
                <Select
                  id={id}
                  value={l.fee_group}
                  onChange={(e) => setLine(i, { fee_group: e.target.value })}
                >
                  {FEE_GROUPS.map((g) => (
                    <option key={g.value} value={g.value}>
                      {g.label}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field
              label="Nama biaya"
              required
              className="mb-2 md:mb-0"
              error={errors.of(`lines.${i}.label`)}
            >
              {(id) => (
                <Input
                  id={id}
                  maxLength={80}
                  placeholder={FEE_GROUPS.find((g) => g.value === l.fee_group)?.example}
                  value={l.label}
                  onChange={(e) => setLine(i, { label: e.target.value })}
                />
              )}
            </Field>
            <Field
              label="Persen (%)"
              className="mb-2 md:mb-0"
              error={errors.of(`lines.${i}.percent_bp`)}
            >
              {(id) => (
                <Input
                  id={id}
                  inputMode="decimal"
                  placeholder="0"
                  value={l.percent}
                  onChange={(e) => setLine(i, { percent: e.target.value })}
                />
              )}
            </Field>
            <Field
              label="Biaya tetap"
              className="mb-2 md:mb-0"
              error={errors.of(`lines.${i}.fixed_amount`)}
            >
              {(id) => (
                <MoneyInput
                  id={id}
                  value={l.fixed_amount}
                  onChange={(v) => setLine(i, { fixed_amount: v ?? 0 })}
                />
              )}
            </Field>
            <Field label="Maks (Rp)" className="mb-2 md:mb-0" error={errors.of(`lines.${i}.cap`)}>
              {(id) => (
                <MoneyInput
                  id={id}
                  allowEmpty
                  placeholder="Tanpa batas"
                  value={l.cap}
                  onChange={(v) => setLine(i, { cap: v })}
                />
              )}
            </Field>
            <div className="flex items-end">
              <Button
                size="sm"
                variant="ghost"
                aria-label={`Hapus baris ${i + 1}`}
                onClick={() => setForm((x) => ({ ...x, lines: x.lines.filter((_, j) => j !== i) }))}
              >
                Hapus
              </Button>
            </div>
          </div>
        ))}
      </div>
      <Button
        className="mt-3"
        size="sm"
        onClick={() =>
          setForm((x) => ({
            ...x,
            lines: [
              ...x.lines,
              { fee_group: "platform", label: "", fixed_amount: 0, percent: "", cap: null },
            ],
          }))
        }
      >
        + Tambah baris
      </Button>
    </Modal>
  );
}
