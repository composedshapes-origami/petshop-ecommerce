import { useState } from "react";
import { Link } from "react-router";

import type { RoleRead } from "~/api/generated/api";
import {
  useCreateRole,
  useDeleteRole,
  usePermissionList,
  useRoles,
  useUpdateRole,
} from "~/api/queries/admin/access";
import { errorMessage } from "~/api/queries/admin/common";
import { Can } from "~/components/admin/Guard";
import {
  Badge,
  Button,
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
import { roleApi, validateRole } from "~/lib/admin/formRules";
import { useFormErrors } from "~/lib/useFormErrors";

/** A14 Roles (SUPERADMIN only). */
export default function Roles() {
  return (
    <Can superOnly page>
      <RoleList />
    </Can>
  );
}

function RoleList() {
  const roles = useRoles();
  const perms = usePermissionList();
  const create = useCreateRole();
  const update = useUpdateRole();
  const del = useDeleteRole();
  const [editing, setEditing] = useState<{
    id: string | null;
    name: string;
    description: string;
  } | null>(null);
  const errors = useFormErrors(editing ? validateRole(editing) : {}, editing, roleApi);
  const submit = async () => {
    if (!editing) return;
    const body = { name: editing.name, description: editing.description };
    if (editing.id) await update.mutateAsync({ id: editing.id, body });
    else await create.mutateAsync(body);
    setEditing(null);
  };
  return (
    <>
      <PageHeader
        title="Peran & Izin"
        lead="Buat peran (misalnya Gudang, CS, Keuangan), lalu atur menu dan aksi yang boleh dipakai tiap peran."
        actions={
          <Button
            variant="primary"
            onClick={() => setEditing({ id: null, name: "", description: "" })}
          >
            Tambah peran
          </Button>
        }
      />
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <Panel title="Peran">
          {roles.isPending ? (
            <Loading />
          ) : roles.isError ? (
            <ErrorNote text={errorMessage(roles.error)} />
          ) : (
            <DataTable
              rows={roles.data}
              rowKey={(r) => r.id}
              columns={[
                {
                  key: "n",
                  header: ta.name,
                  cell: (r: RoleRead) => (
                    <div>
                      <p className="font-medium">
                        {r.name} {r.is_system ? <Badge tone="blue">Sistem</Badge> : null}
                      </p>
                      {r.description ? (
                        <p className="text-xs text-zinc-500">{r.description}</p>
                      ) : null}
                    </div>
                  ),
                },
                { key: "u", header: "Staf", align: "right", cell: (r) => r.user_count },
                {
                  key: "a",
                  header: "",
                  cell: (r) => (
                    <div className="flex justify-end gap-1">
                      <Link
                        to={`/admin/roles/${r.id}/access`}
                        className="rounded-md border border-zinc-300 px-2.5 py-1 text-xs font-medium hover:bg-zinc-100"
                      >
                        Atur izin
                      </Link>
                      {!r.is_system ? (
                        <>
                          <Button
                            size="sm"
                            onClick={() =>
                              setEditing({ id: r.id, name: r.name, description: r.description })
                            }
                          >
                            {ta.edit}
                          </Button>
                          <ConfirmButton
                            size="sm"
                            label={ta.delete}
                            title={`Hapus peran ${r.name}?`}
                            body="Peran yang masih dipakai staf tidak bisa dihapus."
                            confirmLabel={ta.delete}
                            onConfirm={() => del.mutateAsync(r.id)}
                          />
                        </>
                      ) : null}
                    </div>
                  ),
                },
              ]}
            />
          )}
        </Panel>
        <Panel title="Izin (aksi)">
          <p className="mb-3 text-xs text-zinc-500">
            Enam aksi tetap. Menambah aksi baru butuh perubahan kode.
          </p>
          {perms.data ? (
            <ol className="space-y-1 text-sm">
              {perms.data.map((p) => (
                <li key={p.code}>
                  <strong>{p.label}</strong> <code className="text-xs text-zinc-500">{p.code}</code>
                </li>
              ))}
            </ol>
          ) : (
            <Loading />
          )}
        </Panel>
      </div>
      <Modal
        open={editing !== null}
        onOpenChange={(o) => !o && setEditing(null)}
        title={editing?.id ? "Ubah peran" : "Peran baru"}
        footer={
          <>
            <Button onClick={() => setEditing(null)}>{ta.cancel}</Button>
            <Button
              variant="primary"
              busy={create.isPending || update.isPending}
              onClick={() => void errors.submit(submit)}
            >
              {ta.save}
            </Button>
          </>
        }
      >
        {editing ? (
          <>
            <Field label={ta.name} required error={errors.of("name")}>
              {(id) => (
                <Input
                  id={id}
                  value={editing.name}
                  onChange={(e) => setEditing({ ...editing, name: e.target.value })}
                />
              )}
            </Field>
            <Field label={ta.description} error={errors.of("description")}>
              {(id) => (
                <Textarea
                  id={id}
                  maxLength={200}
                  value={editing.description}
                  onChange={(e) => setEditing({ ...editing, description: e.target.value })}
                />
              )}
            </Field>
          </>
        ) : null}
      </Modal>
    </>
  );
}
