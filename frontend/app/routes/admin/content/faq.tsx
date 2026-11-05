import { useState } from "react";

import type { FaqIn, FaqRead } from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import { useDeleteFaq, useFaqs, useSaveFaq } from "~/api/queries/admin/content";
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
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { faqApi, validateFaq } from "~/lib/admin/formRules";
import { usePermissions } from "~/lib/admin/permissions";
import { useFormErrors } from "~/lib/useFormErrors";

const blank: FaqIn = { question: "", answer: "", group: "Umum", position: 0, is_active: true };

/** A11 FAQ. */
export default function Faq() {
  return (
    <Can section="content" page>
      <FaqList />
    </Can>
  );
}

function FaqList() {
  const { can } = usePermissions();
  const list = useFaqs();
  const save = useSaveFaq();
  const del = useDeleteFaq();
  const [editing, setEditing] = useState<{ id: string | null; f: FaqIn } | null>(null);
  const errors = useFormErrors(editing ? validateFaq(editing.f) : {}, editing, faqApi);
  const open = (x?: FaqRead) =>
    setEditing({
      id: x?.id ?? null,
      f: x
        ? {
            question: x.question,
            answer: x.answer,
            group: x.group,
            position: x.position,
            is_active: x.is_active,
          }
        : blank,
    });
  const set = <K extends keyof FaqIn>(k: K, v: FaqIn[K]) =>
    editing && setEditing({ ...editing, f: { ...editing.f, [k]: v } });
  return (
    <>
      <PageHeader
        title="FAQ"
        lead="Pertanyaan yang sering diajukan, dikelompokkan per topik."
        actions={
          can("content", "create") ? (
            <Button variant="primary" onClick={() => open()}>
              Tambah FAQ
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
            rowKey={(x) => x.id}
            empty="Belum ada FAQ."
            columns={[
              { key: "g", header: "Grup", cell: (x) => x.group },
              {
                key: "q",
                header: "Pertanyaan",
                cell: (x) => <span className="font-medium">{x.question}</span>,
              },
              { key: "p", header: ta.position, align: "right", cell: (x) => x.position },
              {
                key: "s",
                header: ta.status,
                cell: (x) =>
                  x.is_active ? <Badge tone="green">Aktif</Badge> : <Badge>Nonaktif</Badge>,
              },
              {
                key: "a",
                header: "",
                cell: (x) => (
                  <div className="flex justify-end gap-1">
                    {can("content", "update") ? (
                      <Button size="sm" onClick={() => open(x)}>
                        {ta.edit}
                      </Button>
                    ) : null}
                    {can("content", "delete") ? (
                      <ConfirmButton
                        size="sm"
                        label={ta.delete}
                        title="Hapus FAQ ini?"
                        body={x.question}
                        confirmLabel={ta.delete}
                        onConfirm={() => del.mutateAsync(x.id)}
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
        title={editing?.id ? "Ubah FAQ" : "FAQ baru"}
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
            <Field label="Pertanyaan" required error={errors.of("question")}>
              {(id) => (
                <Input
                  id={id}
                  value={editing.f.question}
                  onChange={(e) => set("question", e.target.value)}
                />
              )}
            </Field>
            <Field label="Jawaban" required error={errors.of("answer")}>
              {(id) => (
                <RichText id={id} value={editing.f.answer} onChange={(v) => set("answer", v)} />
              )}
            </Field>
            <div className="grid gap-x-4 sm:grid-cols-3">
              <Field label="Grup" required error={errors.of("group")}>
                {(id) => (
                  <Input
                    id={id}
                    value={editing.f.group ?? ""}
                    onChange={(e) => set("group", e.target.value)}
                  />
                )}
              </Field>
              <Field label={ta.position} error={errors.of("position")}>
                {(id) => (
                  <Input
                    id={id}
                    type="number"
                    value={editing.f.position ?? 0}
                    onChange={(e) => set("position", Number(e.target.value))}
                  />
                )}
              </Field>
              <div className="mb-4 flex items-end">
                <Checkbox
                  label="Aktif"
                  checked={!!editing.f.is_active}
                  onChange={(v) => set("is_active", v)}
                />
              </div>
            </div>
          </>
        ) : null}
      </Modal>
    </>
  );
}
