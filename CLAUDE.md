# Petshop E-commerce

A direct-to-customer online shop for an Indonesian business that sells snacks, treats and supplies for **dogs and cats**. It has a mobile-first storefront and an admin dashboard. The point is to get the client off Shopee and Tokopedia: sell direct, own the customer list, and win repeat orders.

Read these before writing code:

| File | What it holds |
|---|---|
| `requirements.md` | Every page and feature, with IDs (P*, R*, A*, M*, V*, N*). **The spec.** |
| `decisions.md` | Why the stack and architecture are what they are (D1–D26). Check it before changing anything structural. |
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
| Runtime | **Docker Compose**: db, backend, worker, frontend, mailpit, s3 (SeaweedFS) (dev); + caddy, backup (prod) | `docker compose up` boots everything (D14) |
| Package managers | uv (backend), Bun (frontend) | Node 24 LTS runs the SSR server |

## Rules that are easy to get wrong

1. **Guest cart, then login, then checkout.**
   - Guests keep their cart in a persisted Zustand store.
   - Checkout needs login. After the login code is verified, the frontend calls `POST /api/v1/cart/merge` and then goes to `next`.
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
11. **No passwords anywhere.** Everyone logs in by email + 6-digit code (see below). Customers have no register page. The only registration form is the **admin access request** at `/admin/daftar`, and it needs SUPERADMIN approval (D25). Never add a password field or a "forgot password" flow (D21).
12. **The first user is the SUPERADMIN from `.env`.** It's the first account with Admin Dashboard access, and the only one that can approve or reject other admin users. Never hard-code an admin email or seed an admin in a migration (D22, D25).
13. **Admin access = approved + role + action.** An admin request reaches the dashboard only after approval. After that, every admin API call checks `(menu, action)` against the user's roles (D20, D26).

## Admin Dashboard (`/admin`, A1–A15)

One client-rendered route tree (D2) under `app/routes/admin/`, with its own layout: the usednd-menu sidebar, a top bar and the page. A customer who opens `/admin` gets a 404, not a login prompt (only `/admin/masuk` and `/admin/daftar` are public). Each section has a **permission key**. The sidebar node's `url` is `/admin/<key>`, the backend router is `api/v1/admin/<key>.py`, and every route in it depends on `require_permission("<key>", "<action>")` (D20, D26).

| # | Section | Route | Key | What it must do |
|---|---|---|---|---|
| A12 | Dashboard home | `/admin` | `dashboard` | Today's and this month's revenue, orders waiting to be processed, low-stock count, a 30-day sales chart |
| A1 | Products | `/admin/products` | `products` | Search and filters, create/edit with variants, image upload and drag-to-reorder, bulk activate/deactivate, duplicate, soft delete |
| A2 | Categories | `/admin/categories` | `categories` | CRUD, ordering, pet type (dog / cat / both) |
| A3 | Inventory | `/admin/inventory` | `inventory` | Stock per variant, quick edit, restock with a note, movement history, low-stock list |
| A4 | Orders | `/admin/orders` | `orders` | Filter by status, date and payment method; detail; status change; resi; packing slip; cancel; mark refunded |
| A5 | Payments | `/admin/payments` | `payments` | Midtrans transactions (status, method, amount) and the raw notification log per order. **Read-only** |
| A6 | Customers | `/admin/customers` | `customers` | List, search, detail (orders, total spend, last order), export |
| A7 | Discounts & vouchers | `/admin/vouchers` | `vouchers` | CRUD for R14 rules, usage stats |
| A8 | Sales reports | `/admin/reports/sales` | `reports` | Revenue, order count and AOV by day, week and month for a date range. Chart plus table |
| A9 | Best sellers | `/admin/reports/best-sellers` | `reports` | Top products and variants by quantity and by revenue for a date range |
| A10 | Excel export | button on A1, A3, A4, A6, A8, A9 | same as the page | `.xlsx` of what's on screen, with the current filters applied |
| A11 | Content | `/admin/content/*` | `content` | Banners, blog, FAQ, static pages, store settings |
| A13 | Menu Builder | `/admin/menus/:menuKey` | `menus` | usednd-menu tree editor (next section) |
| A14 | Roles & Permissions | `/admin/roles`, `/admin/permissions` | `roles` | Roles CRUD, the Permissions list, and the usednd-menu RBAC table (see "Roles, Permissions and RBAC") |
| A15 | Admin users & approvals | `/admin/users` | **SUPERADMIN only** | Approve or reject access requests, assign roles, suspend staff (see "Admin access") |

