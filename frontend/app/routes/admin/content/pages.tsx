import { useState } from "react";

import type { PageIn, PageRead } from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import { useDeletePage, usePages, useSavePage } from "~/api/queries/admin/content";
import { Can } from "~/components/admin/Guard";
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
  PageHeader,
  Panel,
  Textarea,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { fmtDateTime } from "~/lib/admin/format";
import { pageApi, validatePage } from "~/lib/admin/formRules";
import { usePermissions } from "~/lib/admin/permissions";
import { useFormErrors } from "~/lib/useFormErrors";

const blank: PageIn = {
  slug: "",
  title: "",
  body: "",
  seo_title: null,
  meta_description: null,
  is_published: false,
};

/** A11 Static pages: Tentang Kami, Pengiriman & Retur, Syarat, Privasi… */
export default function Pages() {
  return (
    <Can section="content" page>
      <PageList />
    </Can>
  );
}

function PageList() {
  const { can } = usePermissions();
  const list = usePages();
  const save = useSavePage();
  const del = useDeletePage();
  const [editing, setEditing] = useState<{ id: string | null; f: PageIn } | null>(null);
  const errors = useFormErrors(editing ? validatePage(editing.f) : {}, editing, pageApi);
  const open = (p?: PageRead) =>
    setEditing({
      id: p?.id ?? null,
      f: p
        ? {
            slug: p.slug,
            title: p.title,
            body: p.body,
            seo_title: p.seo_title,
            meta_description: p.meta_description,
            is_published: p.is_published,
          }
        : blank,
    });
  const set = <K extends keyof PageIn>(k: K, v: PageIn[K]) =>
    editing && setEditing({ ...editing, f: { ...editing.f, [k]: v } });
  return (
    <>
      <PageHeader
        title="Halaman"
        lead="Halaman statis seperti Tentang Kami dan Pengiriman & Retur."
        actions={
          can("content", "create") ? (
            <Button variant="primary" onClick={() => open()}>
              Tambah halaman
            </Button>
          ) : null
        }
      />
      <Panel>
        {list.isPending ? (
          <Loading />
        ) : list.isError ? (
          <ErrorNote text={errorMessage(list.error)} />
        ) : (
          <DataTable
            rows={list.data}
            rowKey={(p) => p.id}
            empty="Belum ada halaman."
            columns={[
              {
                key: "t",
                header: "Judul",
                cell: (p) => (
                  <div>
                    <p className="font-medium">{p.title}</p>
                    <p className="text-xs text-zinc-500">/{p.slug}</p>
                  </div>
                ),
              },
              { key: "u", header: ta.updatedAt, cell: (p) => fmtDateTime(p.updated_at) },
              {
                key: "s",
                header: ta.status,
                cell: (p) =>
                  p.is_published ? <Badge tone="green">Terbit</Badge> : <Badge>Draf</Badge>,
              },
              {
                key: "a",
                header: "",
                cell: (p) => (
                  <div className="flex justify-end gap-1">
                    {can("content", "update") ? (
                      <Button size="sm" onClick={() => open(p)}>
                        {ta.edit}
                      </Button>
                    ) : null}
                    {can("content", "delete") ? (
                      <ConfirmButton
                        size="sm"
                        label={ta.delete}
                        title={`Hapus ${p.title}?`}
                        body={ta.confirmDeleteBody}
                        confirmLabel={ta.delete}
                        onConfirm={() => del.mutateAsync(p.id)}
                      />
                    ) : null}
                  </div>
                ),
              },
            ]}
          />
        )}
      </Panel>
      <Modal
        open={editing !== null}
        onOpenChange={(o) => !o && setEditing(null)}
        title={editing?.id ? "Ubah halaman" : "Halaman baru"}
        wide
        footer={
          <>
            <Button onClick={() => setEditing(null)}>{ta.cancel}</Button>
            <Button
              variant="primary"
              busy={save.isPending}
              onClick={() =>
                void errors.submit(async () => {
                  if (!editing) return;
                  await save.mutateAsync({ id: editing.id, body: editing.f });
                  setEditing(null);
                })
              }
            >
              {ta.save}
            </Button>
          </>
        }
      >
        {editing ? (
          <>
            <div className="grid gap-x-4 sm:grid-cols-2">
              <Field label="Judul" required error={errors.of("title")}>
                {(id) => (
                  <Input
                    id={id}
                    value={editing.f.title}
                    onChange={(e) => set("title", e.target.value)}
                  />
                )}
              </Field>
              <Field
                label="Slug (URL)"
                hint="Contoh: tentang-kami"
                required
                error={errors.of("slug")}
              >
                {(id) => (
                  <Input
                    id={id}
                    value={editing.f.slug}
                    onChange={(e) => set("slug", e.target.value.toLowerCase())}
                  />
                )}
              </Field>
            </div>
            <Field label="Isi" error={errors.of("body")}>
              {(id) => (
                <RichText id={id} value={editing.f.body ?? ""} onChange={(v) => set("body", v)} />
              )}
            </Field>
            <div className="grid gap-x-4 sm:grid-cols-2">
              <Field label={ta.seoTitle} error={errors.of("seo_title")}>
                {(id) => (
                  <Input
                    id={id}
                    maxLength={70}
                    value={editing.f.seo_title ?? ""}
                    onChange={(e) => set("seo_title", e.target.value || null)}
                  />
                )}
              </Field>
              <Field label={ta.metaDescription} error={errors.of("meta_description")}>
                {(id) => (
                  <Textarea
                    id={id}
                    maxLength={160}
                    value={editing.f.meta_description ?? ""}
                    onChange={(e) => set("meta_description", e.target.value || null)}
                  />
                )}
              </Field>
            </div>
            <Checkbox
              label="Terbitkan"
              checked={!!editing.f.is_published}
              onChange={(v) => set("is_published", v)}
            />
          </>
        ) : null}
      </Modal>
    </>
  );
}
