import { useState } from "react";
import { useNavigate, useParams } from "react-router";

import { api } from "~/api/client";
import type { ProductRead, VariantCreate, VariantRead, VariantUpdate } from "~/api/generated/api";
import {
  useCategories,
  useCreateProduct,
  useCreateVariant,
  useDeleteProduct,
  useDeleteVariant,
  useDuplicateProduct,
  useProduct,
  useSetImages,
  useUpdateProduct,
  useUpdateVariant,
} from "~/api/queries/admin/catalog";
import { errorMessage } from "~/api/queries/admin/common";
import { Can } from "~/components/admin/Guard";
import { ImageManager, type ImageItem } from "~/components/admin/ImageManager";
import { RichText } from "~/components/admin/RichText";
import {
  Badge,
  Button,
  Checkbox,
  ConfirmButton,
  DataTable,
  ErrorNote,
  Field,
  Input,
  Loading,
  Modal,
  MoneyInput,
  PageHeader,
  Panel,
  Select,
  Textarea,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { usePermissions } from "~/lib/admin/permissions";
import { formatRupiah } from "~/lib/formatRupiah";

interface FormState {
  name: string;
  slug: string;
  short_description: string;
  description: string;
  brand: string;
  category_id: string;
  pet_type: "dog" | "cat" | "both";
  tags: string;
  seo_title: string;
  meta_description: string;
  is_active: boolean;
}

const blankVariant = (): VariantCreate => ({
  sku: "",
  name: "Default",
  price: 0,
  compare_at_price: null,
  cost_price: null,
  weight_grams: 100,
  stock: 0,
  low_stock_threshold: 5,
});

function formOf(p?: ProductRead): FormState {
  return {
    name: p?.name ?? "",
    slug: p?.slug ?? "",
    short_description: p?.short_description ?? "",
    description: p?.description ?? "",
    brand: p?.brand ?? "",
    category_id: p?.category_id ?? "",
    pet_type: p?.pet_type ?? "both",
    tags: p?.tags.join(", ") ?? "",
    seo_title: p?.seo_title ?? "",
    meta_description: p?.meta_description ?? "",
    is_active: p?.is_active ?? false,
  };
}

function payload(f: FormState) {
  return {
    name: f.name,
    slug: f.slug || null,
    short_description: f.short_description,
    description: f.description,
    brand: f.brand || null,
    pet_type: f.pet_type,
    tags: f.tags
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean),
    seo_title: f.seo_title || null,
    meta_description: f.meta_description || null,
    is_active: f.is_active,
  };
}

/** A1 product editor: /admin/products/new and /admin/products/:productId. */
export default function ProductEdit() {
  const { productId } = useParams();
  const isNew = productId === undefined;
  return (
    <Can section="products" action={isNew ? "create" : "view"} page>
      {isNew ? <Editor key="new" /> : <Loader id={productId} />}
    </Can>
  );
}

function Loader({ id }: { id: string }) {
  const product = useProduct(id);
  if (product.isPending) return <Loading />;
  if (product.isError) return <ErrorNote text={errorMessage(product.error)} />;
  return <Editor key={product.data.updated_at} product={product.data} />;
}

