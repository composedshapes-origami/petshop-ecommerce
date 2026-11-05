import { useState } from "react";
import { useNavigate } from "react-router";

import { api } from "~/api/client";
import type { AdminProductsListParams, ProductListItem } from "~/api/generated/api";
import { useBulkActive, useCategories, useProducts } from "~/api/queries/admin/catalog";
import { ExportButton } from "~/components/admin/ExportButton";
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
import { usePermissions } from "~/lib/admin/permissions";
import { errorMessage } from "~/api/queries/admin/common";
import { formatRupiah } from "~/lib/formatRupiah";

const DEFAULTS = {
  page: 1,
  q: "",
  category_id: "",
  pet_type: "",
  is_active: "",
  low_stock: "",
  sort: "newest",
};

const SORTS = {
  newest: "Terbaru",
  oldest: "Terlama",
  name: "Nama A–Z",
  price_asc: "Harga termurah",
  price_desc: "Harga termahal",
  stock_asc: "Stok paling sedikit",
};

function price(p: ProductListItem) {
  if (p.min_price == null) return "–";
  return p.min_price === p.max_price
    ? formatRupiah(p.min_price)
    : `${formatRupiah(p.min_price)} – ${formatRupiah(p.max_price ?? p.min_price)}`;
}

/** A1 Products. */
export default function Products() {
  return (
    <Can section="products" page>
      <ProductList />
    </Can>
  );
}

function ProductList() {
  const navigate = useNavigate();
  const { can } = usePermissions();
  const [f, set] = useUrlFilters(DEFAULTS);
  const query: AdminProductsListParams = clean({
    page: f.page,
    q: f.q,
    category_id: f.category_id,
    pet_type: (f.pet_type || undefined) as AdminProductsListParams["pet_type"],
    is_active: f.is_active === "" ? undefined : f.is_active === "true",
    low_stock: f.low_stock === "true" ? true : undefined,
    sort: f.sort as AdminProductsListParams["sort"],
  });
  const list = useProducts(query);
  const categories = useCategories();
  const bulk = useBulkActive();
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const canEdit = can("products", "update");

  const toggle = (id: string) =>
    setSelected((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });

  const { page: _page, ...exportQuery } = query;

  return (
    <>
      <PageHeader
        title="Produk"
        lead="Kelola produk, varian, harga, dan gambar. Produk aktif langsung tampil di toko."
        actions={
          <>
            <ExportButton
              section="products"
              file="produk"
              call={() => api.adminExports.adminExportsProducts(exportQuery, { format: "blob" })}
            />
            <ExportButton
              section="products"
              file="harga-produk"
              label="Export harga"
              call={() =>
                api.adminExports.adminExportsProductPrices(exportQuery, { format: "blob" })
              }
            />
            <Can section="products" action="create">
              <ButtonLink to="/admin/products/new" variant="primary">
                Tambah produk
              </ButtonLink>
            </Can>
          </>
        }
      />
      <Panel>
        <Toolbar>
          <SearchBox
            value={f.q}
            onSearch={(q) => set({ q })}
            placeholder="Cari nama, merek, SKU, tag…"
          />
          <Select
            aria-label="Kategori"
            className="md:w-48"
            value={f.category_id}
            onChange={(e) => set({ category_id: e.target.value })}
          >
            <option value="">Semua kategori</option>
            {categories.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.parent_id ? "— " : ""}
                {c.name}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Hewan"
            className="md:w-40"
            value={f.pet_type}
            onChange={(e) => set({ pet_type: e.target.value })}
          >
            <option value="">Semua hewan</option>
            <option value="dog">Anjing</option>
            <option value="cat">Kucing</option>
          </Select>
          <Select
            aria-label={ta.status}
            className="md:w-36"
            value={f.is_active}
            onChange={(e) => set({ is_active: e.target.value })}
          >
            <option value="">Semua status</option>
            <option value="true">Aktif</option>
            <option value="false">Draf</option>
          </Select>
          <Select
            aria-label="Stok"
            className="md:w-40"
            value={f.low_stock}
            onChange={(e) => set({ low_stock: e.target.value })}
          >
            <option value="">Semua stok</option>
            <option value="true">Stok rendah</option>
          </Select>
          <Select
            aria-label="Urutkan"
            className="md:w-48"
            value={f.sort}
            onChange={(e) => set({ sort: e.target.value })}
          >
            {Object.entries(SORTS).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </Select>
        </Toolbar>

        {canEdit && selected.size > 0 ? (
          <div className="mb-3 flex flex-wrap items-center gap-2 rounded-md bg-zinc-100 px-3 py-2 text-sm">
            <span>{selected.size} dipilih</span>
            <Button
              size="sm"
              busy={bulk.isPending}
              onClick={() =>
                bulk.mutate(
                  { ids: [...selected], is_active: true },
                  { onSuccess: () => setSelected(new Set()) },
                )
              }
            >
              Aktifkan
            </Button>
            <Button
              size="sm"
              busy={bulk.isPending}
              onClick={() =>
                bulk.mutate(
                  { ids: [...selected], is_active: false },
                  { onSuccess: () => setSelected(new Set()) },
                )
              }
            >
              Jadikan draf
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>
              {ta.cancel}
            </Button>
          </div>
        ) : null}

        {list.isPending ? (
          <Loading />
        ) : list.isError ? (
          <ErrorNote text={errorMessage(list.error)} />
        ) : (
          <>
            <DataTable
              rows={list.data.items}
              rowKey={(p) => p.id}
              onRowClick={(p) => void navigate(`/admin/products/${p.id}`)}
              empty="Belum ada produk."
              columns={[
                ...(canEdit
                  ? [
                      {
                        key: "sel",
                        header: <span className="sr-only">Pilih</span>,
                        cell: (p: ProductListItem) => (
                          <input
                            type="checkbox"
                            aria-label={`Pilih ${p.name}`}
                            checked={selected.has(p.id)}
                            onClick={(e) => e.stopPropagation()}
                            onChange={() => toggle(p.id)}
                          />
                        ),
                      },
                    ]
                  : []),
                {
                  key: "name",
                  header: "Produk",
                  cell: (p) => (
                    <div>
                      <p className="font-medium text-zinc-900">{p.name}</p>
                      <p className="text-xs text-zinc-500">
                        {[p.brand, p.category_name, ta.petTypes[p.pet_type]]
                          .filter(Boolean)
                          .join(" · ")}
                      </p>
                    </div>
                  ),
                },
                { key: "price", header: "Harga", align: "right", cell: price },
                { key: "variants", header: "Varian", align: "right", cell: (p) => p.variant_count },
                {
                  key: "stock",
                  header: "Stok",
                  align: "right",
                  cell: (p) => (
                    <span className={p.low_stock_variants ? "font-medium text-red-700" : ""}>
                      {p.total_stock}
                      {p.low_stock_variants ? ` (${p.low_stock_variants} rendah)` : ""}
                    </span>
                  ),
                },
                {
                  key: "status",
                  header: ta.status,
                  cell: (p) =>
                    p.is_active ? <Badge tone="green">Aktif</Badge> : <Badge>Draf</Badge>,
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