### Rules
- **Pages follow one pattern:** a list with URL-driven filters (`?status=paid&from=…`, so a reload or shared link keeps them), server-side pagination and sorting, and a detail or edit page. Filters live in the URL, not in Zustand.
- **Inventory never writes `stock` directly.** Quick edit, restock and order flows all go through `services/stock.py`, which locks the row and writes a `stock_movements` row with the reason, the user and a note (R4, D9). Movement history is that table.
- **Order status changes go through one transition table** in `services/orders.py`. Staff can't set `paid`. Only the Midtrans webhook can (D8). Cancelling an unpaid order releases stock. "Refunded" is marked by hand after the refund is done in the Midtrans dashboard, and it writes negative `sales_events` rows.
- **Payments is a monitor, not a control panel.** No buttons that change money. It shows what Midtrans told us, including signature failures and duplicate notifications.
- **Vouchers:** the same `services/vouchers.py` validates at checkout and computes the admin usage stats. Usage counts are locked with `FOR UPDATE`. A voucher that has been used can be deactivated but not deleted.
- **Reports read only the continuous aggregates** (`sales_daily`, `sales_by_variant_daily`), never a `GROUP BY` over `orders` (D5). Dates are picked and shown in **WIB**, sent to the API as UTC. Today's numbers come from real-time aggregation, so they're live.
- **Excel export is generated by the backend** (D24): `GET /api/v1/admin/<key>/export.xlsx` takes the same query params as the list endpoint and streams the file with `openpyxl` in write-only mode. Money goes in as numbers with an `"Rp" #,##0` format, not text, so the client can sum it. File name: `<section>-<YYYYMMDD-HHmm>-WIB.xlsx`. Cap it at 50,000 rows and return `422 EXPORT_TOO_LARGE` beyond that.
- **Every admin write is audited:** `admin_audit_log(user_id, action, entity, entity_id, before, after, created_at)`. Order, stock, voucher, role and price changes must show who did it.
- **Charts** use one library across A8, A9 and A12 (pick it in M5 and add a D entry). Every chart has a table of the same numbers beside or under it.
- **Desktop first, mobile usable.** The storefront is mobile-first, but staff work on laptops. Admin tables must still scroll horizontally on a phone, and orders (A4) must be workable on one.

## usednd-menu in the admin (A13, A14, D19, D20)

Iwan's own drag-and-drop tree menu library. Use it for exactly three admin screens. **Don't build a second menu editor or permission matrix, and don't add a drag-and-drop library.**

| Admin screen | Route | usednd-menu config | What it does |
|---|---|---|---|
| **Menu Builder** | `/admin/menus/:menuKey` | `createDndMenu({ mode: "build", maxDepth: 2 })` → tree editor | Edit the storefront `header` and `footer` menus and the `admin` sidebar menu. Drag to reorder, plus Add New, Edit and Delete. |
| **RBAC matrix** | `/admin/roles/:roleId/access` | `createDndMenu({ mode: "production", layout: "table" })` with **actions as the columns** | For one role: one row per admin menu and sub menu, one checkbox column per action (List, View Details, Create New, Update, Delete, Export). Saves `{ [action]: nodeIds[] }` for that role. |
| **Admin sidebar** | every `/admin/*` page | `createDndMenu({ mode: "production", layout: "sidebar" })` with `permissions: { list: myListNodeIds }` and `visibleRoles: ["list"]` | Shows each staff member only the menus and sub menus they can **List**. |

### Rules
- **Create factories once at module level** in `app/components/admin/menus.ts`, never inside a component.
- **Import the stylesheet yourself:** `import "usednd-menu/style.css"` in the admin layout route only. The library's own CSS import doesn't survive production bundling, and the storefront shouldn't load it.
- **Admin only.** These routes are client-rendered (D2), so SSR doesn't matter here. The **storefront header and footer are our own Tailwind components**, server-rendered from the saved menu JSON with `buildTree()`. They don't use the library's navbar (D19).
- **Save on `onChange(flat)`**, debounced 500 ms, to `PUT /api/v1/admin/menus/{menuKey}`. Rebuild trees with the library's `buildTree(flat)`, never a hand-written helper, because a node with `children: []` becomes a disabled empty parent.
- **Use the IDs from `new_id()`.** Pass `generateId: () => uuidv7()` (the `uuid` npm package, v7) so node IDs match the backend's UUIDv7 rule (D6).
- **Route through React Router:** `onNavigate: (node, e) => { e.preventDefault(); navigate(node.url!); }`.
- **Theme with CSS variables** (`--udm-*`) in `app/styles/admin-menu.css` so it matches our tokens. Don't fork the library's CSS. Its Tailwind uses the `udm:` prefix and no preflight, so it doesn't clash with ours.
- **The menu isn't security.** The checkbox matrix only decides what shows in the sidebar. The **backend enforces the same grants**: every admin route depends on `require_permission("<key>", "<action>")`, which checks the user's roles against `role_permissions` through the node's `url` (`/admin/orders` → `orders`). A hidden link with an open API is a bug (D20, D26).
- The `superadmin` system role always has every permission and can't be edited or deleted. This prevents a lock-out (D22).