function Editor({ product }: { product?: ProductRead }) {
  const navigate = useNavigate();
  const { can } = usePermissions();
  const categories = useCategories();
  const create = useCreateProduct();
  const update = useUpdateProduct(product?.id ?? "");
  const setImages = useSetImages(product?.id ?? "");
  const del = useDeleteProduct();
  const dup = useDuplicateProduct();

  const editable = product ? can("products", "update") : can("products", "create");
  const [form, setForm] = useState<FormState>(() => formOf(product));
  const [newVariants, setNewVariants] = useState<VariantCreate[]>(() => [blankVariant()]);
  const [images, setImgs] = useState<ImageItem[]>(() =>
    (product?.images ?? []).map((i) => ({
      media_id: i.media_id,
      alt: i.alt,
      src: i.src,
      urls: i.urls,
    })),
  );
  const set = <K extends keyof FormState>(k: K, v: FormState[K]) =>
    setForm((f) => ({ ...f, [k]: v }));
  const imagesDirty =
    JSON.stringify(images.map((i) => [i.media_id, i.alt])) !==
    JSON.stringify((product?.images ?? []).map((i) => [i.media_id, i.alt]));

  const save = async () => {
    const body = payload(form);
    if (!product) {
      const created = await create.mutateAsync({
        ...body,
        category_id: form.category_id || null,
        variants: newVariants,
      });
      if (images.length) {
        await api.adminProducts.adminProductsSetImages(
          { productId: created.id },
          { images: images.map((i) => ({ media_id: i.media_id, alt: i.alt })) },
        );
      }
      void navigate(`/admin/products/${created.id}`, { replace: true });
      return;
    }
    await update.mutateAsync({
      ...body,
      ...(form.category_id ? { category_id: form.category_id } : { clear_category: true }),
    });
    if (imagesDirty)
      await setImages.mutateAsync(images.map((i) => ({ media_id: i.media_id, alt: i.alt })));
  };

  return (
    <>
      <PageHeader
        title={product ? product.name : "Produk baru"}
        back={{ to: "/admin/products", label: "Produk" }}
        lead={
          product ? (
            <>
              Slug: <code>{product.slug}</code>
            </>
          ) : (
            "Produk baru disimpan sebagai draf kecuali Anda mengaktifkannya."
          )
        }
        actions={
          product ? (
            <>
              <Can section="products" action="create">
                <Button
                  busy={dup.isPending}
                  onClick={() =>
                    dup.mutate(product.id, {
                      onSuccess: (c) => void navigate(`/admin/products/${c.id}`),
                    })
                  }
                >
                  Duplikat
                </Button>
              </Can>
              <Can section="products" action="delete">
                <ConfirmButton
                  label={ta.delete}
                  title={`Hapus ${product.name}?`}
                  body="Produk disembunyikan dari toko dan admin. Pesanan lama tetap menyimpan datanya."
                  confirmLabel={ta.delete}
                  onConfirm={() =>
                    del.mutateAsync(product.id).then(() => navigate("/admin/products"))
                  }
                />
              </Can>
            </>
          ) : null
        }
      />
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="space-y-6">
          <Panel title="Informasi produk">
            <Field label={ta.name}>
              {(id) => (
                <Input
                  id={id}
                  value={form.name}
                  maxLength={160}
                  disabled={!editable}
                  onChange={(e) => set("name", e.target.value)}
                />
              )}
            </Field>
            <Field label={ta.slug} hint={ta.slugHint}>
              {(id) => (
                <Input
                  id={id}
                  value={form.slug}
                  disabled={!editable}
                  onChange={(e) => set("slug", e.target.value.toLowerCase())}
                />
              )}
            </Field>
            <Field label="Deskripsi singkat">
              {(id) => (
                <Textarea
                  id={id}
                  value={form.short_description}
                  maxLength={300}
                  disabled={!editable}
                  onChange={(e) => set("short_description", e.target.value)}
                />
              )}
            </Field>
            <Field label={ta.description}>
              {(id) => (
                <RichText
                  id={id}
                  value={form.description}
                  onChange={(v) => set("description", v)}
                />
              )}
            </Field>
          </Panel>

          <Panel
            title="Gambar"
            actions={
              <span className="text-xs text-zinc-500">
                Seret untuk mengurutkan. Gambar pertama jadi sampul.
              </span>
            }
          >
            <ImageManager
              items={images}
              onChange={setImgs}
              purpose="product"
              disabled={!editable}
            />
          </Panel>

          {product ? (
            <VariantsPanel product={product} editable={can("products", "update")} />
          ) : (
            <NewVariants rows={newVariants} onChange={setNewVariants} />
          )}
        </div>

        <div className="space-y-6">
          <Panel title="Status & kategori">
            <div className="mb-4">
              <Checkbox
                label="Aktif (tampil di toko)"
                checked={form.is_active}
                disabled={!editable}
                onChange={(v) => set("is_active", v)}
              />
            </div>
            <Field label="Kategori">
              {(id) => (
                <Select
                  id={id}
                  value={form.category_id}
                  disabled={!editable}
                  onChange={(e) => set("category_id", e.target.value)}
                >
                  <option value="">Tanpa kategori</option>
                  {categories.data?.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.parent_id ? "— " : ""}
                      {c.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field label="Untuk hewan">
              {(id) => (
                <Select
                  id={id}
                  value={form.pet_type}
                  disabled={!editable}
                  onChange={(e) => set("pet_type", e.target.value as FormState["pet_type"])}
                >
                  <option value="dog">Anjing</option>
                  <option value="cat">Kucing</option>
                  <option value="both">Anjing & Kucing</option>
                </Select>
              )}
            </Field>
            <Field label="Merek">
              {(id) => (
                <Input
                  id={id}
                  value={form.brand}
                  disabled={!editable}
                  onChange={(e) => set("brand", e.target.value)}
                />
              )}
            </Field>
            <Field label="Tag" hint="Pisahkan dengan koma, contoh: treats, ayam">
              {(id) => (
                <Input
                  id={id}
                  value={form.tags}
                  disabled={!editable}
                  onChange={(e) => set("tags", e.target.value)}
                />
              )}
            </Field>
          </Panel>
          <Panel title="SEO">
            <Field label={ta.seoTitle} hint={`${form.seo_title.length}/70`}>
              {(id) => (
                <Input
                  id={id}
                  value={form.seo_title}
                  maxLength={70}
                  disabled={!editable}
                  onChange={(e) => set("seo_title", e.target.value)}
                />
              )}
            </Field>
            <Field label={ta.metaDescription} hint={`${form.meta_description.length}/160`}>
              {(id) => (
                <Textarea
                  id={id}
                  value={form.meta_description}
                  maxLength={160}
                  disabled={!editable}
                  onChange={(e) => set("meta_description", e.target.value)}
                />
              )}
            </Field>
          </Panel>
          {editable ? (
            <Button
              variant="primary"
              className="w-full"
              busy={create.isPending || update.isPending || setImages.isPending}
              disabled={!form.name.trim()}
              onClick={() => void save().catch(() => undefined)}
            >
              {product ? ta.save : "Buat produk"}
            </Button>
          ) : null}
        </div>
      </div>
    </>
  );
}

// ---------------------------------------------------------------- variants

function VariantFields({
  value,
  onChange,
  withStock,
}: {
  value: VariantCreate;
  onChange: (v: VariantCreate) => void;
  withStock: boolean;
}) {
  const set = <K extends keyof VariantCreate>(k: K, v: VariantCreate[K]) =>
    onChange({ ...value, [k]: v });
  return (
    <div className="grid gap-x-4 sm:grid-cols-2">
      <Field label="SKU">
        {(id) => (
          <Input
            id={id}
            value={value.sku}
            onChange={(e) => set("sku", e.target.value.toUpperCase())}
          />
        )}
      </Field>
      <Field label="Nama varian" hint="Ukuran dan/atau rasa, contoh: 200 g · Ayam">
        {(id) => (
          <Input id={id} value={value.name ?? ""} onChange={(e) => set("name", e.target.value)} />
        )}
      </Field>
      <Field label="Harga">
        {(id) => <MoneyInput id={id} value={value.price} onChange={(v) => set("price", v ?? 0)} />}
      </Field>
      <Field label="Harga coret" hint="Lebih tinggi dari harga, untuk label Sale">
        {(id) => (
          <MoneyInput
            id={id}
            allowEmpty
            value={value.compare_at_price ?? null}
            onChange={(v) => set("compare_at_price", v)}
          />
        )}
      </Field>
      <Field label="Harga modal" hint="Hanya terlihat di admin">
        {(id) => (
          <MoneyInput
            id={id}
            allowEmpty
            value={value.cost_price ?? null}
            onChange={(v) => set("cost_price", v)}
          />
        )}
      </Field>
      <Field label="Berat (gram)">
        {(id) => (
          <Input
            id={id}
            type="number"
            min={1}
            value={value.weight_grams}
            onChange={(e) => set("weight_grams", Number(e.target.value))}
          />
        )}
      </Field>
      {withStock ? (
        <Field label="Stok awal">
          {(id) => (
            <Input
              id={id}
              type="number"
              min={0}
              value={value.stock ?? 0}
              onChange={(e) => set("stock", Number(e.target.value))}
            />
          )}
        </Field>
      ) : null}
      <Field label="Batas stok rendah">
        {(id) => (
          <Input
            id={id}
            type="number"
            min={0}
            value={value.low_stock_threshold ?? 5}
            onChange={(e) => set("low_stock_threshold", Number(e.target.value))}
          />
        )}
      </Field>
    </div>
  );
}

function NewVariants({
  rows,
  onChange,
}: {
  rows: VariantCreate[];
  onChange: (r: VariantCreate[]) => void;
}) {
  return (
    <Panel
      title="Varian"
      actions={
        <Button size="sm" onClick={() => onChange([...rows, blankVariant()])}>
          Tambah varian
        </Button>
      }
    >
      {rows.map((v, i) => (
        <div key={i} className="mb-4 rounded-md border border-zinc-200 p-3 last:mb-0">
          <div className="mb-2 flex items-center justify-between">
            <p className="text-sm font-medium">Varian {i + 1}</p>
            {rows.length > 1 ? (
              <Button
                size="sm"
                variant="ghost"
                onClick={() => onChange(rows.filter((_, j) => j !== i))}
              >
                {ta.delete}
              </Button>
            ) : null}
          </div>
          <VariantFields
            value={v}
            withStock
            onChange={(nv) => onChange(rows.map((x, j) => (j === i ? nv : x)))}
          />
        </div>
      ))}
    </Panel>
  );
}

function VariantsPanel({ product, editable }: { product: ProductRead; editable: boolean }) {
  const add = useCreateVariant(product.id);
  const update = useUpdateVariant();
  const del = useDeleteVariant();
  const [editing, setEditing] = useState<{ id: string | null; value: VariantCreate } | null>(null);

  const open = (v?: VariantRead) =>
    setEditing({
      id: v?.id ?? null,
      value: v
        ? {
            sku: v.sku,
            name: v.name,
            price: v.price,
            compare_at_price: v.compare_at_price,
            cost_price: v.cost_price,
            weight_grams: v.weight_grams,
            low_stock_threshold: v.low_stock_threshold,
            stock: 0,
          }
        : blankVariant(),
    });

  const save = async () => {
    if (!editing) return;
    if (editing.id === null) {
      await add.mutateAsync(editing.value);
    } else {
      const v = editing.value;
      const body: VariantUpdate = {
        sku: v.sku,
        name: v.name,
        price: v.price,
        weight_grams: v.weight_grams,
        low_stock_threshold: v.low_stock_threshold,
        cost_price: v.cost_price,
        ...(v.compare_at_price == null
          ? { clear_compare_at_price: true }
          : { compare_at_price: v.compare_at_price }),
      };
      await update.mutateAsync({ id: editing.id, body });
    }
    setEditing(null);
  };

  return (
    <Panel
      title="Varian"
      actions={
        editable ? (
          <Button size="sm" onClick={() => open()}>
            Tambah varian
          </Button>
        ) : null
      }
    >
      <DataTable
        rows={product.variants}
        rowKey={(v) => v.id}
        columns={[
          { key: "sku", header: "SKU", cell: (v) => <code className="text-xs">{v.sku}</code> },
          { key: "name", header: "Varian", cell: (v) => v.name },
          {
            key: "price",
            header: "Harga",
            align: "right",
            cell: (v) => (
              <>
                {formatRupiah(v.price)}
                {v.compare_at_price ? (
                  <span className="ml-1 text-xs text-zinc-400 line-through">
                    {formatRupiah(v.compare_at_price)}
                  </span>
                ) : null}
              </>
            ),
          },
          {
            key: "stock",
            header: "Stok",
            align: "right",
            cell: (v) => (
              <span className={v.is_low_stock ? "font-medium text-red-700" : ""}>{v.stock}</span>
            ),
          },
          { key: "weight", header: "Berat", align: "right", cell: (v) => `${v.weight_grams} g` },
          {
            key: "active",
            header: ta.status,
            cell: (v) =>
              v.is_active ? <Badge tone="green">Aktif</Badge> : <Badge>Nonaktif</Badge>,
          },
          {
            key: "act",
            header: "",
            cell: (v) =>
              editable ? (
                <div className="flex justify-end gap-1">
                  <Button size="sm" onClick={() => open(v)}>
                    {ta.edit}
                  </Button>
                  <Button
                    size="sm"
                    onClick={() => update.mutate({ id: v.id, body: { is_active: !v.is_active } })}
                  >
                    {v.is_active ? "Nonaktifkan" : "Aktifkan"}
                  </Button>
                  <ConfirmButton
                    size="sm"
                    label={ta.delete}
                    title={`Hapus varian ${v.sku}?`}
                    body={ta.confirmDeleteBody}
                    confirmLabel={ta.delete}
                    onConfirm={() => del.mutateAsync(v.id)}
                  />
                </div>
              ) : null,
          },
        ]}
      />
      <p className="mt-3 text-xs text-zinc-500">
        Stok diubah di halaman Stok, supaya setiap perubahan tercatat (R4).
      </p>
      <Modal
        open={editing !== null}
        onOpenChange={(o) => !o && setEditing(null)}
        title={editing?.id ? "Ubah varian" : "Varian baru"}
        wide
        footer={
          <>
            <Button onClick={() => setEditing(null)}>{ta.cancel}</Button>
            <Button
              variant="primary"
              busy={add.isPending || update.isPending}
              onClick={() => void save().catch(() => undefined)}
            >
              {ta.save}
            </Button>
          </>
        }
      >
        {editing ? (
          <VariantFields
            value={editing.value}
            withStock={editing.id === null}
            onChange={(value) => setEditing({ ...editing, value })}
          />
        ) : null}
      </Modal>
    </Panel>
  );
}
