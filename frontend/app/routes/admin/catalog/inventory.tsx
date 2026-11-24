import { useState } from "react";

import { api } from "~/api/client";
import type { InventoryItem } from "~/api/generated/api";
import { useInventory, useMovements, useRestock, useSetStock } from "~/api/queries/admin/catalog";
import { errorMessage } from "~/api/queries/admin/common";
import { ExportButton } from "~/components/admin/ExportButton";
import { Can } from "~/components/admin/Guard";
import {
  Badge,
  Button,
  DataTable,
  ErrorNote,
  Field,
  Input,
  Loading,
  Modal,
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
import { stockApi, validateStock } from "~/lib/admin/formRules";
import { usePermissions } from "~/lib/admin/permissions";
import { useFormErrors } from "~/lib/useFormErrors";

const DEFAULTS = { page: 1, q: "", low_stock: "" };

const REASONS: Record<string, string> = {
  restock: "Stok masuk",
  adjustment: "Penyesuaian",
  reserve: "Dipesan",
  release: "Dilepas (kedaluwarsa)",
  sale: "Terjual",
  return: "Retur",
  cancel: "Dibatalkan",
  marketplace_sale: "Terjual di marketplace",
};

/** A3 Inventory: stock changes only here, every one logged (R4, D9). */
export default function Inventory() {
  return (
    <Can section="inventory" page>
      <InventoryList />
    </Can>
  );
}

function InventoryList() {
  const { can } = usePermissions();
  const [f, set] = useUrlFilters(DEFAULTS);
  const query = clean({
    page: f.page,
    q: f.q,
    low_stock: f.low_stock === "true" ? true : undefined,
  });
  const list = useInventory(query);
  const [edit, setEdit] = useState<{ item: InventoryItem; mode: "set" | "restock" } | null>(null);
  const [history, setHistory] = useState<InventoryItem | null>(null);
  const { page: _p, ...exportQuery } = query;

  return (
    <>
      <PageHeader
        title="Stok"
        lead="Stok per varian. Setiap perubahan dicatat dengan alasan dan siapa yang mengubah."
        actions={
          <ExportButton
            section="inventory"
            file="stok"
            call={() => api.adminExports.adminExportsInventory(exportQuery, { format: "blob" })}
          />
        }
      />
      <Panel>
        <Toolbar>
          <SearchBox
            value={f.q}
            onSearch={(q) => set({ q })}
            placeholder="Cari produk, varian, SKU…"
          />
          <Select
            aria-label="Stok"
            className="md:w-44"
            value={f.low_stock}
            onChange={(e) => set({ low_stock: e.target.value })}
          >
            <option value="">Semua varian</option>
            <option value="true">Stok rendah saja</option>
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
              rowKey={(i) => i.variant_id}
              empty="Belum ada varian."
              columns={[
                {
                  key: "p",
                  header: "Produk",
                  cell: (i) => (
                    <div>
                      <p className="font-medium">{i.product_name}</p>
                      <p className="text-xs text-zinc-500">{i.variant_name}</p>
                    </div>
                  ),
                },
                {
                  key: "sku",
                  header: "SKU",
                  cell: (i) => <code className="text-xs">{i.sku}</code>,
                },
                {
                  key: "stock",
                  header: "Stok",
                  align: "right",
                  cell: (i) => (
                    <span className={i.is_low_stock ? "font-semibold text-red-700" : "font-medium"}>
                      {i.stock}
                    </span>
                  ),
                },
                {
                  key: "th",
                  header: "Batas rendah",
                  align: "right",
                  cell: (i) => i.low_stock_threshold,
                },
                {
                  key: "st",
                  header: ta.status,
                  cell: (i) =>
                    i.is_low_stock ? (
                      <Badge tone="red">Stok rendah</Badge>
                    ) : i.is_active ? (
                      <Badge tone="green">Aman</Badge>
                    ) : (
                      <Badge>Nonaktif</Badge>
                    ),
                },
                {
                  key: "act",
                  header: "",
                  cell: (i) => (
                    <div className="flex justify-end gap-1">
                      {can("inventory", "update") ? (
                        <>
                          <Button size="sm" onClick={() => setEdit({ item: i, mode: "restock" })}>
                            + Stok masuk
                          </Button>
                          <Button size="sm" onClick={() => setEdit({ item: i, mode: "set" })}>
                            Hitung ulang
                          </Button>
                        </>
                      ) : null}
                      {can("inventory", "view") ? (
                        <Button size="sm" variant="ghost" onClick={() => setHistory(i)}>
                          Riwayat
                        </Button>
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
      </Panel>
      {edit ? (
        <StockModal
          key={edit.item.variant_id + edit.mode}
          item={edit.item}
          mode={edit.mode}
          onClose={() => setEdit(null)}
        />
      ) : null}
      {history ? <HistoryModal item={history} onClose={() => setHistory(null)} /> : null}
    </>
  );
}

function StockModal({
  item,
  mode,
  onClose,
}: {
  item: InventoryItem;
  mode: "set" | "restock";
  onClose: () => void;
}) {
  const setStock = useSetStock();
  const restock = useRestock();
  const [qty, setQty] = useState(mode === "set" ? item.stock : 1);
  const [threshold, setThreshold] = useState(item.low_stock_threshold);
  const [note, setNote] = useState("");
  const busy = setStock.isPending || restock.isPending;
  const errors = useFormErrors(
    validateStock(mode, { qty, threshold, note }),
    [qty, threshold, note],
    stockApi,
  );

  const save = async () => {
    if (mode === "restock")
      await restock.mutateAsync({ id: item.variant_id, body: { quantity: qty, note } });
    else
      await setStock.mutateAsync({
        id: item.variant_id,
        body: { stock: qty, note, low_stock_threshold: threshold },
      });
    onClose();
  };

  return (
    <Modal
      open
      onOpenChange={(o) => !o && onClose()}
      title={mode === "restock" ? `Stok masuk: ${item.sku}` : `Hitung ulang: ${item.sku}`}
      footer={
        <>
          <Button onClick={onClose}>{ta.cancel}</Button>
          <Button variant="primary" busy={busy} onClick={() => void errors.submit(save)}>
            {ta.save}
          </Button>
        </>
      }
    >
      <p className="mb-4 text-sm text-zinc-600">
        {item.product_name} · {item.variant_name}. Stok sekarang <strong>{item.stock}</strong>.
      </p>
      <Field
        label={mode === "restock" ? "Jumlah masuk" : "Stok hasil hitung"}
        required
        error={errors.of(mode === "restock" ? "quantity" : "stock")}
        hint={
          mode === "set"
            ? `Selisih ${qty - item.stock >= 0 ? "+" : ""}${qty - item.stock} dicatat sebagai penyesuaian.`
            : undefined
        }
      >
        {(id) => (
          <Input
            id={id}
            type="number"
            min={mode === "restock" ? 1 : 0}
            value={qty}
            onChange={(e) => setQty(Number(e.target.value))}
          />
        )}
      </Field>
      {mode === "set" ? (
        <Field label="Batas stok rendah" error={errors.of("low_stock_threshold")}>
          {(id) => (
            <Input
              id={id}
              type="number"
              min={0}
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
            />
          )}
        </Field>
      ) : null}
      <Field label="Catatan" hint="Contoh: PO-12, stock opname bulanan" error={errors.of("note")}>
        {(id) => (
          <Input id={id} maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} />
        )}
      </Field>
    </Modal>
  );
}

function HistoryModal({ item, onClose }: { item: InventoryItem; onClose: () => void }) {
  const [page, setPage] = useState(1);
  const moves = useMovements({ variant_id: item.variant_id, page });
  return (
    <Modal
      open
      onOpenChange={(o) => !o && onClose()}
      title={`Riwayat stok: ${item.sku}`}
      wide
      footer={<Button onClick={onClose}>{ta.close}</Button>}
    >
      {moves.isPending ? (
        <Loading />
      ) : moves.isError ? (
        <ErrorNote text={errorMessage(moves.error)} />
      ) : (
        <>
          <DataTable
            rows={moves.data.items}
            rowKey={(m) => m.id}
            columns={[
              { key: "t", header: "Waktu", cell: (m) => fmtDateTime(m.created_at) },
              { key: "r", header: "Alasan", cell: (m) => REASONS[m.reason] ?? m.reason },
              {
                key: "d",
                header: "Perubahan",
                align: "right",
                cell: (m) => (
                  <span className={m.delta < 0 ? "text-red-700" : "text-emerald-700"}>
                    {m.delta > 0 ? "+" : ""}
                    {m.delta}
                  </span>
                ),
              },
              { key: "a", header: "Sesudah", align: "right", cell: (m) => m.stock_after },
              {
                key: "u",
                header: "Oleh",
                cell: (m) =>
                  m.user_email ??
                  (m.order_id ? "Pesanan" : m.marketplace_order_id ? "Marketplace" : "Sistem"),
              },
              { key: "n", header: "Catatan", cell: (m) => m.note || "–" },
            ]}
          />
          <Pager
            page={moves.data.page}
            pageSize={moves.data.page_size}
            total={moves.data.total}
            onPage={setPage}
          />
        </>
      )}
    </Modal>
  );
}