## Admin access: request, SUPERADMIN approval, then code login (A15, D25)

Customers never register. **Admin users do, and the SUPERADMIN decides.**

1. **The SUPERADMIN comes first.** `ensure_superadmin()` creates them from `.env` already approved with the `superadmin` role (D22). Until someone is approved, they are the only admin.
2. **Request: `/admin/daftar`.** The applicant enters name, email and an optional note (for example "Gudang Bekasi"). A 6-digit code is sent to prove they own the email (`login_codes.purpose = "admin_register"`, same rules as login). Once verified, the backend creates or finds the user and an `admin_access_requests` row with status `pending`. Every SUPERADMIN gets an email: "New admin request from …".
3. **Review: `/admin/users`, SUPERADMIN only.** The Pending tab lists requests.
   - **Approve:** the SUPERADMIN must pick at least one role. Then `users.admin_status` becomes `approved` and the applicant gets an email: "Your access is approved, log in at /admin/masuk".
   - **Reject:** an optional reason, which is emailed to them. They can apply again, and the SUPERADMIN sees the earlier attempts.
   - Who reviewed it and when is stored on the request and in `admin_audit_log`.
4. **Login: `/admin/masuk`.** Email, then a 6-digit code (`POST /auth/code` with `scope: "admin"`). **The code is only sent if the user is `approved`** with at least one role. `pending`, `rejected`, `suspended` and unknown emails get the same `202` and no email, so the form can't be used to probe accounts.
5. **Every admin request re-checks the status.** `require_admin()` runs before `require_permission`, so a suspension works on the next request, not after the token expires. Suspending also revokes the user's refresh tokens.

Rules:
- **Approval is not a permission.** It isn't in the RBAC matrix, and no role except `superadmin` can approve, reject, suspend or edit role assignments. That's a hard-coded check, not a grant, so nobody can tick themselves into it.
- A SUPERADMIN can't suspend or demote themselves, and there must always be at least one active SUPERADMIN.
- `admin_status` is separate from the customer account. An applicant can still shop with the same email while pending. Logging in on the storefront's `/masuk` never opens `/admin`.
- Statuses: `none` (customer only), `pending`, `approved`, `rejected`, `suspended`. Changes go through `services/admin_access.py` only.

## Roles, Permissions and RBAC (A14, D26)

RBAC is built from three tables. **The Roles and Permissions must exist before any access can be granted.**

| Table | What it holds | Who edits it |
|---|---|---|
| `roles` | `id, name, description, is_system`. The `superadmin` system role, plus the roles the client creates (for example "Gudang", "CS", "Finance"). | SUPERADMIN, in `/admin/roles`: create, rename, describe, delete. A role that still has users can't be deleted. |
| `permissions` | The 6 actions: `list` (List), `view` (View Details), `create` (Create New), `update` (Update), `delete` (Delete), `export` (Export), with labels and sort order. | **Seeded by migration, read-only in the UI** (`/admin/permissions` lists them). A new action only means something once code checks it, so adding one is a code change plus a migration. |
| `role_permissions` | `(role_id, menu_node_id, permission_code)`. One row per granted action on a menu or sub menu node. | SUPERADMIN, through the usednd-menu RBAC matrix. |

And `user_roles(user_id, role_id)` assigns roles to users (done during approval and in `/admin/users`).

How the matrix works:
- **Pick a role**, then `/admin/roles/:roleId/access` renders the usednd-menu table with `roles = permissions` (the 6 actions as columns) and the `admin` menu tree as rows. The library's tri-state ticks work per action: ticking **Update** on "Katalog" grants Update on every sub menu under it.
- Save on `onChange`, debounced 500 ms, to `PUT /api/v1/admin/roles/{roleId}/permissions` with `{ list: [...], view: [...], ... }`. The backend stores only **terminal nodes** (leaves and childless parents). Parents are derived, so the stored form doesn't depend on how the tree is folded.
- **Dependencies are enforced on save:** `view`, `create`, `update`, `delete` and `export` all need `list` on the same node. The API adds `list` automatically and the UI shows it ticked.
- **A user's grants are the union of all their roles.** `GET /api/v1/auth/me` returns `permissions: { [menuKey]: action[] }` so the frontend can hide buttons (no "Hapus" button without `delete`, no "Export" without `export`). Hiding is for UX only. The API checks again.
- **Mapping actions to routes:** `GET` list → `list`; `GET /{id}` → `view`; `POST` → `create`; `PATCH/PUT` → `update`; `DELETE` → `delete`; `GET …/export.xlsx` → `export`. Odd actions map to the nearest one (changing an order status or restocking → `update`; cancelling an order → `update`, not `delete`).
- **Changing the menu tree:** a node deleted in the Menu Builder (A13) cascades its `role_permissions`. A new node starts with no grants for anyone except `superadmin`.

