# Petshop E-commerce

A direct-to-customer online shop for an Indonesian business that sells snacks, treats and supplies for **dogs and cats**. It has a mobile-first storefront and an admin dashboard. The point is to get the client off Shopee and Tokopedia: sell direct, own the customer list, and win repeat orders.

Read these before writing code:

| File | What it holds |
|---|---|
| `requirements.md` | Every page and feature, with IDs (P*, R*, A*, M*, V*, N*). **The spec.** |
| `decisions.md` | Why the stack and architecture are what they are (D1–D20). Check it before changing anything structural. |
| `coding_style.md` | How code is written: layout, layers, naming, tests. |
| `project_status.md` | What's done, what's next and what's blocked. **Update it at the end of every work session.** |
| `docs/design-references/` | Screenshots of the Petly template, which is the visual reference only (D12). |

---

## Stack (don't swap without asking Iwan)

| Concern | Choice | Notes |
|---|---|---|
| Frontend | **React 19** | Not "React 20", which doesn't exist (D1) |
| Routing | **React Router v7**, framework mode | SSR for public pages, client-only for cart, checkout, account and admin (D2) |
| API contract | **swagger-typescript-api** generating from FastAPI's schema (`/api/openapi.json`) | `bun run api:gen` dumps the schema with `python -m app.openapi_dump`, so no server is needed. Never edit `app/api/generated/` (D3) |
| Server state | **TanStack React Query** | All API data (D4) |
| Client state | **Zustand** | Guest cart, guest wishlist, UI only. Never cache API data here (D4) |
| Styling | **Tailwind CSS v4** + Radix primitives | Tokens in `app/styles/theme.css` (D13) |
| Admin menus + RBAC | **[usednd-menu](https://github.com/composedshapes-origami/usednd-menu)** (Iwan's library) | Menu Builder, Roles & Permissions table and admin sidebar. Vendored `.tgz`, see below (D19, D20) |
| Backend | **FastAPI** + **Pydantic 2** + **SQLModel** + **SQLAlchemy 2 (async, asyncpg)** + **Alembic** | Python 3.14, uv (D15) |
| Database | **TimescaleDB** (Postgres 17) | Plain tables for transactions, hypertables for time series (D5) |
| Primary keys | **UUIDv7** via `app.core.ids.new_id()` | Never `uuid4`. Orders also get a human number `PS-YYMMDD-XXXX` (D6) |
| Payments | **Midtrans Snap**: QRIS, credit card, virtual account | Only the webhook changes order status (D8) |
| Shipping | **RajaOngkir** behind `ShippingProvider` | Tiers: `sameday`, `nextday`, `regular`, `cargo` (R16, D10) |
| Runtime | **Docker Compose**: db, backend, worker, frontend, minio (dev); + caddy, backup (prod) | `docker compose up` boots everything (D14) |
| Package managers | uv (backend), Bun (frontend) | Node 24 LTS runs the SSR server |

## Rules that are easy to get wrong

1. **Guest cart, then login, then checkout.**
   - Guests keep their cart in a persisted Zustand store.
   - Checkout needs login. Login and register call `POST /api/v1/cart/merge` and then go to `next`.
   - Never lose a guest's items (R12, D7).
2. **Money is integer rupiah** everywhere: `BIGINT`, `int`, `number`. Show it only through `formatRupiah()` (D16).
3. **Stock is reserved at order creation**, with row locks, and released on expire, cancel or fail. Every change writes `stock_movements` (R4, D9).
4. **The Midtrans webhook is the only thing that marks an order paid.**
   - It verifies `signature_key`, re-checks the Status API, and is idempotent.
   - Never trust the Snap redirect (R15, D8).
5. **Hypertables and continuous aggregates are created in migrations by hand** (`op.execute`). Autogenerate won't see them (D5).
6. **No template copying.** Petly is a mood board. Build our own components, use the client's brand, and don't bring in its assets or text (D12).
7. **Scope is dogs and cats, products only.** No grooming, vet, adoption, events or app-download sections, even though the template has them (V6).
8. **SEO is a requirement, not a nice-to-have.** Every public route has `meta`, canonical and OG tags; product and article routes have JSON-LD; the sitemap is generated (M1).
9. **Secrets only in `.env`** (gitignored). Keep `.env.example` complete and up to date. Midtrans and RajaOngkir run in sandbox mode unless `APP_ENV=production`.
10. **The UI is in Bahasa Indonesia** and the strings live in `app/i18n/id.ts`. Code, comments and commits are in English.

## usednd-menu in the admin (A13, A14, D19, D20)

Iwan's own drag-and-drop tree menu library. Use it for exactly three admin screens. **Don't build a second menu editor or permission matrix, and don't add a drag-and-drop library.**

| Admin screen | Route | usednd-menu config | What it does |
|---|---|---|---|
| **Menu Builder** | `/admin/menus/:menuKey` | `createDndMenu({ mode: "build", maxDepth: 2 })` → tree editor | Edit the storefront `header` and `footer` menus and the `admin` sidebar menu. Drag to reorder, plus Add New, Edit and Delete. |
| **Roles & Permissions** | `/admin/roles` | `createDndMenu({ mode: "production", layout: "table" })` with `roles` + `permissions` | One row per admin menu item, one checkbox column per role. Saves `{ [roleId]: nodeIds[] }`. |
| **Admin sidebar** | every `/admin/*` page | `createDndMenu({ mode: "production", layout: "sidebar" })` with `visibleRoles: user.roles` | Shows each staff member only the sections their roles allow. |

### Rules
- **Create factories once at module level** in `app/components/admin/menus.ts`, never inside a component.
- **Import the stylesheet yourself:** `import "usednd-menu/style.css"` in the admin layout route only. The library's own CSS import doesn't survive production bundling, and the storefront shouldn't load it.
- **Admin only.** These routes are client-rendered (D2), so SSR doesn't matter here. The **storefront header and footer are our own Tailwind components**, server-rendered from the saved menu JSON with `buildTree()`. They don't use the library's navbar (D19).
- **Save on `onChange(flat)`**, debounced 500 ms, to `PUT /api/v1/admin/menus/{menuKey}`. Rebuild trees with the library's `buildTree(flat)`, never a hand-written helper, because a node with `children: []` becomes a disabled empty parent.
- **Use the IDs from `new_id()`.** Pass `generateId: () => uuidv7()` (the `uuid` npm package, v7) so node IDs match the backend's UUIDv7 rule (D6).
- **Route through React Router:** `onNavigate: (node, e) => { e.preventDefault(); navigate(node.url!); }`.
- **Theme with CSS variables** (`--udm-*`) in `app/styles/admin-menu.css` so it matches our tokens. Don't fork the library's CSS. Its Tailwind uses the `udm:` prefix and no preflight, so it doesn't clash with ours.
- **The menu isn't security.** The checkbox matrix only decides what shows in the sidebar. The **backend enforces the same grants**: every admin router depends on `require_permission("<section>")`, which checks the user's roles against `role_menu_permissions` through the node's `url` (`/admin/orders` → `orders`). A hidden link with an open API is a bug (D20).
- The `admin` role always has every permission and can't be edited or deleted. This prevents a lock-out.

### Installing it
- The repo is private and not on npm, and the client must own every line of source (N8). So **vendor the packed build**: `frontend/vendor/usednd-menu-<version>.tgz`, with `"usednd-menu": "file:vendor/usednd-menu-<version>.tgz"` in `package.json`.
- To update it, run `bun run build && bun pm pack` in the library, replace the `.tgz`, bump the path and commit. **Re-pack before every update.** The old `0.1.0` tarball in the library folder is stale.
- It needs `react` / `react-dom` `^19.0.0` as peers. The old exact `19.3.1` pin was loosened in usednd-menu D37, so pack a version that includes that fix.
- Bugs in the library get fixed **in the library repo**, then re-vendored. Never patch files inside `node_modules` or the tarball.

## Commands

```bash
docker compose up -d --build                      # whole stack (backend migrates on start in dev)
cd backend && uv run pytest -q                    # backend tests
cd backend && uv run ruff check . && uv run ruff format . && uv run pyright
cd frontend && bun run api:gen                    # after any API change; commit the result
cd frontend && bun run dev | test | typecheck | lint | build
```

Versions are pinned where it matters:
- TimescaleDB `2.31.0-pg17`.
- React Router 7.18.5. v8 is out, but D2 specifies v7, so upgrading needs a decision.
- TypeScript 6.0. React Router's tooling doesn't support TS 7 yet.
- uv 0.13.7.

## Working with Iwan

- Iwan is strongest in React and FastAPI. Explain anything TimescaleDB-specific, or anything about Midtrans or RajaOngkir, in plain words when you add it.
- Commit after each working step, using Conventional Commits with `Refs: R12, D7` in the body.
- Don't email, message or deploy anything to the client without Iwan's yes.
- When a requirement is unclear, check "Open questions" in `requirements.md`. If it's not there, add it and ask. Don't guess on money, shipping or payment behaviour.
- At the end of every session, update `project_status.md` (what changed, what checks pass, what's next) and add a `decisions.md` entry for any structural choice.
