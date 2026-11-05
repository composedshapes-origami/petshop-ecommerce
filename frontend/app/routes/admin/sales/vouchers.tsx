import { useNavigate } from "react-router";

import type { AdminVouchersListParams, VoucherRead } from "~/api/generated/api";
import { errorMessage } from "~/api/queries/admin/common";
import { useSetVoucherActive, useVouchers } from "~/api/queries/admin/sales";
import { Can } from "~/components/admin/Guard";
import {
  Badge,
  Button,
  ButtonLink,
  DataTable,
  ErrorNote,
  Loading,
  PageHeader,
  Pager,
  Panel,
  SearchBox,
  Select,
  Toolbar,
} from "~/components/admin/ui";
import { ta } from "~/i18n/admin";
import { clean, useUrlFilters } from "~/lib/admin/filters";
import { fmtDateTime } from "~/lib/admin/format";
import { VOUCHER_STATUS, VOUCHER_TYPE } from "~/lib/admin/labels";
import { usePermissions } from "~/lib/admin/permissions";
import { formatRupiah } from "~/lib/formatRupiah";

const DEFAULTS = { page: 1, q: "", status: "" };

export function voucherValue(v: Pick<VoucherRead, "type" | "value" | "max_discount">): string {
  if (v.type === "percentage")
    return `${v.value}%${v.max_discount ? ` (maks. ${formatRupiah(v.max_discount)})` : ""}`;
  if (v.type === "fixed") return formatRupiah(v.value);
  return `Ongkir maks. ${formatRupiah(v.max_discount ?? 0)}`;
}

/** A7 Discounts & vouchers (R14). */
export default function Vouchers() {
  return (
    <Can section="vouchers" page>
      <VoucherList />
    </Can>
  );
}

function VoucherList() {
  const navigate = useNavigate();
  const { can } = usePermissions();
  const [f, set] = useUrlFilters(DEFAULTS);
  const list = useVouchers(
    clean({
      page: f.page,
      q: f.q,
      status: (f.status || undefined) as AdminVouchersListParams["status"],
    }),
  );
  const toggle = useSetVoucherActive();
  return (
    <>
      <PageHeader
        title="Voucher & Diskon"
        lead="Satu voucher per pesanan. Harga coret produk (R2) tetap berlaku bersama voucher."
        actions={
          can("vouchers", "create") ? (
            <ButtonLink to="/admin/vouchers/new" variant="primary">
              Buat voucher
            </ButtonLink>
          ) : null
        }
      />
      <Panel>
        <Toolbar>
          <SearchBox value={f.q} onSearch={(q) => set({ q })} placeholder="Kode atau nama…" />
          <Select
            aria-label={ta.status}
            className="md:w-44"
            value={f.status}
            onChange={(e) => set({ status: e.target.value })}
          >
            <option value="">Semua status</option>
            {Object.entries(VOUCHER_STATUS).map(([k, v]) => (
              <option key={k} value={k}>
                {v.label}
              </option>
            ))}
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
              rowKey={(v) => v.id}
              onRowClick={(v) => void navigate(`/admin/vouchers/${v.id}`)}
              empty="Belum ada voucher."
              columns={[
                {
                  key: "c",
                  header: "Kode",
                  cell: (v) => (
                    <div>
                      <code className="font-semibold">{v.code}</code>
                      <p className="text-xs text-zinc-500">{v.name}</p>
                    </div>
                  ),
                },
                { key: "t", header: "Jenis", cell: (v) => VOUCHER_TYPE[v.type] },
                { key: "v", header: "Nilai", cell: voucherValue },
                {
                  key: "m",
                  header: "Min. belanja",
                  align: "right",
                  cell: (v) => (v.min_subtotal ? formatRupiah(v.min_subtotal) : "–"),
                },
                {
                  key: "u",
                  header: "Terpakai",
                  align: "right",
                  cell: (v) => `${v.used_count}${v.usage_limit ? ` / ${v.usage_limit}` : ""}`,
                },
                {
                  key: "w",
                  header: "Berlaku",
                  cell: (v) => (
                    <span className="text-xs">
                      {v.starts_at ? fmtDateTime(v.starts_at) : "Sekarang"} –{" "}
                      {v.ends_at ? fmtDateTime(v.ends_at) : "Tanpa batas"}
                    </span>
                  ),
                },
                {
                  key: "s",
                  header: ta.status,
                  cell: (v) => (
                    <Badge tone={VOUCHER_STATUS[v.status]?.tone}>
                      {VOUCHER_STATUS[v.status]?.label}
                    </Badge>
                  ),
                },
                {
                  key: "a",
                  header: "",
                  cell: (v) =>
                    can("vouchers", "update") ? (
                      <Button
                        size="sm"
                        onClick={(e) => {
                          e.stopPropagation();
                          toggle.mutate({ id: v.id, is_active: !v.is_active });
                        }}
                      >
                        {v.is_active ? "Nonaktifkan" : "Aktifkan"}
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
      </Panel>
    </>
  );
}
