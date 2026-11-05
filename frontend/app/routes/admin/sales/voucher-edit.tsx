import { useState } from "react";
import { useNavigate, useParams } from "react-router";

import type { VoucherCreate, VoucherRead } from "~/api/generated/api";
import { useCategories, useProducts } from "~/api/queries/admin/catalog";
import { errorMessage } from "~/api/queries/admin/common";
import {
  useCreateVoucher,
  useDeleteVoucher,
  useUpdateVoucher,
  useVoucher,
  useVoucherStats,
} from "~/api/queries/admin/sales";
import { Can } from "~/components/admin/Guard";
import {
  Badge,
  Button,
  Checkbox,
  ConfirmButton,
  ErrorNote,
  Field,
  Input,
  Loading,
  MoneyInput,
  PageHeader,
  Panel,
  Select,
  Stat,
  Textarea,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { fmtDateTime, fromLocalInput, toLocalInput } from "~/lib/admin/format";
import { VOUCHER_STATUS } from "~/lib/admin/labels";
import { validateVoucher, voucherApi } from "~/lib/admin/formRules";
import { usePermissions } from "~/lib/admin/permissions";
import { formatRupiah } from "~/lib/formatRupiah";
import { useFormErrors } from "~/lib/useFormErrors";

type Form = Omit<VoucherCreate, "starts_at" | "ends_at"> & { starts_at: string; ends_at: string };

function formOf(v?: VoucherRead): Form {
  return {
    code: v?.code ?? "",
    name: v?.name ?? "",
    description: v?.description ?? "",
    type: v?.type ?? "percentage",
    value: v?.value ?? 10,
    max_discount: v?.max_discount ?? 25_000,
    min_subtotal: v?.min_subtotal ?? 0,
    starts_at: toLocalInput(v?.starts_at),
    ends_at: toLocalInput(v?.ends_at),
    usage_limit: v?.usage_limit ?? null,
    per_customer_limit: v?.per_customer_limit ?? 1,
    first_order_only: v?.first_order_only ?? false,
    is_active: v?.is_active ?? true,
    show_on_shop: v?.show_on_shop ?? false,
    product_ids: v?.product_ids ?? [],
    category_ids: v?.category_ids ?? [],
  };
}

/** A7 voucher editor: /admin/vouchers/new and /admin/vouchers/:voucherId */
export default function VoucherEdit() {
  const { voucherId } = useParams();
  const q = useVoucher(voucherId);
  if (!voucherId)
    return (
      <Can section="vouchers" action="create" page>
        <Editor />
      </Can>
    );
  return (
    <Can section="vouchers" action="view" page>
      {q.isPending ? (
        <Loading />
      ) : q.isError ? (
        <ErrorNote text={errorMessage(q.error)} />
      ) : (
        <Editor key={q.data.updated_at} voucher={q.data} />
      )}
    </Can>
  );
}

function Editor({ voucher }: { voucher?: VoucherRead }) {
  const navigate = useNavigate();
  const { can } = usePermissions();
  const create = useCreateVoucher();
  const update = useUpdateVoucher(voucher?.id ?? "");
  const del = useDeleteVoucher();
  const categories = useCategories();
  const [productQuery, setProductQuery] = useState("");
  const products = useProducts({ q: productQuery || undefined, page: 1 });
  const [f, setF] = useState<Form>(() => formOf(voucher));
  const editable = voucher ? can("vouchers", "update") : can("vouchers", "create");
  const errors = useFormErrors(validateVoucher(f), f, voucherApi);
  const set = <K extends keyof Form>(k: K, v: Form[K]) => setF((x) => ({ ...x, [k]: v }));
  const toggleIn = (k: "product_ids" | "category_ids", id: string) =>
    set(
      k,
      (f[k] ?? []).includes(id) ? (f[k] ?? []).filter((x) => x !== id) : [...(f[k] ?? []), id],
    );

  const save = async () => {
    const body: VoucherCreate = {
      ...f,
      max_discount: f.type === "fixed" ? null : f.max_discount,
      starts_at: fromLocalInput(f.starts_at),
      ends_at: fromLocalInput(f.ends_at),
    };
    if (voucher) await update.mutateAsync(body);
    else {
      const v = await create.mutateAsync(body);
      void navigate(`/admin/vouchers/${v.id}`, { replace: true });
    }
  };

  return (
    <>
      <PageHeader
        title={voucher ? voucher.code : "Voucher baru"}
        back={{ to: "/admin/vouchers", label: "Voucher" }}
        lead={
          voucher ? (
            <Badge tone={VOUCHER_STATUS[voucher.status]?.tone}>
              {VOUCHER_STATUS[voucher.status]?.label}
            </Badge>
          ) : (
            "Kode otomatis ditulis huruf besar."
          )
        }
        actions={
          voucher && can("vouchers", "delete") ? (
            <ConfirmButton
              label={ta.delete}
              title={`Hapus ${voucher.code}?`}
              body="Voucher yang sudah dipakai tidak bisa dihapus, hanya dinonaktifkan."
              confirmLabel={ta.delete}
              onConfirm={() => del.mutateAsync(voucher.id).then(() => navigate("/admin/vouchers"))}
            />
          ) : null
        }
      />
      {voucher ? <Stats id={voucher.id} /> : null}
      <div className="grid gap-6 xl:grid-cols-2">
        <Panel title="Voucher">
          <div className="grid gap-x-4 sm:grid-cols-2">
            <Field label="Kode" required error={errors.of("code")}>
              {(id) => (
                <Input
                  id={id}
                  value={f.code}
                  disabled={!editable || (voucher?.used_count ?? 0) > 0}
                  onChange={(e) =>
                    set("code", e.target.value.toUpperCase().replace(/[^A-Z0-9_-]/g, ""))
                  }
                />
              )}
            </Field>
            <Field label={ta.name} required error={errors.of("name")}>
              {(id) => (
                <Input
                  id={id}
                  value={f.name}
                  disabled={!editable}
                  onChange={(e) => set("name", e.target.value)}
                />
              )}
            </Field>
          </div>
          <Field label={ta.description} error={errors.of("description")}>
            {(id) => (
              <Textarea
                id={id}
                value={f.description ?? ""}
                disabled={!editable}
                onChange={(e) => set("description", e.target.value)}
              />
            )}
          </Field>
          <div className="grid gap-x-4 sm:grid-cols-2">
            <Field label="Jenis" required error={errors.of("type")}>
              {(id) => (
                <Select
                  id={id}
                  value={f.type}
                  disabled={!editable}
                  onChange={(e) => set("type", e.target.value as Form["type"])}
                >
                  <option value="percentage">Persentase</option>
                  <option value="fixed">Potongan tetap</option>
                  <option value="free_shipping">Gratis ongkir</option>
                </Select>
              )}
            </Field>
            {f.type === "percentage" ? (
              <Field label="Persen (1–100)" required error={errors.of("value")}>
                {(id) => (
                  <Input
                    id={id}
                    type="number"
                    min={1}
                    max={100}
                    value={f.value ?? 0}
                    disabled={!editable}
                    onChange={(e) => set("value", Number(e.target.value))}
                  />
                )}
              </Field>
            ) : f.type === "fixed" ? (
              <Field label="Potongan" required error={errors.of("value")}>
                {(id) => (
                  <MoneyInput
                    id={id}
                    value={f.value ?? 0}
                    disabled={!editable}
                    onChange={(v) => set("value", v ?? 0)}
                  />
                )}
              </Field>
            ) : (
              <div />
            )}
            {f.type !== "fixed" ? (
              <Field
                label={f.type === "percentage" ? "Potongan maksimal" : "Ongkir ditanggung maksimal"}
                required
                error={errors.of("max_discount")}
              >
                {(id) => (
                  <MoneyInput
                    id={id}
                    allowEmpty
                    value={f.max_discount ?? null}
                    disabled={!editable}
                    onChange={(v) => set("max_discount", v)}
                  />
                )}
              </Field>
            ) : null}
            <Field label="Minimum belanja" error={errors.of("min_subtotal")}>
              {(id) => (
                <MoneyInput
                  id={id}
                  value={f.min_subtotal ?? 0}
                  disabled={!editable}
                  onChange={(v) => set("min_subtotal", v ?? 0)}
                />
              )}
            </Field>
          </div>
        </Panel>
        <Panel title="Aturan">
          <div className="grid gap-x-4 sm:grid-cols-2">
            <Field
              label="Mulai (WIB)"
              hint="Kosong = langsung berlaku"
              error={errors.of("starts_at")}
            >
              {(id) => (
                <Input
                  id={id}
                  type="datetime-local"
                  value={f.starts_at}
                  disabled={!editable}
                  onChange={(e) => set("starts_at", e.target.value)}
                />
              )}
            </Field>
            <Field label="Berakhir (WIB)" hint="Kosong = tanpa batas" error={errors.of("ends_at")}>
              {(id) => (
                <Input
                  id={id}
                  type="datetime-local"
                  value={f.ends_at}
                  disabled={!editable}
                  onChange={(e) => set("ends_at", e.target.value)}
                />
              )}
            </Field>
            <Field
              label="Batas total pemakaian"
              hint="Kosong = tanpa batas"
              error={errors.of("usage_limit")}
            >
              {(id) => (
                <Input
                  id={id}
                  type="number"
                  min={1}
                  value={f.usage_limit ?? ""}
                  disabled={!editable}
                  onChange={(e) =>
                    set("usage_limit", e.target.value ? Number(e.target.value) : null)
                  }
                />
              )}
            </Field>
            <Field
              label="Batas per pelanggan"
              hint="Kosong = tanpa batas"
              error={errors.of("per_customer_limit")}
            >
              {(id) => (
                <Input
                  id={id}
                  type="number"
                  min={1}
                  value={f.per_customer_limit ?? ""}
                  disabled={!editable}
                  onChange={(e) =>
                    set("per_customer_limit", e.target.value ? Number(e.target.value) : null)
                  }
                />
              )}
            </Field>
          </div>
          <div className="flex flex-col gap-2">
            <Checkbox
              label="Hanya untuk pesanan pertama"
              checked={!!f.first_order_only}
              disabled={!editable}
              onChange={(v) => set("first_order_only", v)}
            />
            <Checkbox
              label="Aktif"
              checked={!!f.is_active}
              disabled={!editable}
              onChange={(v) => set("is_active", v)}
            />
            <Checkbox
              label="Tampilkan kodenya di toko"
              checked={!!f.show_on_shop}
              disabled={!editable}
              onChange={(v) => set("show_on_shop", v)}
            />
          </div>
        </Panel>
        <Panel title="Berlaku untuk" className="xl:col-span-2">
          <p className="mb-3 text-sm text-zinc-600">
            Kosongkan keduanya agar berlaku untuk semua produk.
          </p>
          <div className="grid gap-6 lg:grid-cols-2">
            <div>
              <p className="mb-2 text-sm font-medium">Kategori</p>
              <div className="flex flex-col gap-1">
                {categories.data?.map((c) => (
                  <Checkbox
                    key={c.id}
                    label={`${c.parent_id ? "— " : ""}${c.name}`}
                    checked={(f.category_ids ?? []).includes(c.id)}
                    disabled={!editable}
                    onChange={() => toggleIn("category_ids", c.id)}
                  />
                ))}
              </div>
            </div>
            <div>
              <p className="mb-2 text-sm font-medium">
                Produk ({(f.product_ids ?? []).length} dipilih)
              </p>
              <Input
                type="search"
                placeholder="Cari produk…"
                aria-label="Cari produk"
                value={productQuery}
                onChange={(e) => setProductQuery(e.target.value)}
              />
              <div className="mt-2 flex max-h-60 flex-col gap-1 overflow-y-auto">
                {products.data?.items.map((p) => (
                  <Checkbox
                    key={p.id}
                    label={p.name}
                    checked={(f.product_ids ?? []).includes(p.id)}
                    disabled={!editable}
                    onChange={() => toggleIn("product_ids", p.id)}
                  />
                ))}
              </div>
            </div>
          </div>
        </Panel>
      </div>
      {editable ? (
        <div className="mt-6 flex justify-end">
          <Button
            variant="primary"
            busy={create.isPending || update.isPending}
            onClick={() => void errors.submit(save)}
          >
            {voucher ? ta.save : "Buat voucher"}
          </Button>
        </div>
      ) : null}
    </>
  );
}

function Stats({ id }: { id: string }) {
  const s = useVoucherStats(id);
  if (!s.data) return null;
  return (
    <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <Stat
        label="Dipakai"
        value={s.data.uses}
        hint={s.data.revoked ? `${s.data.revoked} dikembalikan (pesanan batal)` : undefined}
      />
      <Stat label="Pelanggan berbeda" value={s.data.unique_customers} />
      <Stat label="Total diskon" value={formatRupiah(s.data.total_discount)} />
      <Stat
        label="Terakhir dipakai"
        value={<span className="text-base">{fmtDateTime(s.data.last_used_at)}</span>}
      />
    </div>
  );
}
