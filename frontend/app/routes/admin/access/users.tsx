import { useState } from "react";

import type { StaffRead } from "~/api/generated/api";
import {
  useAddStaff,
  useRemoveStaff,
  useRoles,
  useStaff,
  useUpdateStaff,
} from "~/api/queries/admin/access";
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
  FieldError,
  Input,
  Loading,
  Modal,
  PageHeader,
  Panel,
  Select,
} from "~/components/admin/ui";
import { RequiredMark } from "~/components/ui/RequiredMark";
import { ta } from "~/i18n/admin";
import { fmtDateTime } from "~/lib/admin/format";
import { staffApi, validateStaff } from "~/lib/admin/formRules";
import { usePermissions } from "~/lib/admin/permissions";
import { useFormErrors } from "~/lib/useFormErrors";

/** A15 Staff: the SUPERADMIN adds staff by email; there's no admin sign-up (D25). */
export default function Users() {
  return (
    <Can superOnly page>
      <StaffList />
    </Can>
  );
}

interface Form {
  id: string | null;
  email: string;
  name: string;
  role_ids: string[];
  staff_status: "active" | "suspended";
}

function StaffList() {
  const { me } = usePermissions();
  const staff = useStaff();
  const roles = useRoles();
  const add = useAddStaff();
  const update = useUpdateStaff();
  const remove = useRemoveStaff();
  const [editing, setEditing] = useState<Form | null>(null);

  const open = (s?: StaffRead) =>
    setEditing({
      id: s?.id ?? null,
      email: s?.email ?? "",
      name: s?.name ?? "",
      role_ids: s?.roles.map((r) => r.id) ?? [],
      staff_status: s?.staff_status === "suspended" ? "suspended" : "active",
    });

  const submit = async () => {
    if (!editing) return;
    if (editing.id) {
      const self = editing.id === me.data?.id;
      await update.mutateAsync({
        id: editing.id,
        body: self
          ? { name: editing.name }
          : { name: editing.name, role_ids: editing.role_ids, staff_status: editing.staff_status },
      });
    } else {
      await add.mutateAsync({
        email: editing.email.trim(),
        name: editing.name,
        role_ids: editing.role_ids,
      });
    }
    setEditing(null);
  };

  const self = editing?.id === me.data?.id;
  const errors = useFormErrors(editing ? validateStaff(editing, self) : {}, editing, staffApi);
  return (
    <>
      <PageHeader
        title="Staf"
        lead="Tambahkan staf dengan email mereka. Mereka masuk di /admin/masuk dengan kode 6 angka, tanpa kata sandi."
        actions={
          <Button variant="primary" onClick={() => open()}>
            Tambah staf
          </Button>
        }
      />
      <Panel>
        {staff.isPending ? (
          <Loading />
        ) : staff.isError ? (
          <ErrorNote text={errorMessage(staff.error)} />
        ) : (
          <DataTable
            rows={staff.data}
            rowKey={(s) => s.id}
            empty="Belum ada staf."
            columns={[
              {
                key: "n",
                header: "Staf",
                cell: (s) => (
                  <div>
                    <p className="font-medium">
                      {s.name ?? "–"} {s.id === me.data?.id ? <Badge>Anda</Badge> : null}
                    </p>
                    <p className="text-xs text-zinc-500">{s.email}</p>
                  </div>
                ),
              },
              {
                key: "r",
                header: "Peran",
                cell: (s) => (
                  <div className="flex flex-wrap gap-1">
                    {s.roles.map((r) => (
                      <Badge key={r.id} tone={r.name === "superadmin" ? "blue" : "zinc"}>
                        {r.name}
                      </Badge>
                    ))}
                  </div>
                ),
              },
              {
                key: "s",
                header: ta.status,
                cell: (s) =>
                  s.staff_status === "active" ? (
                    <Badge tone="green">Aktif</Badge>
                  ) : s.staff_status === "suspended" ? (
                    <Badge tone="red">Dinonaktifkan</Badge>
                  ) : (
                    <Badge>Bukan staf</Badge>
                  ),
              },
              { key: "l", header: "Terakhir masuk", cell: (s) => fmtDateTime(s.last_login_at) },
              {
                key: "a",
                header: "",
                cell: (s) => (
                  <div className="flex justify-end gap-1">
                    <Button size="sm" onClick={() => open(s)}>
                      {ta.edit}
                    </Button>
                    {s.id !== me.data?.id ? (
                      <ConfirmButton
                        size="sm"
                        label="Cabut akses"
                        title={`Cabut akses admin ${s.email}?`}
                        body="Peran dilepas dan sesi login diakhiri. Akun pelanggannya tetap ada."
                        confirmLabel="Cabut akses"
                        onConfirm={() => remove.mutateAsync(s.id)}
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
        title={editing?.id ? "Ubah staf" : "Staf baru"}
        footer={
          <>
            <Button onClick={() => setEditing(null)}>{ta.cancel}</Button>
            <Button
              variant="primary"
              busy={add.isPending || update.isPending}
              onClick={() => void errors.submit(submit)}
            >
              {ta.save}
            </Button>
          </>
        }
      >
        {editing ? (
          <>
            <Field label="Email" required={!editing.id} error={errors.of("email")}>
              {(id) => (
                <Input
                  id={id}
                  type="email"
                  value={editing.email}
                  disabled={!!editing.id}
                  onChange={(e) => setEditing({ ...editing, email: e.target.value })}
                />
              )}
            </Field>
            <Field label={ta.name} required error={errors.of("name")}>
              {(id) => (
                <Input
                  id={id}
                  value={editing.name}
                  onChange={(e) => setEditing({ ...editing, name: e.target.value })}
                />
              )}
            </Field>
            {self ? (
              <p className="text-sm text-zinc-500">
                Anda tidak bisa mengubah peran atau status akun sendiri.
              </p>
            ) : (
              <>
                <p className="mb-2 text-sm font-medium">
                  Peran (minimal satu)
                  <RequiredMark />
                </p>
                <div className="flex flex-col gap-1">
                  {roles.data?.map((r) => (
                    <Checkbox
                      key={r.id}
                      label={r.name}
                      checked={editing.role_ids.includes(r.id)}
                      onChange={(v) =>
                        setEditing({
                          ...editing,
                          role_ids: v
                            ? [...editing.role_ids, r.id]
                            : editing.role_ids.filter((x) => x !== r.id),
                        })
                      }
                    />
                  ))}
                </div>
                <div className="mb-4">
                  <FieldError text={errors.of("role_ids")} />
                </div>
                {editing.id ? (
                  <Field label={ta.status} error={errors.of("staff_status")}>
                    {(id) => (
                      <Select
                        id={id}
                        value={editing.staff_status}
                        onChange={(e) =>
                          setEditing({
                            ...editing,
                            staff_status: e.target.value as Form["staff_status"],
                          })
                        }
                      >
                        <option value="active">Aktif</option>
                        <option value="suspended">Dinonaktifkan (langsung keluar)</option>
                      </Select>
                    )}
                  </Field>
                ) : null}
              </>
            )}
          </>
        ) : null}
      </Modal>
    </>
  );
}
