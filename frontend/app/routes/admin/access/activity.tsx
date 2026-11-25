import { useState } from "react";

import { api } from "~/api/client";
import type { ActivityRead, AdminActivityListParams } from "~/api/generated/api";
import { useActivity, useStaff } from "~/api/queries/admin/access";
import { errorMessage } from "~/api/queries/admin/common";
import { ExportButton } from "~/components/admin/ExportButton";
import { Can } from "~/components/admin/Guard";
import {
  Badge,
  Button,
  DataTable,
  ErrorNote,
  Input,
  Loading,
  Modal,
  PageHeader,
  Pager,
  Panel,
  Select,
  Toolbar,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { clean, useUrlFilters } from "~/lib/admin/filters";
import { addDays, fmtDateTime, wibDayStartUtc } from "~/lib/admin/format";

const DEFAULTS = { page: 1, user_id: "", action: "", menu_key: "", granted: "", from: "", to: "" };
const ACTIONS = [
  "list",
  "view",
  "create",
  "update",
  "delete",
  "export",
  "login_code",
  "login",
  "login_failed",
  "logout",
  "token_reuse",
  "email_changed",
];
const MENUS = [
  "dashboard",
  "products",
  "categories",
  "inventory",
  "orders",
  "payments",
  "customers",
  "vouchers",
  "reports",
  "content",
  "menus",
  "branding",
  "users",
  "roles",
  "activity",
];

/** A16 Activity log: every admin action, SUPERADMIN only, read-only, kept 18 months (D27). */
export default function Activity() {
  return (
    <Can superOnly page>
      <Log />
    </Can>
  );
}

function Log() {
  const [f, set] = useUrlFilters(DEFAULTS);
  const staff = useStaff();
  const query: AdminActivityListParams = clean({
    page: f.page,
    user_id: f.user_id,
    action: f.action,
    menu_key: f.menu_key,
    granted: f.granted === "" ? undefined : f.granted === "true",
    date_from: f.from ? wibDayStartUtc(f.from) : undefined,
    date_to: f.to ? wibDayStartUtc(addDays(f.to, 1)) : undefined,
  });
  const list = useActivity(query);
  const [open, setOpen] = useState<ActivityRead | null>(null);
  const { page: _p, ...exportQuery } = query;
  return (
    <>
      <PageHeader
        title="Log aktivitas"
        lead="Semua aktivitas staf dan SUPERADMIN, termasuk yang ditolak. Tidak bisa diubah atau dihapus. Disimpan 18 bulan."
        actions={
          <ExportButton
            superOnly
            section="activity"
            file="log-aktivitas"
            call={() => api.adminExports.adminExportsActivity(exportQuery, { format: "blob" })}
          />
        }
      />
      <Panel>
        <Toolbar>
          <Select
            aria-label="Staf"
            className="md:w-56"
            value={f.user_id}
            onChange={(e) => set({ user_id: e.target.value })}
          >
            <option value="">Semua staf</option>
            {staff.data?.map((s) => (
              <option key={s.id} value={s.id}>
                {s.email}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Menu"
            className="md:w-40"
            value={f.menu_key}
            onChange={(e) => set({ menu_key: e.target.value })}
          >
            <option value="">Semua menu</option>
            {MENUS.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Aksi"
            className="md:w-36"
            value={f.action}
            onChange={(e) => set({ action: e.target.value })}
          >
            <option value="">Semua aksi</option>
            {ACTIONS.map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Hasil"
            className="md:w-40"
            value={f.granted}
            onChange={(e) => set({ granted: e.target.value })}
          >
            <option value="">Semua</option>
            <option value="false">Ditolak saja</option>
            <option value="true">Diizinkan saja</option>
          </Select>
          <label className="text-xs text-zinc-500">
            {ta.dateFrom}
            <Input type="date" value={f.from} onChange={(e) => set({ from: e.target.value })} />
          </label>
          <label className="text-xs text-zinc-500">
            {ta.dateTo}
            <Input type="date" value={f.to} onChange={(e) => set({ to: e.target.value })} />
          </label>
        </Toolbar>
        {list.isPending ? (
          <Loading />
        ) : list.isError ? (
          <ErrorNote text={errorMessage(list.error)} />
        ) : (
          <>
            <DataTable
              rows={list.data.items}
              rowKey={(r) => r.id}
              onRowClick={setOpen}
              empty="Belum ada aktivitas."
              columns={[
                {
                  key: "t",
                  header: "Waktu",
                  cell: (r) => (
                    <span className="whitespace-nowrap">{fmtDateTime(r.created_at)}</span>
                  ),
                },
                { key: "u", header: "Oleh", cell: (r) => r.user_email ?? "Tanpa login" },
                { key: "m", header: "Menu", cell: (r) => r.menu_key ?? "–" },
                { key: "a", header: "Aksi", cell: (r) => r.action },
                {
                  key: "e",
                  header: "Data",
                  cell: (r) =>
                    r.entity
                      ? `${r.entity}${r.entity_id ? ` · ${r.entity_id.slice(0, 8)}` : ""}`
                      : "–",
                },
                {
                  key: "s",
                  header: "Hasil",
                  cell: (r) =>
                    !r.granted ? (
                      <Badge tone="red">Ditolak {r.status_code}</Badge>
                    ) : (r.status_code ?? 200) >= 400 ? (
                      <Badge tone="yellow">Gagal {r.status_code}</Badge>
                    ) : (
                      <Badge tone="green">OK</Badge>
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
      </Panel>
      {open ? (
        <Modal
          open
          onOpenChange={(o) => !o && setOpen(null)}
          title="Detail aktivitas"
          wide
          footer={<Button onClick={() => setOpen(null)}>{ta.close}</Button>}
        >
          <dl className="mb-4 grid grid-cols-[8rem_1fr] gap-y-1 text-sm">
            {[
              ["Waktu", fmtDateTime(open.created_at)],
              [
                "Oleh",
                `${open.user_email ?? "–"} (${open.role_names.join(", ") || "tanpa peran"})`,
              ],
              ["Permintaan", `${open.method} ${open.path}`],
              ["Status HTTP", String(open.status_code ?? "–")],
              ["IP", open.ip ?? "–"],
              ["Data", `${open.entity ?? "–"} ${open.entity_id ?? ""}`],
            ].map(([k, v]) => (
              <div key={k} className="contents">
                <dt className="text-zinc-500">{k}</dt>
                <dd className="break-all">{v}</dd>
              </div>
            ))}
          </dl>
          {(["before", "after", "details"] as const).map((k) =>
            open[k] ? (
              <div key={k} className="mb-3">
                <p className="mb-1 text-xs font-medium text-zinc-500 uppercase">
                  {{ before: "Sebelum", after: "Sesudah", details: "Detail" }[k]}
                </p>
                <pre className="max-h-64 overflow-auto rounded bg-zinc-100 p-3 text-xs">
                  {JSON.stringify(open[k], null, 2)}
                </pre>
              </div>
            ) : null,
          )}
        </Modal>
      ) : null}
    </>
  );
}
