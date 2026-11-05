import { useState } from "react";

import type { CategoryCreate, CategoryRead } from "~/api/generated/api";
import {
  useCategories,
  useCreateCategory,
  useDeleteCategory,
  useUpdateCategory,
} from "~/api/queries/admin/catalog";
import { errorMessage } from "~/api/queries/admin/common";
import { Can } from "~/components/admin/Guard";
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
  PageHeader,
  Panel,
  Select,
  Textarea,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { categoryApi, validateCategory } from "~/lib/admin/formRules";
import { useFormErrors } from "~/lib/useFormErrors";
import { usePermissions } from "~/lib/admin/permissions";

type Form = Required<Pick<CategoryCreate, "name" | "position" | "is_active">> & {
  slug: string;
  parent_id: string;
  pet_type: string;
  description: string;
  seo_title: string;
  meta_description: string;
};

const blank: Form = {
  name: "",
  slug: "",
  parent_id: "",
  pet_type: "",
  position: 0,
  description: "",
  is_active: true,
  seo_title: "",
  meta_description: "",
};

/** A2 Categories: two levels at most (R3). */
export default function Categories() {
  return (
    <Can section="categories" page>
      <CategoryList />
    </Can>
  );
}

function CategoryList() {
  const { can } = usePermissions();
  const list = useCategories();
  const create = useCreateCategory();
  const update = useUpdateCategory();
  const del = useDeleteCategory();
  const [editing, setEditing] = useState<{ id: string | null; form: Form } | null>(null);
  const errors = useFormErrors(editing ? validateCategory(editing.form) : {}, editing, categoryApi);

  if (list.isPending) return <Loading />;
  if (list.isError) return <ErrorNote text={errorMessage(list.error)} />;

  const roots = list.data.filter((c) => !c.parent_id);
  const ordered: CategoryRead[] = roots.flatMap((r) => [
    r,
    ...list.data.filter((c) => c.parent_id === r.id),
  ]);

  const open = (c?: CategoryRead) =>
    setEditing({
      id: c?.id ?? null,
      form: c
        ? {
            name: c.name,
            slug: c.slug,
            parent_id: c.parent_id ?? "",
            pet_type: c.pet_type ?? "",
            position: c.position,
            description: c.description,
            is_active: c.is_active,
            seo_title: c.seo_title ?? "",
            meta_description: c.meta_description ?? "",
          }
        : blank,
    });

  const save = async () => {
    if (!editing) return;
    const f = editing.form;
    const body = {
      name: f.name,
      slug: f.slug || null,
      parent_id: f.parent_id || null,
      pet_type: (f.pet_type || null) as CategoryCreate["pet_type"],
      position: f.position,
      description: f.description,
      is_active: f.is_active,
      seo_title: f.seo_title || null,
      meta_description: f.meta_description || null,
    };
    if (editing.id) await update.mutateAsync({ id: editing.id, body });
    else await create.mutateAsync(body);
    setEditing(null);
  };

  const set = <K extends keyof Form>(k: K, v: Form[K]) =>
    editing && setEditing({ ...editing, form: { ...editing.form, [k]: v } });

  return (
    <>
      <PageHeader
        title="Kategori"
        lead="Maksimal dua tingkat, contoh Makanan → Treats."
        actions={
          can("categories", "create") ? (
            <Button variant="primary" onClick={() => open()}>
              Tambah kategori
            </Button>
          ) : null
        }
      />
      <Panel>
        <DataTable
          rows={ordered}
          rowKey={(c) => c.id}
          empty="Belum ada kategori."
          columns={[
            {
              key: "name",
              header: ta.name,
              cell: (c) => (
                <span className={c.parent_id ? "pl-6 text-zinc-700" : "font-medium"}>
                  {c.parent_id ? "↳ " : ""}
                  {c.name}
                </span>
              ),
            },
            { key: "slug", header: "Slug", cell: (c) => <code className="text-xs">{c.slug}</code> },
            {
              key: "pet",
              header: "Hewan",
              cell: (c) => (c.pet_type ? ta.petTypes[c.pet_type] : "–"),
            },
            { key: "count", header: "Produk", align: "right", cell: (c) => c.product_count },
            { key: "pos", header: ta.position, align: "right", cell: (c) => c.position },
            {
              key: "st",
              header: ta.status,
              cell: (c) =>
                c.is_active ? <Badge tone="green">Aktif</Badge> : <Badge>Nonaktif</Badge>,
            },
            {
              key: "act",
              header: "",
              cell: (c) => (
                <div className="flex justify-end gap-1">
                  {can("categories", "update") ? (
                    <Button size="sm" onClick={() => open(c)}>
                      {ta.edit}
                    </Button>
                  ) : null}
                  {can("categories", "delete") ? (
                    <ConfirmButton
                      size="sm"
                      label={ta.delete}
                      title={`Hapus ${c.name}?`}
                      body="Kategori yang masih punya produk atau sub-kategori tidak bisa dihapus."
                      confirmLabel={ta.delete}
                      onConfirm={() => del.mutateAsync(c.id)}
                    />
                  ) : null}
                </div>
              ),
            },
          ]}
        />
      </Panel>
      <Modal
        open={editing !== null}
        onOpenChange={(o) => !o && setEditing(null)}
        title={editing?.id ? "Ubah kategori" : "Kategori baru"}
        wide
        footer={
          <>
            <Button onClick={() => setEditing(null)}>{ta.cancel}</Button>
            <Button
              variant="primary"
              busy={create.isPending || update.isPending}
              onClick={() => void errors.submit(save)}
            >
              {ta.save}
            </Button>
          </>
        }
      >
        {editing ? (
          <div className="grid gap-x-4 sm:grid-cols-2">
            <Field label={ta.name} required error={errors.of("name")}>
              {(id) => (
                <Input
                  id={id}
                  value={editing.form.name}
                  onChange={(e) => set("name", e.target.value)}
                />
              )}
            </Field>
            <Field label={ta.slug} hint={ta.slugHint} error={errors.of("slug")}>
              {(id) => (
                <Input
                  id={id}
                  value={editing.form.slug}
                  onChange={(e) => set("slug", e.target.value.toLowerCase())}
                />
              )}
            </Field>
            <Field label="Induk" error={errors.of("parent_id")}>
              {(id) => (
                <Select
                  id={id}
                  value={editing.form.parent_id}
                  onChange={(e) => set("parent_id", e.target.value)}
                >
                  <option value="">Tidak ada (tingkat atas)</option>
                  {roots
                    .filter((r) => r.id !== editing.id)
                    .map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.name}
                      </option>
                    ))}
                </Select>
              )}
            </Field>
            <Field label="Untuk hewan" error={errors.of("pet_type")}>
              {(id) => (
                <Select
                  id={id}
                  value={editing.form.pet_type}
                  onChange={(e) => set("pet_type", e.target.value)}
                >
                  <option value="">Semua</option>
                  <option value="dog">Anjing</option>
                  <option value="cat">Kucing</option>
                  <option value="both">Anjing & Kucing</option>
                </Select>
              )}
            </Field>
            <Field label={ta.position} error={errors.of("position")}>
              {(id) => (
                <Input
                  id={id}
                  type="number"
                  value={editing.form.position}
                  onChange={(e) => set("position", Number(e.target.value))}
                />
              )}
            </Field>
            <div className="mb-4 flex items-end">
              <Checkbox
                label="Aktif"
                checked={editing.form.is_active}
                onChange={(v) => set("is_active", v)}
              />
            </div>
            <Field label={ta.seoTitle} className="sm:col-span-2" error={errors.of("seo_title")}>
              {(id) => (
                <Input
                  id={id}
                  maxLength={70}
                  value={editing.form.seo_title}
                  onChange={(e) => set("seo_title", e.target.value)}
                />
              )}
            </Field>
            <Field
              label={ta.metaDescription}
              className="sm:col-span-2"
              error={errors.of("meta_description")}
            >
              {(id) => (
                <Textarea
                  id={id}
                  maxLength={160}
                  value={editing.form.meta_description}
                  onChange={(e) => set("meta_description", e.target.value)}
                />
              )}
            </Field>
          </div>
        ) : null}
      </Modal>
    </>
  );
}