### Installing it
- The repo is private and not on npm, and the client must own every line of source (N8). So **vendor the packed build**: `frontend/vendor/usednd-menu-<version>.tgz`, with `"usednd-menu": "file:vendor/usednd-menu-<version>.tgz"` in `package.json`.
- To update it, run `bun run build && bun pm pack` in the library, replace the `.tgz`, bump the path and commit. **Re-pack before every update.** The old `0.1.0` tarball in the library folder is stale.
- It needs `react` / `react-dom` `^19.0.0` as peers. The old exact `19.3.1` pin was loosened in usednd-menu D37, so pack a version that includes that fix.
- Bugs in the library get fixed **in the library repo**, then re-vendored. Never patch files inside `node_modules` or the tarball.

## Login: email + 6-digit code, no passwords (D21)

There is **no password**, and **customers have no register page**. The same code flow works for customers, admin users and the SUPERADMIN. Admin users must be approved first (D25):

1. **`/masuk` step 1:** the user enters their email. `POST /api/v1/auth/code` sends a 6-digit code.
2. **Step 2:** the user types the code. `POST /api/v1/auth/verify` checks it and logs them in, using the D17 tokens: a 15-minute access token plus the rotating refresh cookie.
3. **First successful verify for an unknown email creates the customer account.** That's the whole sign-up. Then cart merge (R12), then redirect to `next`.

### Rules for the code
- **Generation:** 6 digits from `secrets.randbelow(10**6)`, zero-padded. Never use `random`.
- **Storage:** only an HMAC-SHA256 of the code is stored, keyed with `AUTH_CODE_SECRET`, in `login_codes(id, email, code_hash, expires_at, attempts, consumed_at, ip, created_at)`. Never store or log the plain code. In development it shows up in Mailpit only.
- **Lifetime:** the code expires after **10 minutes** and works **once**. Requesting a new code invalidates the previous one for that email.
- **Wrong guesses:** after **5** wrong tries the code is burned and the user must request a new one. Compare with `hmac.compare_digest`.
- **Send limits:**
  - Per email: 1 code every 60 seconds, 5 per hour.
  - Per IP: 20 per hour.
  - Over the limit returns `429 RATE_LIMITED` with `retry_after`.
- **No account probing:** `/auth/code` always answers `202` with the same message, whether the email exists or not.
- **Normalisation:** emails are trimmed and lowercased before every lookup, insert and comparison. `users.email` is unique.
- **Who can reach the admin:** only `approved` admin users, and only what their roles allow. Admin codes are sent only to approved emails (D25). A customer who logs in never sees `/admin`, and the API checks with `require_admin` + `require_permission` (D20, D26).
- **Email delivery is now critical**, because nobody can log in without it.
  - Dev compose runs **Mailpit** to catch emails, with its UI on `:8025`.
  - Prod needs a transactional email provider before M3 (D11).

## SUPERADMIN: the first user, from `.env` (D22)

- `SUPERADMIN_EMAIL` in `.env` names the first user. On every backend start, `app.core.bootstrap.ensure_superadmin()` (called from the FastAPI lifespan) does this:
  - Normalises the email.
  - Upserts the user with `INSERT … ON CONFLICT (email) DO NOTHING`, so it's safe with several workers starting at once.
  - Makes sure the user holds the `superadmin` system role.
- **It only ever grants.** Changing `SUPERADMIN_EMAIL` adds the new person as a superadmin, and the old one keeps the role until it's removed in Roles & Permissions. On start, a warning is logged listing every superadmin that isn't the configured one.
- **Missing or invalid `SUPERADMIN_EMAIL`:**
  - In production the backend refuses to start.
  - In development and tests it logs a warning and carries on.
- The SUPERADMIN logs in through the same email-code flow. There's no special password, no backdoor and no seeded credentials.
- Other admin users don't get added directly. They request access at `/admin/daftar`, and the SUPERADMIN approves or rejects them in `/admin/users` (D25).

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
