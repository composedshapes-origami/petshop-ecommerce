import { useNavigate } from "react-router";

import { errorMessage } from "~/api/queries/admin/common";
import { usePosts } from "~/api/queries/admin/content";
import { Can } from "~/components/admin/Guard";
import {
  Badge,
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
import { usePermissions } from "~/lib/admin/permissions";

const DEFAULTS = { page: 1, q: "", status: "" };

/** A11 Blog posts. */
export default function Blog() {
  return (
    <Can section="content" page>
      <PostList />
    </Can>
  );
}

function PostList() {
  const navigate = useNavigate();
  const { can } = usePermissions();
  const [f, set] = useUrlFilters(DEFAULTS);
  const list = usePosts(
    clean({
      page: f.page,
      q: f.q,
      status: (f.status || undefined) as "draft" | "published" | undefined,
    }),
  );
  return (
    <>
      <PageHeader
        title="Blog"
        lead="Artikel terbit pada tanggal terbitnya. Tanggal di masa depan = terjadwal."
        actions={
          can("content", "create") ? (
            <ButtonLink to="/admin/content/blog/new" variant="primary">
              Tulis artikel
            </ButtonLink>
          ) : null
        }
      />
      <Panel>
        <Toolbar>
          <SearchBox value={f.q} onSearch={(q) => set({ q })} placeholder="Cari judul…" />
          <Select
            aria-label={ta.status}
            className="md:w-40"
            value={f.status}
            onChange={(e) => set({ status: e.target.value })}
          >
            <option value="">Semua status</option>
            <option value="published">Terbit</option>
            <option value="draft">Draf</option>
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
              rowKey={(p) => p.id}
              onRowClick={(p) => void navigate(`/admin/content/blog/${p.id}`)}
              empty="Belum ada artikel."
              columns={[
                {
                  key: "t",
                  header: "Judul",
                  cell: (p) => (
                    <div>
                      <p className="font-medium">{p.title}</p>
                      <p className="text-xs text-zinc-500">/blog/{p.slug}</p>
                    </div>
                  ),
                },
                { key: "c", header: "Kategori", cell: (p) => p.category ?? "–" },
                { key: "d", header: "Terbit", cell: (p) => fmtDateTime(p.published_at) },
                {
                  key: "s",
                  header: ta.status,
                  cell: (p) =>
                    p.is_live ? (
                      <Badge tone="green">Terbit</Badge>
                    ) : p.status === "published" ? (
                      <Badge tone="blue">Terjadwal</Badge>
                    ) : (
                      <Badge>Draf</Badge>
                    ),
                },
                { key: "a", header: "Penulis", cell: (p) => p.author_email ?? "–" },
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
