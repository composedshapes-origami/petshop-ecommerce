# Petshop E-commerce: decisions

Every decision that shapes the build, with the reason for it. Newest entries go last. When a decision changes, add a new entry that names the one it replaces; don't edit old entries.

**Status values:** *Accepted* (in effect), *Pending* (waiting on Iwan or the client), *Superseded* (replaced by a later entry).

---

### D1 · React 19, not "React 20" — Accepted, 2026-11-04 (Iwan confirmed)
- **Decision:** use React **19.x**, the current major. Use Node **24 LTS** for the SSR runtime and tooling, and Bun as the package manager and script runner.
- **Why:** the stack list said "React.js 20". There's no React 20 release to target. It may have meant Node 20, but Node 20 hit end-of-life in April 2026, so use Node 24.
- **Confirmed:** Iwan accepted React 19 on 2026-11-04.

### D2 · React Router v7 in framework mode with SSR for public pages — Accepted, 2026-11-04 (Iwan confirmed)
- **Decision:** use React Router v7 **framework mode** (Vite plugin).
  - Public storefront routes are server-rendered so search engines get full HTML.
  - Cart, checkout, account and `/admin` routes are client-rendered (`clientLoader` and React Query only).
- **Why:**
  - SEO is a hard requirement (M1).
  - A plain SPA serves an empty `<div>` to crawlers and to link previews on WhatsApp and Facebook. Product pages shared on WhatsApp are a big part of how Indonesian shops sell.
  - Framework mode is still React Router, so it keeps item 3 of the stack.
- **Cost:** the frontend container runs a Node server instead of static files behind nginx.
- **Alternative:** plain SPA + prerendering. It's cheaper but stale for prices and stock. Rejected.

### D3 · API client generated with `swagger-typescript-api` — Accepted, 2026-11-04
- **Decision:** FastAPI's `/openapi.json` is the contract. `swagger-typescript-api` generates `frontend/app/api/generated/` from it; `bun run api:gen` regenerates it. Never hand-edit generated files.
- **How:**
  - FastAPI uses a custom `generate_unique_id_function` so operation names are stable and readable (`products_list`, `cart_merge`) instead of `list_products_api_v1_products_get`.
  - React Query hooks live in `frontend/app/api/queries/` and wrap the generated client.
  - A CI check fails if the generated client is out of date with the backend schema.

### D4 · React Query owns server state, Zustand owns client state — Accepted, 2026-11-04
- **Decision:**
  - **TanStack Query** for everything that comes from the API (products, server cart, orders, admin lists).
  - **Zustand** only for state that lives in the browser: the guest cart (D7), the guest wishlist, UI state (drawers, search overlay, filters drafts), and auth session flags.
- **Rule:** never copy API data into a Zustand store. If it came from the server, read it through a query.

### D5 · TimescaleDB: plain tables for transactions, hypertables for time series — Accepted, 2026-11-04
- **Decision:** TimescaleDB is Postgres, so all transactional data (users, products, variants, carts, orders, vouchers) lives in **regular tables** with normal foreign keys. **Hypertables** are used only for append-only, time-ordered data:
  - `sales_events`: one row per order item when an order becomes `paid`, and a negative row on refund. **Continuous aggregates** (`sales_daily`, `sales_by_variant_daily`) feed the reports (A8, A9).
  - `stock_movements` (R4)
  - `order_status_events` (R18)
  - `payment_notifications` (raw Midtrans webhook log, A5)
- **Why:**
  - It uses the database the stack asks for where it actually helps: fast date-range reports without hand-written rollups.
  - Hypertables are leaf tables (nothing points *to* them), which avoids hypertable foreign-key limits.
- **How:** hypertables and continuous aggregates are created in Alembic migrations with `op.execute(...)`, since autogenerate can't see them.

### D6 · UUIDv7 primary keys, generated in the app — Accepted, 2026-11-04
- **Decision:** every primary key is a UUID **v7** stored as the Postgres `uuid` type. It's generated in Python (`uuid.uuid7()`, stdlib since Python 3.14) through one helper, `app.core.ids.new_id()`, used as the `default_factory` on every SQLModel table.
- **Why:**
  - Time-ordered IDs keep B-tree inserts sequential, so they're fast and the index stays small.
  - They're safe to show in URLs and don't reveal how many orders exist.
  - Generating them in the app means the ID is known before the insert, which makes outbox rows and related inserts easier, and it doesn't depend on the Postgres version.
- **Exception:** customers see a separate human-readable **order number**, `PSH-YYMMDD-XXXX`, and Midtrans and KiriminAja get it as `order_id`. The UUID stays internal.
  - **Prefix (2026-11-13):** was `PS`. KiriminAja needs a registered prefix of at least 3 characters (D10), so it's now `ORDER_NUMBER_PREFIX`, 3–6 capital letters, default `PSH`. Six letters keeps the number within 20 characters. Older numbers keep their old prefix.
- **Known trade-off:** a UUIDv7 reveals its creation time. That's fine for this shop.

### D7 · Guest cart in the browser, merged into the server cart on login — Accepted, 2026-11-04
- **Decision:**
  - **Guests:** the cart is a Zustand store persisted to `localStorage` as `{ variantId, qty }[]`. Prices and stock are always fetched fresh from `POST /cart/preview`, never stored.
  - **Logged-in customers:** the cart lives on the server (`carts`, `cart_items`), read through React Query.
  - **On login or register:** the frontend calls `POST /cart/merge` with the local items. The server adds quantities (capped at stock, skips inactive variants) and returns the merged cart with a list of any adjustments. The local cart is then cleared, and the user is sent to `next` (usually `/checkout`).
  - **Checkout requires login** (R12).
- **Why:**
  - No anonymous rows piling up in the database.
  - Works without cookies across subdomains.
  - The merge is one well-tested endpoint.
- **Rejected:** a server cart keyed by an anonymous cookie. It's more moving parts, and its one benefit (abandoned-cart emails for guests) isn't needed because guests have no email address.

### D8 · Midtrans Snap with four method groups — Accepted, 2026-11-04; e-wallet added 2026-11-06
- **Decision:** use **Snap**, not the Core API, with `enabled_payments` limited to credit card, QRIS, the VAs (BCA, BNI, BRI, Mandiri bill/echannel, Permata) and the e-wallets (GoPay, ShopeePay).
  - Check the exact Snap method codes against the current Midtrans docs when building. At the time of writing, QRIS is `other_qris` and the e-wallets are `gopay` and `shopeepay`.
  - Credit card always uses 3DS.
- **Why:** Snap handles 3DS, card data (PCI scope stays with Midtrans) and the VA instruction screens. Building that with the Core API would take weeks and add risk.
- **Rules:**
  - Only the webhook changes order status. It checks `signature_key = SHA512(order_id + status_code + gross_amount + server_key)` and re-checks with the Status API.
  - The handler is idempotent.
  - `expiry` is set per method (D9).

### D9 · Reserve stock when the order is created — Accepted, 2026-11-04
- **Decision:**
  - Creating an order locks the variant rows (`SELECT … FOR UPDATE`, in a fixed ID order to avoid deadlocks), checks stock, decrements it, and writes `stock_movements(reason='reserve')`, all in one transaction.
  - If payment expires, fails or is cancelled, the stock is released with a `release` movement.
  - A worker job expires unpaid orders past their window as a backstop for missed webhooks.
- **Why:** two people buying the last pack of treats must not both succeed. Reserving at payment time instead would let a paid order fail for lack of stock.

### D10 · KiriminAja behind a `ShippingProvider` interface — Accepted, 2026-11-04; KiriminAja replaced RajaOngkir 2026-11-12
- **Decision:**
  - All shipping calls go through `app.integrations.shipping.ShippingProvider` (`destinations()`, `rates()`, `book_pickup()`, `track()`). `KiriminAjaProvider` is the only implementation for now.
  - KiriminAja API ([developer.kiriminaja.com](https://developer.kiriminaja.com)): coverage areas (province → city → district), shipping prices, pickup requests, AWB tracking, and a callback webhook. Auth is `Authorization: Bearer <key>`. The sandbox is `https://tdev.kiriminaja.com`; the key lives in `.env` as `KIRIMINAJA_API_KEY`.
  - Area IDs (customer addresses, the store's origin district) are **KiriminAja's** IDs.
  - The courier service → tier mapping (`sameday`, `nextday`, `regular`, `cargo`) is config, not code.
  - Webhook updates are handled like Midtrans (D8): idempotent, and never trusted on their own. Each one is re-checked with the tracking API before it changes an order.
  - **Webhook (built 2026-11-13):** `POST /api/v1/shipping/kiriminaja/webhook`, registered through the shop's own domain, so the frontend's `/api` proxy wakes a sleeping backend on Render. KiriminAja signs each event with `Authorization: Bearer <our API key>` and `User-Agent: KiriminAja-Push-Services`. The endpoint checks the key in constant time, is exempt from the Origin check (D30), answers `GET` for reachability checks, and logs each event to `shipping_notifications`. Only one callback URL is allowed per account.
  - **Order ID prefix:** KiriminAja order IDs are "a unique order ID with a string prefix", max 20 chars, and the registered prefix must be at least 3 characters. Ours are the D6 order numbers, so the prefix is `ORDER_NUMBER_PREFIX` (default `PSH`, giving `PSH-YYMMDD-XXXX`). The registered prefix and this setting must match.
  - **Environments:** sandbox `https://tdev.kiriminaja.com`, production `https://client.kiriminaja.com`. Sandbox allows 10 requests a minute.
- **Why:**
  - One account covers rates, pickup booking, tracking and status webhooks. RajaOngkir only quoted rates and tracked waybills, so the admin had to arrange every pickup by hand.
  - There's an official Python SDK on PyPI (`kiriminaja`). Use it only if it's maintained and typed well enough; otherwise call the API with `httpx`.
  - The interface keeps a future provider change (Biteship, back to RajaOngkir) contained.
- **Still to check when building (M4):**
  - Same-day and instant couriers: the docs mention instant shipments, but which services and routes are covered needs confirming against the client's account before promising the `sameday` tier.
  - Whether checkout books the pickup automatically after payment, or the admin books it from A4. Until the client decides, R17 stays as written (the admin enters the resi). See open question 9.
  - Whether the tracking API works for a resi from a parcel not booked through KiriminAja. If not, a hand-entered resi can't be tracked, which is another reason to book through it.
- **Rejected:** RajaOngkir (the original choice). No pickup booking and no status webhooks.

### D11 · Email marketing provider — Pending (client), 2026-11-04
- **Options:** Brevo (free for 300 emails a day, also handles transactional email) or Mailchimp.
- **Leaning:** Brevo, so one account covers order emails (R19) and newsletters (M8).

### D12 · Petly template is a visual reference only — Accepted, 2026-11-04
- **Decision:** the screenshots guide layout and mood. All components are built from scratch in Tailwind. No template HTML, CSS, images, logo or text is copied.
- **Why:**
  - The template is a commercial theme. Copying it without a license is a legal risk handed to the client.
  - Its markup wouldn't fit React components anyway.
  - The client's brand replaces Petly's.
- **If the client wants the exact template:** they buy the license and we port it. That's quoted separately.

### D13 · Tailwind CSS v4 for styling — Accepted, 2026-11-04
- **Decision:** Tailwind v4 with design tokens (colors, radii, fonts from requirements V1–V2) defined once in `app/styles/theme.css` via `@theme`. Use headless Radix primitives only where accessibility is hard to get right (dialog, dropdown, popover, tabs, accordion).
- **Why:**
  - Styling wasn't in the stack list, so pick the one Iwan already ships with (usednd-menu uses Tailwind v4).
  - Tokens make the client's rebrand a one-file change.

### D14 · Docker Compose layout — Accepted, 2026-11-04
- **Decision:** one `compose.yaml` for dev, plus `compose.prod.yaml` as an overlay. Services:

  | Service | Image / build | Role |
  |---|---|---|
  | `db` | `timescale/timescaledb:latest-pg17` (pin the exact tag) | Database, named volume |
  | `backend` | `./backend` (Python 3.14, uvicorn) | API on `:8000`. Runs `alembic upgrade head` on start in dev only |
  | `worker` | same image as backend, different command | Scheduled jobs (expire orders, refresh aggregates, send outbox emails) |
  | `frontend` | `./frontend` (Node 24) | React Router SSR server on `:3000` |
  | `minio` | `minio/minio` (dev only) | S3-compatible image storage |
  | `proxy` | `caddy` (prod) | HTTPS (automatic Let's Encrypt), routes `/api` → backend and everything else → frontend |
  | `backup` | small image with `pg_dump` + `rclone` (prod) | Nightly dump to off-site storage (N4) |

- **Why:**
  - One command boots everything (handover requirement N8).
  - The worker shares the backend image, so there's nothing extra to maintain.
  - There's no Redis. Jobs use APScheduler, and emails use an outbox table polled every 30 s, which is reliable enough at this size without another service.

### D15 · Backend runtime and tooling — Accepted, 2026-11-04
- **Decision:**
  - Python 3.14 (stdlib `uuid7`, D6), managed with **uv**.
  - Async FastAPI with async SQLAlchemy 2 over `asyncpg`.
  - SQLModel for table models and Pydantic v2 for request and response schemas.
  - Alembic for migrations.
  - Ruff for lint and format, Pyright strict for types, pytest for tests.
- **Why:** it's the stack Iwan listed, plus the standard tools that go with it.

### D16 · Money is an integer number of rupiah — Accepted, 2026-11-04
- **Decision:** every amount is a `BIGINT` of whole rupiah, and an `int` in Python and a `number` in TypeScript. Never use float or decimal math in the app. Percentage discounts round **down** to the rupiah.
- **Why:** IDR has no minor unit in practice, and Midtrans `gross_amount` must be an integer that exactly equals the sum of `item_details`.

### D17 · Auth: short JWT plus a rotating refresh cookie — Accepted, 2026-11-04
- **Decision:**
  - Login returns a 15-minute access token in the response body (kept in memory on the client) and sets a 30-day refresh token in an httpOnly, Secure, SameSite=Lax cookie scoped to `/api/v1/auth`.
  - Refresh tokens rotate on each use and are stored hashed, so a reused token revokes the whole family.
  - Passwords use Argon2id.
- **Why:** no tokens in `localStorage` where XSS could read them, and it still works with SSR and the generated client.

### D18 · Images in S3-compatible storage, resized on upload — Accepted, 2026-11-04
- **Decision:** admin uploads go to the backend, which uses Pillow to create WebP versions at 400, 800 and 1600 px wide and stores them in an S3-compatible bucket (MinIO in dev; Cloudflare R2 or a local provider in prod). The database stores only the keys.
- **Why:** fast images for N1, a stateless API for N5, and backups that don't depend on the server's disk.
- **Changed by D43:** production now keeps images on a persistent disk. The resizing and keys are unchanged, and S3 still works with `STORAGE_BACKEND=s3`.

### D19 · usednd-menu for the Menu Builder, Roles & Permissions and the admin sidebar — Accepted, 2026-11-04
- **Decision:** use Iwan's `usednd-menu` library for A13 (tree editor), A14 (RBAC table) and the admin sidebar (production `sidebar` with `visibleRoles`).
  - Menus are stored as the library's flat JSON in `menus(key, items jsonb, updated_at)`.
  - Node IDs are UUIDv7 via `generateId`.
- **Not used for the storefront header and footer.** Those are our own Tailwind components, server-rendered from the same JSON with `buildTree()`, because:
  - They must be server-rendered for SEO (D2).
  - They must match the brand design (V3, V5).
  - The library's Bootstrap-style navbar would add its CSS to every public page.
- **Install:** the packed `.tgz` is vendored in `frontend/vendor/` and installed with `file:`. The library repo is private and not on npm, and the client must receive all source (N8). The library is MIT-licensed, so shipping it inside the client's repo is fine.
- **Why:**
  - It's already built and tested (drag and drop with mouse, touch and keyboard, plus the RBAC model).
  - Building a second editor would waste the timeline.
- **Watch:**
  - Its React peer range was an exact `19.3.1`. That was loosened to `^19.0.0` on 2026-11-04 (usednd-menu D37). Vendor a tarball packed after that change.
  - It hasn't been tested on real phones yet. Admins use desktops mostly, so the risk is low.

### D20 · RBAC grants are enforced by the API, not just the sidebar — Accepted, 2026-11-04
- **Decision:**
  - Tables: `roles(id, name, is_system)`, `user_roles(user_id, role_id)`, `role_menu_permissions(role_id, node_id)`.
  - Each `admin` menu node's URL maps to a permission section (`/admin/orders` → `orders`), with the section list kept in `app.core.permissions.SECTIONS`.
  - Every admin router depends on `require_permission(section)`. It loads the user's roles and the granted node IDs, cached per request, and returns 403 if none grants that section.
  - The `admin` system role skips the check and can't be edited or deleted.
- **Why:** the usednd-menu table only controls what's shown. A staff member who types `/api/v1/admin/vouchers` must still be refused.
- **Consequence:** deleting a menu node in A13 revokes that section for every role except `admin`. The Menu Builder warns before deleting a node that has grants.
- **Replaces:** the fixed "Staff" role that requirements had listed as P2.

### D21 · Passwordless login: email + 6-digit code, no register page — Accepted, 2026-11-04
- **Decision:** every user logs in by entering their email, receiving a 6-digit code, and typing it into `/masuk`. That covers customers, staff and superadmins.
  - The first successful verify for a new email creates the customer account.
  - There's no register page, no password and no forgot-password flow.
  - Endpoints: `POST /api/v1/auth/code` (always `202`, so it can't be used to probe which emails exist) and `POST /api/v1/auth/verify` (issues the D17 tokens).
  - Code rules (full list in `CLAUDE.md` § Login):
    - `secrets` generation, HMAC-SHA256 storage keyed with `AUTH_CODE_SECRET`.
    - 10-minute expiry, single use, burned after 5 wrong tries.
    - Send limits per email and per IP.
- **Why:**
  - Iwan's call.
  - Fewer pages and no password database to leak.
  - It fits shoppers who mostly buy from a phone with their inbox open.
- **Supersedes:** the password parts of D17 (Argon2id hashing and a password login). D17's access token and rotating refresh cookie stay as they are.
- **Consequences:**
  - **Email delivery is now on the login path.** A transactional provider must be live before M3, which makes D11 urgent.
  - Dev compose adds **Mailpit** (SMTP catcher, UI `:8025`) next to the D14 services.
  - Changing an account's email needs a code sent to the new address.
  - A 6-digit code is only safe because of the attempt limit and short expiry, so tests must cover both.

### D22 · The first user is the SUPERADMIN named in `.env` — Accepted, 2026-11-04
- **Decision:** `SUPERADMIN_EMAIL` sets the very first user. On every backend start, `ensure_superadmin()` runs in the FastAPI lifespan. It normalises the email, upserts the user with `ON CONFLICT DO NOTHING` (safe with several workers) and makes sure they hold the `superadmin` system role.
  - It **only grants, never revokes.** A changed email adds a new superadmin, and the old one is removed by hand in A14. A warning lists any other superadmins.
  - Production refuses to start without a valid `SUPERADMIN_EMAIL`. Development and tests only warn.
  - The superadmin logs in with the D21 email code. There are no seeded passwords or credentials.
- **Why:**
  - Iwan's call.
  - The client controls who the owner is from their own server config, with no hard-coded email in the code or migrations.
  - It's idempotent, so restarts and redeploys are harmless.
- **Replaces:** the name of the built-in full-access role in D20 (`admin` → `superadmin`). The D20 enforcement model is unchanged.

### D23 · SeaweedFS replaces MinIO for dev object storage — Accepted, 2026-11-04
- **Decision:** the dev `s3` service is `chrislusf/seaweedfs:4.52` (S3 API on `:8333`). Production is unchanged: an external S3-compatible bucket such as Cloudflare R2 (D18).
- **Why:** the first real `docker compose up` failed because `minio/minio` no longer exists on Docker Hub (404, "pull access denied"), and `bitnami/minio` has no tags left. SeaweedFS is Apache-2.0, actively published, and speaks the S3 API, so the app's `ObjectStorage` code doesn't care which one it talks to.
- **Replaces:** "MinIO in dev" in D14 and D18.
- **Check in M2:** confirm that the `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` env vars create SeaweedFS's S3 identity, once the upload code exists.

### D24 · Excel export is built by the backend with openpyxl — Confirmed by Iwan, 2026-11-04
- **Decision:** every admin list that can be exported (A1, A3, A4, A6, A8, A9) has `GET /api/v1/admin/<key>/export.xlsx`. It takes the same filter params as the list endpoint, checks the same `require_permission("<key>")`, and streams the file with `openpyxl` in write-only mode. Limit: 50,000 rows, beyond which it returns `422 EXPORT_TOO_LARGE`.
- **Why:**
  - The filters, permissions and WIB date handling already live in the backend, so the export can't drift from what's on screen.
  - A browser-side library (SheetJS and similar) would have to download every page of data first, and it adds a large bundle to the admin.
  - Money is written as numbers with a rupiah format, so the client can sum and pivot in Excel.
- **Confirmed:** Iwan confirmed the backend + openpyxl approach on 2026-11-04.
- **Also:** each export is written to the activity log with its filters and row count (D27). The earlier `admin_audit_log` (writes only) is replaced by D27.

### D25 · The SUPERADMIN adds staff by email; there's no admin registration — Accepted, 2026-11-04
- **Decision:** only a SUPERADMIN can add staff, in `/admin/users`, by email plus at least one role. `users.staff_status` (`none`, `active`, `suspended`) is re-checked on every admin request. `/admin/masuk` sends a login code only to `active` staff, and gives every other email the same `202` and no email.
- **Why:**
  - Iwan's call, and it's the safer one. No public admin form means no request spam, no requests filed in someone else's name, and no "approved the wrong person" mistakes.
  - Managing staff is a hard-coded SUPERADMIN check, not an RBAC grant, so no role can tick itself into it.
  - Same `202` for every email keeps the D21 "no account probing" rule.
- **Considered and dropped (same day):** a public `/admin/daftar` request form with SUPERADMIN approve/reject. Iwan chose direct adding as safer.
- **Sessions are scoped too (built 2026-11-05):** codes and sessions carry `shop` or `admin`. Only an `admin` session from `/admin/masuk` opens the admin. This means a stolen or left-open shop session on a staff member's phone can't reach admin data.
- **Unchanged from D22:** this is how D22 described adding staff. D25 adds `staff_status`, suspension and the admin-only code rule.

### D26 · RBAC is (menu node × action), with Roles and Permissions as their own tables — Accepted, 2026-11-04
- **Decision:** `roles` (client-managed), `permissions` (6 seeded actions: `list`, `view`, `create`, `update`, `delete`, `export`), and `role_permissions(role_id, menu_node_id, permission_code)`. The usednd-menu RBAC table is shown **per role, with the actions as its columns**. Every admin route uses `require_permission("<key>", "<action>")`. Any action implies `list`.
- **Why:**
  - Iwan wants per-action control, not just "can see this menu".
  - The library's table takes any `{ id, label }[]` as columns and stores `{ [columnId]: nodeIds[] }`. So actions-as-columns works with **no library change and no second permission matrix** (D19 still holds).
  - Permissions are read-only because a new action does nothing until code checks it.
- **Replaces:** `role_menu_permissions` and the role-per-column layout in D19/D20. The D20 rule (the API enforces, the sidebar only hides) is unchanged.

### D27 · Every Admin Dashboard action is permission-gated and logged; the log is SUPERADMIN-only — Accepted, 2026-11-04
- **Decision:**
  - **Gated:** in every admin section, a user can only List, View Details, Create New, Update, Delete or Export (Excel) if one of their roles is granted that permission on that menu (D26). Otherwise the API returns `403` and the UI hides the control.
  - **Logged:** every admin request by any staff member or the SUPERADMIN, allowed or denied, plus admin logins, goes to `admin_activity_log`. Each row records the permission needed and whether it was granted, with before/after snapshots for Create, Update and Delete. Writes log in the same transaction as the change.
  - **Read-only log:** there's no API to edit or delete entries, and the backend connects as a non-owner role (`petshop_app`) with only `INSERT, SELECT` on it. Migrations and the retention job run as the owner. This means M5 splits `DATABASE_URL` (app) from `MIGRATION_DATABASE_URL` (owner).
  - **Viewable by the SUPERADMIN only** (hard-coded `require_superadmin()`, not an RBAC grant).
  - **Kept 18 months**, then dropped by a TimescaleDB retention policy. It's a hypertable, compressed after 30 days.
- **Why:**
  - Iwan's call. The owner must be able to answer "who changed this price, who cancelled this order, who exported the customer list", and see who tried something they weren't allowed to.
  - The SUPERADMIN is logged too. An owner's account can be shared or stolen, and a log with an exception isn't a log.
  - Only the SUPERADMIN sees it, because it shows every staff member's activity, IPs included.
  - It's append-only, time-ordered and grows fast, which is exactly what hypertables are for (D5).
- **Replaces:** `admin_audit_log` (writes only) from D24, and the earlier "2 years, viewable via RBAC".

### D28 · Admin charts use D3.js, rendered by React — Accepted, 2026-11-04
- **Decision:** A8, A9 and A12 charts are built with D3.js modules (`d3-scale`, `d3-shape`, `d3-axis`, `d3-array`, `d3-time`, `d3-format`) in our own components under `app/components/admin/charts/`. D3 computes scales, paths and ticks, and React renders the SVG. No other chart library.
- **Why:**
  - Iwan's call.
  - Full control over the look, so charts match the brand tokens instead of a library's theme.
  - Letting React own the DOM avoids D3 and React fighting over the same nodes, and keeps components testable.
  - It's admin only (client-rendered, D2), so it adds nothing to the storefront bundle. Import individual modules, not the whole `d3` package.
- **Cost:** tooltips, legends, resizing and accessibility are ours to build. Keep them in the shared chart components, and always show a table with the same numbers.

### D29 · The Admin Dashboard is the only source of storefront content — Accepted, 2026-11-04
- **Decision:** products, categories, prices, discounts, banners, blog, FAQ, static pages, store settings and menus are all entered in the admin and read live by the storefront through public API endpoints (R22). Nothing on the storefront is hard-coded except layout and UI labels in `app/i18n/id.ts`. Only published or active data is public. Admin-only data (customers, orders, payments, staff, reports, logs) never is.
- **Why:** Iwan's call. The client must be able to run the shop without a developer, and one set of tables shared by admin and public APIs means nothing gets out of sync.
- **How:** separate public and admin routers over the same services. SSR fetches per request with at most 60 s of shared cache, and admin saves invalidate public query keys. No rebuild to publish.

### D30 · Security baseline: HTTPS everywhere public, strict CORS, no string SQL, sanitised HTML + CSP — Accepted, 2026-11-04
- **Decision:**
  - **HTTPS:** Caddy terminates TLS for the frontend and the backend in production and staging (Let's Encrypt, HTTP→HTTPS redirect, HSTS). The containers publish no ports, and plain HTTP exists only on the internal Docker network. An optional `https` compose profile gives dev HTTPS (`tls internal`).
  - **CORS:** an exact origin allow-list from `CORS_ORIGINS`, with no wildcard or regex. Production refuses to start otherwise. An `Origin` check guards cookie and state-changing requests against CSRF.
  - **SQL injection:** SQLAlchemy/SQLModel expressions or `text()` with bound params only. Allow-listed sort and filter fields. Ruff `S608` is enforced. The app uses a least-privilege DB role (shared with D27).
  - **XSS:** React escaping, `react/no-danger` except in `<RichText>` and `<JsonLd>`. Rich text sanitised with `nh3` on save and DOMPurify on render. URL scheme allow-list. Nonce-based CSP from the SSR server. In-memory access token. Image-only re-encoded uploads. Autoescaped emails. Excel formula-injection guard.
- **Why:**
  - Iwan's call: the client takes payments and stores customer addresses, so these are launch requirements, not polish.
  - Terminating TLS at one proxy keeps certificates in one place with automatic renewal. Encrypting inside the Docker network adds certificate management for no real gain, since it never leaves the host.
  - CORS alone doesn't stop non-browser clients, so it's paired with auth, RBAC (D26) and an Origin check. Each layer covers a different attack.
  - Sanitising on save means bad HTML never reaches the database, and sanitising again on render covers anything stored before a rule changed.
- **Cost:** the CSP needs maintaining whenever a third-party script is added (GA4, Meta Pixel, Midtrans Snap). It ships report-only on staging first.

### D31 · Store branding lives in the database, versioned, applied as CSS variables — Accepted, 2026-11-04
- **Decision:** the Petshop brand (name, tagline, logos, favicon, share image, the 12 theme colours, two fonts and corner style) is stored in `brand_versions` (draft, published or archived JSONB, validated by `BrandData`) and edited in `/admin/branding` (A17). The storefront's root loader injects the published version as `:root` CSS variables in a nonce'd `<style>`. `theme.css` keeps the seeded defaults as a fallback.
- **Why:**
  - Iwan's call. The client must be able to rebrand without a developer or a redeploy (R22, D29).
  - Tailwind v4 compiles tokens into CSS variables, so overriding them at `:root` re-skins every component with no code change and no rebuild.
  - Draft → preview → publish plus version history means a bad change is one click to undo, and the live shop is never half-edited.
  - Fonts from an allow-list of self-hosted files keep the CSP strict (D30) and page speed predictable (N1). Free-text fonts or uploads would need third-party CSS or arbitrary files.
  - Strict hex validation and server-side WCAG checks stop CSS injection (D30) and unreadable colour choices (N3).
- **Trade-off:** logos can't be SVG (D30), so the client must supply a high-resolution PNG. Sanitised SVG could be added later if it's really needed.
- **Logo size (2026-11-07):** brand images check the 100 px minimum on the width only, because a wordmark can be wide and short. Other images still check the shortest side (D18).
- **Not covered:** product brands (R1) are a catalog field, not this.

### D32 · `AuditDep` is the unit of work for admin requests — Accepted, 2026-11-04
- **Decision:** every admin router is built with `admin_router()`, which adds a function-scoped yield dependency, `get_audit`, to each route. Admin services only `flush()`. On success the dependency adds the `admin_activity_log` row and commits once. On any exception it rolls back everything, then commits a row describing the refused (401/403/404) or failed (409/422/500) attempt, with `granted=false` for 401 and 403. Routers fill it with `audit.record(entity, id, before, after, **details)`, and only changed fields are kept.
- **Why:**
  - D27 needs every admin change logged in the same transaction as the change, and every refused attempt logged too.
  - One boundary per request means no service can commit half a change.
  - A function-scoped dependency runs before the response is sent and sees exceptions from the permission dependencies, so denials are logged without middleware or a second database connection.
- **Consequence:** admin services must never `commit()`. Public and auth services keep owning their own transactions.

### D33 · TipTap for admin rich text — Accepted, 2026-11-05
- **Decision:** product descriptions, blog posts, FAQ answers and pages are edited with TipTap (`@tiptap/react`, StarterKit, Link) in one component, `components/admin/RichText.tsx`. It stores HTML. The backend sanitises it with `nh3` on save whatever the editor sends (D30).
- **Why:** staff need bold, headings, lists and links without learning markup. `contentEditable` by hand relies on the deprecated `execCommand`. TipTap is MIT-licensed, and the client can maintain it (N8).
- **Cost:** it adds to the admin bundle only, since admin routes are split from the storefront.

### D34 · Render free plan for demos, with the app's own /api proxy — Accepted, 2026-11-05
- **Decision:** `render.yaml` runs a backend, a frontend and a Postgres database on Render's free plan, for demos and client previews. Production stays on D14 (compose + Caddy + TimescaleDB) unless this is revisited.
- **What Render forced:**
  - It builds one Dockerfile per service, not Compose, and has no build target option. So the backend's production stage comes last.
  - No Caddy, so the frontend forwards `/api/*` to FastAPI (`routes/api-proxy.ts`). The browser keeps one origin, which the refresh cookie and the Origin check (D30) rely on. `onrender.com` is a public suffix, so two services could not share a cookie.
  - Free services can't receive private network traffic, so `API_INTERNAL_URL` is the backend's public URL.
  - Free services have no pre-deploy step, so `render-start.sh` migrates before starting.
  - Free services can't use SMTP ports 25, 465 or 587, so email goes through Brevo on 2525.
- **TimescaleDB:** Render's extension lacks the Community features that compression, retention and continuous aggregates need. `TIMESCALE_ENABLED=false` skips the extension, and the migrations fall back to plain tables and views. Health no longer needs it in that mode. **This weakens D5 and D27:** nothing drops activity log rows after 18 months there.
- **Limits, all on the free plan:** the database expires after 30 days and is deleted after 14 more, with no backups. Services sleep after 15 idle minutes. There's no background worker, which M4 needs for expiring unpaid orders (D9). Don't put real customer data here.
- **Brevo:** with Authorized IPs on, Brevo refuses SMTP logins with `525 Unauthorized IP address` until Render's outbound ranges are allowed (service page, **Connect → Outbound**). Those ranges are shared with other Render services in the region. Admin login still answers 202 when this fails (no staff probing, D25), so the error only shows in the backend logs.
- **Known gap:** `--forwarded-allow-ips=*` trusts the first `X-Forwarded-For` entry, so a client can spoof it and dodge the per-IP login limit. The per-email limit still holds. Same open item as compose.prod.

### D35 · One set of form rules, keyed by API field path (N9) — Accepted, 2026-11-05
- **Decision:** each admin form's client rules live in `lib/admin/formRules.ts`, mirroring its Pydantic schema, and error keys are the API's field paths (`name`, `variants.0.sku`, `origin.postal_code`). `useFormErrors` shows client and API errors on the same field. The backend stays the real check.
- **Why here and not in each page:** there are 15 forms and the wording has to match N9 everywhere. It also makes the rules testable without rendering a page.
- **Toasts:** a mutation flagged `fieldErrors` doesn't toast validation or conflict errors, because the form shows them under the field. If an error has no field to land on, such as a rule across several fields, the form still toasts it, so it's never lost.
- **Limit:** the API error handler drops Pydantic's `ctx`, so a backend-only length error says "terlalu pendek" without the number. The client rules give the exact limit first, so this only shows if the two drift apart.


### D36 · Unpaid orders expire three ways, and QRIS/e-wallets get 15 minutes from their first charge — Accepted, 2026-11-13 (needs Iwan's review)
- **Decision:**
  - The Snap token and the order window are 24 hours (`PAYMENT_WINDOW_HOURS`). When Midtrans reports a *pending* QRIS, GoPay or ShopeePay charge, the order's `expires_at` shrinks to 15 minutes after that charge (`PAYMENT_WINDOW_INSTANT_MINUTES`).
  - The backstop (`services/payment_status.expire_due`) asks the Status API about each overdue order. Still pending: close it at Midtrans (`POST /v2/{order_id}/expire`), then expire it here and release stock and the voucher. No transaction at all: expire it. Settled: mark it paid, because the Status API is the same source the webhook trusts.
  - It runs three ways: the worker every minute (compose); `POST /api/v1/jobs/expire-orders` with `Authorization: Bearer <JOBS_SECRET>` for an outside scheduler; and lazily on shop requests (at most once a minute per process, plus the order page settling its own overdue order and checkout running it before refusing for stock).
  - A payment that settles after we closed the order is logged as `paid_after_close` and the order stays closed. Staff refund it in the Midtrans dashboard (A5 shows it).
  - **Added 2026-11-15:** an overdue order that never got a Snap token expires without asking Midtrans. The customer never had a way to pay, and Midtrans being unreachable or refusing our key is usually why there's no token, so asking would keep the stock locked forever.
  - **Added 2026-11-15:** opening the payment page of a pending order that has a Snap token (`POST /orders/{id}/payment`, also called when the Snap popup closes and by "Sudah bayar? Cek status") asks the Status API and applies the answer like a notification, at most every 10 s per order. On the demo a real GoPay payment settled while its notification never arrived; this is what keeps such an order from waiting until the backstop.
  - **Added 2026-11-15:** the Midtrans dashboard's "Test notification URL" sends made-up orders (`payment_notif_test_…`) that aren't signed with our key. They're logged as `test` and answered 200, so the dashboard test passes; anything else unsigned still gets 401.
- **Why:**
  - Snap has one `expiry` per token, and we don't know the method when the token is made, so the per-method window from R15 is enforced on our side.
  - The Render free plan has no worker (D34). Lazy sweeps keep stock honest whenever anyone uses the shop, and a free scheduler (cron-job.org, GitHub Actions) on the jobs endpoint covers quiet hours and wakes the backend through the shop's `/api` proxy.
- **Changes D8 slightly:** D8 says only the webhook changes order status. The backstop can also mark an order paid or expired, and it only acts on what the Status API says.
- **Still to check in the sandbox:** whether Midtrans already expires QRIS/GoPay/ShopeePay charges at 15 minutes by itself, and the exact answer of the expire endpoint for a settled order.

### D37 · Provider lookups are cached in Postgres, and both providers have fakes for local runs — Accepted, 2026-11-13
- **Decision:**
  - `shipping_cache` (key, JSONB, `expires_at`) holds KiriminAja coverage areas for 7 days and rate quotes for 6 hours (R16). Rates are keyed by origin, destination and cart weight rounded up to `SHIPPING_WEIGHT_BUCKET_GRAMS` (100 g), and one lookup covers every courier.
  - Tier mapping is config: `SHIPPING_TIER_GROUPS` maps KiriminAja's service groups (`same_day`, `one_day`, `next_day`, `regular`, `economy`, `cargo`) to our tiers, and `SHIPPING_TIER_OVERRIDES` maps `courier:SERVICE` to a tier or `hidden`.
  - `SHIPPING_PROVIDER=fake` and `PAYMENT_GATEWAY=fake` swap in made-up areas and prices and an in-memory Midtrans that signs its own notifications, so the whole flow runs locally through the real webhook code. Production refuses both.
  - `KIRIMINAJA_SANDBOX` and `MIDTRANS_SANDBOX` override the "sandbox unless production" rule, because the Render demo runs `APP_ENV=production` on sandbox accounts.
- **Why:** no Redis in the stack, Render's free services sleep and lose memory, and KiriminAja's sandbox allows 10 requests a minute. The fakes let the browser flow be tested without accounts in the client's name, which are still blocked.
- **Rejected:** an in-process cache (lost on every Render sleep and not shared by replicas).

### D38 · The server cart remembers the price a line was added at — Accepted, 2026-11-13
- **Decision:** `cart_items.price_seen` stores the price when the customer last added or changed a line. The cart shows "Harga berubah dari Rp …" while the current price differs (R8). Guests get fresh prices on every view but no change note, because the guest cart never stores prices (D7).
- **Why:** R8 asks for a message when a price changed, and the only honest baseline is what the customer saw when they chose the item.

### D39 · The apps enforce HTTPS, headers, CSP, client IP and abuse limits themselves, not only Caddy — Accepted, 2026-11-16
- **Decision:**
  - **Headers in the apps.** The SSR server is now `frontend/server.js` (Express + `@react-router/express`), replacing `react-router-serve`. It sets HSTS (over https), `nosniff`, `Referrer-Policy`, `Permissions-Policy`, `X-Frame-Options: DENY`, `Cross-Origin-Opener-Policy` and the CSP on every response. FastAPI's `SecurityHeadersMiddleware` does the same for API answers, with a deny-all CSP and `no-store` on credentialed calls. Caddy keeps its own copies in compose.prod.
  - **CSP nonce.** `server.js` makes a 128-bit nonce per request, passes it as load context, and `entry.server.tsx` puts it on React's and React Router's inline scripts (`<ServerRouter nonce>`, `renderToPipeableStream({nonce})`, `<Scripts>`, `<ScrollRestoration>`). `CSP_REPORT_ONLY=true` sends `Content-Security-Policy-Report-Only`; violations are logged from `/csp-report`. `IMAGE_ORIGINS` adds the S3/CDN host to `img-src`. GA4 and Meta aren't in the policy until M6 adds them.
  - **COOP is `same-origin-allow-popups`** on the storefront, not `same-origin` as CLAUDE.md first said: some Snap payment methods open a bank or e-wallet window that talks back to its opener. The API keeps `same-origin`.
  - **HTTPS redirect in the apps.** Behind a trusted proxy (`TRUST_PROXY` on the frontend, `CLIENT_IP_SOURCE` ≠ `peer` on the backend in production), a request the proxy marks `X-Forwarded-Proto: http` gets a `308` to https. Health checks are exempt. Render and Caddy already redirect at the edge; this covers misrouting.
  - **Client IP.** uvicorn runs with `--no-proxy-headers`; `app.core.proxy.ProxyMiddleware` decides. `CLIENT_IP_SOURCE=x-forwarded-for` takes the entry `TRUSTED_PROXY_HOPS` from the right (Caddy replaces X-Forwarded-For, so 1). `true-client-ip` reads Cloudflare's header on Render, because Render *appends* to X-Forwarded-For and its leftmost entry is client-written. On Render the browser's calls reach FastAPI through the frontend's /api proxy, so the proxy sends `X-Petshop-Client-IP` with `X-Petshop-Proxy-Secret: <PROXY_SECRET>`; without the right secret both are ignored. SSR calls send the secret alone and skip the per-IP limits. `PROXY_SECRET` (32+ chars) is required in production.
  - **Abuse limits.** Bodies are capped at 1 MiB (`MAX_BODY_BYTES`), multipart uploads under `/api/v1/admin/` at `UPLOAD_MAX_BYTES` + 64 KiB, and the /api proxy at 10 MiB + 64 KiB. Per-IP fixed windows in memory: checkout 10/10 min, order payment 20/10 min, checkout quotes 60/min, cart writes 120/min, addresses 30/min, code verify 30/10 min, refresh/logout 60/min, catalog reads 120/min, shipping lookups 60/min, each webhook 300/min, and all of /api 600/min. `429 RATE_LIMITED` with `retry_after` and `Retry-After`. Production refuses `RATE_LIMIT_ENABLED=false`.
  - **Least-privilege DB role (D27) stays open.** It needs `DATABASE_URL`/`MIGRATION_DATABASE_URL` split and grants in a migration, which is M5/M7 work for compose.prod. Render's default database user isn't a superuser and may hold CREATEROLE, but nobody has checked (no shell on the free plan) and the demo holds no real data and expires, so the demo keeps one owner user.
- **Why:**
  - Iwan's call, 2026-11-16: "cyber attacks have been very mean and intense". The Render demo sent none of the D30 headers, and the D34 gap let anyone dodge per-IP limits with a forged X-Forwarded-For.
  - Headers set by the app work on any host; relying on Caddy only covered one of two deployments.
  - In-memory limits cost nothing per request and need no Redis. compose.prod runs 2 workers, so a client can get up to twice the numbers there; good enough against floods. Limits that guard money or accounts (login codes, voucher guesses) stay in Postgres and are exact.
- **Cost:** another env var shared by two services (`PROXY_SECRET`, wired by `fromService` in render.yaml), and the CSP has to grow with every third party.
- **Replaces:** the D34 "known gap" on `--forwarded-allow-ips=*`, and CLAUDE.md's `--forwarded-allow-ips=<proxy network>` plan.

### D40 · Marketplace channels behind one interface, with our stock as the single source — Accepted where built, 2026-11-19 (interface, fake, stock flow, pricing, retention); real connectors still wait on open questions 11–14
- **Decision (proposed):**
  - Each platform (TikTok Shop, Shopee, Tokopedia, Blibli, Lazada) is a `MarketplaceChannel` in `app/integrations/marketplaces/`, like `ShippingProvider` (D10): `connect()`, `refresh_token()`, `orders(since)`, `push_stock(sku, qty)`, `listings()`. A fake for tests and local runs (D37).
  - **Our `stock` is the only stock** (D9). Platform sales come in as `stock_movements` (`marketplace_sale`), and the new balance is pushed out to the other platforms. Platform stock is never the source of truth.
  - **Pricing is calculated, never pushed.** R23 recommends prices, and the client changes listings themselves. Pushing prices automatically can come later.
  - **Fee rates are dated data** (platform, category, program, effective from), editable in A18, because platforms change them without notice.
  - **Retention is one setting** (`data_retention_years`, R25), validated against the longest product warranty and enforced by a monthly job.
- **Why:** one interface keeps five different APIs contained. A single stock pool is the only way to stop overselling across six channels.
- **Still to check before building:**
  - **API access:** each platform's partner or developer programme and approval time.
  - **Tokopedia's seller API:** Tokopedia is now run together with TikTok Shop, so its API may now be TikTok Shop's.
  - **Rate limits and webhooks:** which ones each platform offers.
  - **Minimum retention period:** what Indonesian tax rules require, from the client's accountant (open question 13).
  - **Timing:** whether this is P2 or launch (open question 11).
- **Built 2026-11-19** (branch `feat/marketplace`, details in D41): the interface with a fake only, the stock flow, the pricing calculator with dated rates, and the retention setting and job. Not built: real connectors, encrypted tokens and the authorisation callback (`docs/marketplace-connectors.md`), email reminders, and marketplace channels in the A8/A9 reports.

### D41 · How the marketplace features are built — Accepted, 2026-11-19 (refines D40)
- **Decision:**
  - **Integer maths for fees.** Percentages are basis points (`950` = 9.50 %). Each fee line rounds half up to the rupiah, which matches the real Shopee order in R23. `backward()` starts from `price = V + (N + F) / (1 − r)` and then steps to the lowest price whose forward breakdown reaches the payout, so caps and per-line rounding can't leave the seller a rupiah short. The percentage base is per fee set: price after the seller's voucher (Shopee) or the full price.
  - **The expected adjustment is covered by the price.** Biaya Penyesuaian is taken after the estimate. The recommendation targets the *final* payout, so a positive expected adjustment raises the price. It's 0 by default.
  - **Fee-set choice:** for each variant and platform, the newest set already in effect, preferring the variant's own category, then its parent, then "all categories". A rate change is a new set, not an edit.
  - **One table for listings and SKU mapping** (`marketplace_listings`): a platform SKU, optionally linked to our variant, with its listed price and listed stock. Unique per (platform, platform SKU) and per (variant, platform). A row made only to hold a listed price merges into the platform SKU's row when it's mapped.
  - **Oversold sales are recorded, not refused.** A platform sale we can't cover takes what's left and records the rest as `stock_short`, flagged in A19. The order already happened on the platform; refusing the import would lose it.
  - **Unmapped lines wait.** They hold no stock until the SKU is mapped, then take it in order date order.
  - **Sync is pull, then push.** Every connected platform is imported, then our balance goes to each mapped SKU whose listed stock differs. That also carries shop sales out without hooking `services/stock.py`. Each platform runs in its own savepoint (and commit, in the job), so one failing platform doesn't stop the others.
  - **Reorder point falls back** to the low-stock threshold, and forecasts use whole days rounded down, so reminders come early, not late.
  - **Retention removes, it doesn't anonymise.** Orders in a final status untouched for N years are deleted with their children; open orders never are. Continuous aggregates keep their anonymous daily totals. The activity log keeps its own 18 months. The job runs from the worker and from a JOBS_SECRET endpoint (D34, D36).
  - **Superadmin-only A20** uses a new hard-coded section, `settings`, not an RBAC grant (D25).
- **Why:** money stays integer (D16); the client can enter rates exactly as the platform's own payout breakdown shows them; one pool of stock is the point of R24, and a sale must never be lost because our numbers disagree with the platform's.
- **Open:** each platform's real fee rules (caps, which base, rounding) must be checked against real orders once the client answers open question 14.


### D42 · GA4 behind consent, plus first-party ad attribution stored on orders — Accepted, 2026-11-24
- **Numbering:** D39 is on `feat/security-hardening` (PR #6) and D41 on `feat/marketplace` (PR #7), neither merged yet. This is D42 so none of them collide.
- **Decision:**
  - **The measurement ID is server config, not admin data.** `GA_MEASUREMENT_ID` on the frontend service (Render, compose). The root loader validates it (`^G-[A-Z0-9]{4,20}$`) and hands it to the browser; empty or malformed means no gtag.js, no banner, nothing. The older "GA4 Measurement ID" field in A11 store settings is now read-only and unused.
  - **Storefront only.** `<StorefrontAnalytics>` is mounted by `routes/shop-layout.tsx`, so `/admin/*` never loads GA. Components call `lib/analytics.ts` (`track`, `trackPurchaseOnce`), never `gtag` directly.
  - **Basic Consent Mode v2.** gtag.js isn't loaded at all until "Terima". At that moment the shop pushes the consent defaults (all four signals *denied*), then updates `analytics_storage`, `ad_storage` and `ad_user_data` to granted. `ad_personalization` stays denied, because the shop doesn't do remarketing. "Tolak" loads nothing. Withdrawing later ("Pengaturan cookie" → "Tolak") updates consent to denied and deletes `_ga*` cookies. The choice is kept in `localStorage` (`petshop.consent.v1`).
  - **No inline snippet.** gtag.js is added by our bundled code (`document.createElement("script")`), so the CSP needs `https://www.googletagmanager.com` in `script-src` but no nonce for GA. If an inline snippet is ever added, it must carry the CSP nonce.
  - **`purchase` once per order:** on `/checkout/bayar/:orderId`, only for a paid status, only within 24 h of `paid_at`, and the order number is remembered in `localStorage` (last 50) so a reload sends nothing. `value` is the order total in rupiah incl. shipping, the same figure as A8 and A21; `shipping` and `coupon` (voucher code) are sent alongside.
  - **First-party attribution.** `lib/attribution.ts` keeps the first link with UTM tags or `gclid`/`fbclid`/`ttclid` for 30 days in `localStorage` (first touch wins), plus the landing path without its query string. Checkout sends it as `attribution`; the backend cleans it (lowercases source and medium, cuts lengths, drops control characters, malformed click IDs, unknown keys and touches older than 30 days or in the future) and **never refuses an order over it**. It's stored in `orders.utm_*`, `gclid`, `fbclid`, `ttclid`, `landing_path` and `attributed_at` (migration 0018), then cleared in the browser.
  - **Naming a channel:** `utm_source`/`utm_medium` when present; otherwise the click ID's network (`gclid` → google / cpc, `fbclid` → facebook / paid_social, `ttclid` → tiktok / paid_social); otherwise `(direct)` / `(none)`, like GA. The same rule lives in Python (order detail) and SQL (the report), in `services/attribution.py`.
  - **The A21 report reads `orders`, not the sales aggregates.** It groups paid orders (`PAID_STATUSES`; refunded orders drop out) by `paid_at` in a WIB range, using the new `ix_orders_paid_at` index. This is a deliberate exception to "reports read only the continuous aggregates" (D5): attribution is a per-order text label that `sales_events` doesn't carry, the volume is the shop's own orders (thousands, not millions), and copying three text columns into a hypertable and rebuilding both aggregates would cost more than it saves. The same 2-year cap applies.
  - **Menu:** migration 0018 adds "Sumber Iklan" (`/admin/reports/attribution`) under Laporan and copies the grants of the Penjualan node, so whoever sees sales reports sees it in the sidebar. The API itself only needs `reports:list`, like A8 and A9.
  - **Search log (A22).** The shop page posts each submitted search once to `POST /api/v1/catalog/search-log` (Origin-checked like every write, 30 per client per 10 minutes, then silently dropped). The server normalises the term, drops anything that looks like an email, phone or long number, counts the matching products itself and stores term + count + time in `search_events` (migration 0019; plain table, Render has no TimescaleDB). The rate-limit key is a hash of the client address, so neither table holds an IP. Logging is not done inside `GET /catalog/products`, because the search overlay calls it on every keystroke for suggestions and SSR + paging would count one search many times. The A22 report reads `search_events` directly (another small, non-money table outside D5's aggregates). It needs no consent for the same reason as the UTM capture: anonymous, aggregate, first-party.
  - **Organic keywords are Search Console's job.** Google no longer passes search terms to sites, so neither GA4 nor our log can see what people typed into Google. The owner links GA4 to Search Console (M3) and to Google Ads in GA4's admin; that's in `docs/ga4-setup.md`, not code.
- **Why consent isn't needed for UTM capture (UU PDP):** the tags describe the link, not the person: which ad, campaign and network. They stay in this browser until checkout, go only to our own server with an order the customer is placing anyway, are used only to count orders and revenue per ad for the owner, are never sent to third parties, never joined across devices or visits beyond the one 30-day touch, and never used to profile or target anyone. A click ID is an ad network's identifier, so we store it but never send it back to the network (no Conversions API, P2), and it's covered by the order's own retention (R25). That is necessary-for-the-service processing on a legitimate interest basis, not tracking. GA4, which sets identifiers and sends behaviour to Google, does need consent, so it waits for "Terima". The privacy policy should still mention both (open question 15).
- **Why first-party at all:** ad blockers, some browsers' tracking protection and privacy DNS block GA for part of the visitors (how many is unknown until we compare A21 with GA), and anyone who clicks "Tolak" is invisible to GA by design. The order table is the one place that sees every sale, so the owner's "which ad sells" answer comes from A21; GA4 is for traffic and funnels.
- **CSP: done on PR #6** (commit 6f7e4a8, `frontend/server/security.js`, `contentSecurityPolicy({ analytics })`, tested in `tests/serverSecurity.test.ts`). `server.js` adds Google's hosts only when `GA_MEASUREMENT_ID` holds a valid `G-` ID, so the policy is unchanged without GA. The hosts: `script-src` + `https://www.googletagmanager.com`; `connect-src` + `https://*.google-analytics.com https://*.analytics.google.com https://www.googletagmanager.com` (this covers `region1.google-analytics.com`, GA4's collection host today; list it explicitly if wildcards are dropped); `img-src` + `https://*.google-analytics.com https://www.googletagmanager.com`. No nonce for GA (see above). Run report-only on Render first (`CSP_REPORT_ONLY=true`) and check `/csp-report` for GA hosts before enforcing.
- **Rejected:**
  - *The A11 store-settings field as the ID source:* it would make dev databases and restored dumps send hits to the real property, and the owner sets Render env once anyway.
  - *Advanced Consent Mode (load gtag.js before consent, cookieless pings):* sends requests to Google before the visitor chose, which the UU PDP banner is meant to prevent.
  - *Last-touch attribution:* the owner asked "which ad brought them in"; last touch over-credits brand searches and retargeting.
  - *A `sales_events` column + aggregate rebuild for A21:* see above.
- **Not done:** Meta Pixel (M4) and `add_payment_info` (M2). Google Ads conversion import and Meta/TikTok Conversions API are P2.


### D43 · Images on a persistent disk (Render Disk / compose `media` volume) — Accepted, 2026-11-24
- **Numbering:** D41 is on `feat/marketplace` (PR #7, unmerged), so this is D43.
- **Decision:** production uses `STORAGE_BACKEND=local`. `LocalStorage` writes the WebP files (D18, unchanged) under `MEDIA_DIR=/var/data/media`, and the backend serves them at `/media` with `Cache-Control: public, max-age=31536000, immutable` and `Content-Disposition: inline` (`MediaFiles`). Every upload gets new keys, so a file never changes.
  - **Render:** `petshop-backend` moves to the Starter plan ($7/month; free services can't have a disk) with a 1 GB Render Disk `petshop-media` mounted at `/var/data/media` ($0.25/GB/month). Images load from `MEDIA_PUBLIC_URL=https://<backend>.onrender.com/media`, so the frontend's `IMAGE_ORIGINS` must be the backend's origin.
  - **Compose (prod):** a named `media` volume on the backend at the same path. Caddy sends `/media/*` to the backend, so images are same-origin (`MEDIA_PUBLIC_URL=https://DOMAIN/media`) and the CSP needs no extra image origin. The backup service tars the volume nightly, kept like the dumps.
  - **Permissions:** the image runs as `app` (uid 10001). Render mounts the disk root-owned, so the Render-only `prod` Docker stage starts as root and `render-start.sh` runs `chown app` on `MEDIA_DIR`, then drops to `app` with `setpriv` before migrating and serving. `HOME` is set to `/app` first: left at `/root`, asyncpg tries `/root/.postgresql/postgresql.crt` and the first deploy failed with `PermissionError` in `load_cert_chain`. Compose's fresh named volume copies the image's `/var/data/media` owner (`app`). The app checks at startup that `MEDIA_DIR` is writable and refuses to start if not.
  - **Settings guard:** in production, `local` needs an absolute `MEDIA_DIR` and a public https `MEDIA_PUBLIC_URL`, or the backend won't start.
- **Why:** Iwan prefers Render's own disk to a separate S3 provider. It costs $7.25/month in total, one bill, and the backend stops sleeping on the paid plan.
- **Costs and limits:**
  - **One instance:** a service with a disk can't scale out (N5).
  - **Deploys:** each deploy has a few seconds of downtime, because Render stops the old instance before starting the new one.
  - **Size:** the disk can grow but never shrink.
  - **Render backups:** daily snapshots, kept 7 days, restored only as a whole disk.
  - **Not on the CDN:** images come from the backend itself.
- **Moving off it:** set `STORAGE_BACKEND=s3` with `S3_*`, copy the files across keeping the same keys, and nothing in the database changes.
- **Existing images:** none on Render yet (uploads failed without S3), so nothing to migrate.

### D44 · Real marketplace connectors: one interface, OAuth with a single callback, tokens encrypted — Accepted, 2026-11-25
- **Decision:**
  - Connectors for **Shopee** (Open Platform v2), **TikTok Shop** (Partner API 202309), **Lazada** (Open Platform, Indonesia) and **Blibli** (Seller API) implement `MarketplaceChannel`. **Tokopedia** uses the TikTok Shop class and app: Tokopedia's own Open API was retired in 2025 and its shops are managed through TikTok Shop's APIs. A seller account with several shops picks them by `TIKTOK_SHOP_SHOP_CODE` / `TOKOPEDIA_SHOP_CODE`.
  - `MARKETPLACE_CHANNELS=none | fake | live`. With `live`, each platform turns on when its app keys are set. Production refuses `fake` and refuses `live` without `MARKETPLACE_TOKEN_KEY`.
  - **One callback URL for every OAuth platform**, `/api/v1/marketplace/callback`, through the shop's domain. The single-use `state` (hashed, 15 minutes, bound to the SUPERADMIN who started it) says which platform is coming back; Shopee carries it in the redirect URL because it doesn't echo `state`. TikTok Shop and Tokopedia share one app, so one registered URL is all they can have.
  - **Blibli has no OAuth:** the SUPERADMIN enters the seller's API Seller Key, checked with one call before it's stored.
  - **Secrets at rest are Fernet-encrypted** with `MARKETPLACE_TOKEN_KEY`; non-secret ids (shop id, cipher, seller code) are plain JSON. Tokens never appear in logs or API responses.
  - **Refresh:** before a sync when the access token ends within 10 minutes, and once when a platform refuses it; a second refusal marks the connection expired.
  - **Each connector maps the platform's fields in one `_parse_*` place**, and its tests use recorded responses, so a field the live API names differently is a one-line fix.
- **Why:** the client wants all five platforms; writing them behind the D40 interface now means the first approved app only needs keys and a sandbox check. One callback keeps registration simple and works with the shared TikTok/Tokopedia app.
- **Not verified:** none of the platforms has approved our app (open question 11), so nothing has run against a live API. Signing follows published client code (Blibli's own PHP client for Blibli); response field names, Lazada's sellable-stock call and all of Blibli's order/product/stock paths need the first sandbox run. Webhooks aren't used yet.

### D45 · Staff change their own email; only the `SUPERADMIN_EMAIL` account can't — Accepted, 2026-11-25
- **Decision:** on `/akun`, everyone changes their login email with a code sent to the new address (P9), except the account whose email is `SUPERADMIN_EMAIL`. That one is changed on the server.
  - For staff and other SUPERADMINs, the change revokes every admin refresh token (they sign in again at `/admin/masuk`) and writes `email_changed` to the activity log with the old and new address (D27). The old address gets the usual notice.
  - An admin access token already issued stays valid until it expires (15 minutes).
- **Why:** `ensure_superadmin()` re-creates `SUPERADMIN_EMAIL` with full access on every start (D22). If that account moved to another address, whoever holds the old inbox would get a SUPERADMIN back.
- **To change the main address:** set `SUPERADMIN_EMAIL`, restart, log in with it, then remove SUPERADMIN from the old account.


### D46 · Push notifications with standard Web Push (VAPID), one service worker, opt-in per device — Accepted, 2026-11-25
- **Decision:**
  - **Web Push, no vendor SDK.** The browser's Push API with VAPID keys; the backend signs and encrypts with `pywebpush`. Keys come from env: `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` (secret) and `VAPID_SUBJECT` (`mailto:` the store's address). Empty keys mean push is off: no opt-in buttons, and nothing is sent. The browser gets the public key from `GET /api/v1/push/config`.
  - **One service worker for the shop and the admin**, `/sw.js` at the frontend's root (scope `/`). It is served by the SSR server with `Cache-Control: no-cache`. It only handles `push` and `notificationclick`: it shows the notification and opens or focuses its URL. **No offline caching**, so pages stay server-rendered and fresh (D2).
  - **Subscriptions are per device:** `push_subscriptions(id, user_id, audience customer|staff, endpoint unique, p256dh, auth, device_label, categories jsonb, created_at, last_sent_at, failures)`. They're saved by `POST /api/v1/push/subscriptions`, which needs login, is Origin-checked and rate-limited. 404/410 from the push service deletes the row; 3 other failures in a row disable it. Logout deletes the device's row.
  - **Opt-in only after a click on our button.** `Notification.requestPermission()` is never called on load. Storefront: the card on P8 and the switches on `/akun`. Admin: A23. "Promo & info toko" is its own category, off by default (UU PDP consent for marketing).
  - **Who gets admin events is decided at send time** by the same RBAC check as the API (`list` on the event's section, D26). Suspended staff get nothing.
  - **Sending:** `services/push.py` `notify(user_ids | audience, event, payload)` runs after the commit: a FastAPI background task on Render (no worker), the worker queue in compose. TTL is 24 h for order and stock events and 30 min for the expiry reminder; urgency is `high` for new paid orders, `normal` otherwise. A send is never retried beyond what the push service does.
  - **Payload:** `{title, body, url, tag}` in Bahasa Indonesia, with the store logo as icon. Never a customer's name, email, phone or address; the order number, status and total are enough. `tag` collapses repeats (one notification per order).
  - **Broadcasts (A24):** `content` + `create` to write, at most one a day per customer, scheduled ones sent by the worker or a Render cron call to `/api/v1/jobs/push-broadcasts`. Each send is logged (D27) with its counts.
  - **CSP:** `worker-src 'self'` and `manifest-src 'self'`. Push services are called by the backend, not the page, so `connect-src` doesn't change.
  - **iOS:** push needs the site added to the Home Screen (iOS/iPadOS 16.4+). The manifest from A17 already has `display: standalone`, and the opt-in card explains the step on iOS Safari.
- **Why:** it's free, has no third party that sees who our customers are, works in every current browser, and both the shop and the admin are on one origin, so one worker serves both.
- **Rejected:**
  - **Firebase Cloud Messaging SDK:** extra Google JavaScript and a Firebase project, for what the standard API already does.
  - **OneSignal and similar:** subscriber data with a third party, and paid tiers.
  - **Native apps:** out of scope.
  - **An offline-caching PWA:** stale prices and stock.
- **Watch:** Safari and iOS limits, and browsers quietly revoking permission for sites that send too much. Keep staff events few and meaningful.
- **As built (2026-11-27, branch `feat/push-notifications`):**
  - "After the commit" is a **`push_outbox` table** written in the change's own transaction, plus an `after_commit` trigger (`PUSH_DELIVERY=background`, Render) or the worker polling it (`PUSH_DELIVERY=worker`, compose). Rows are claimed with `SKIP LOCKED` and sent once. Chosen over plain FastAPI `BackgroundTasks` because the hooks sit deep in services (webhook, stock, jobs) that have no request object, and a rolled-back change must send nothing.
  - **Endpoint allow-list:** only `fcm.googleapis.com`, `*.push.services.mozilla.com`, `*.notify.windows.com` and `*.push.apple.com`. The backend POSTs to whatever endpoint a browser gives it, so anything else is refused (SSRF).
  - **A23 has no RBAC key:** a new `SELF_SECTIONS` group (`notifikasi`) that every active staff member sees.
  - **One broadcast per WIB day** is a partial unique index, so a second one can't slip in even from two admins at once.
  - **Render:** a `petshop-push-alerts` cron every 10 minutes (reminders, unprocessed orders, reorder dates, expiring connections, scheduled broadcasts), plus the shop's lazy sweep. The reminder can be up to 10 minutes late with no shop traffic.

### D47 · GA4 page views come from enhanced measurement, not from our code — Accepted, 2026-11-25 (refines D42)
- **What we saw on the live site:** every page was counted twice. The shop's Google tag has enhanced measurement on, which sends a `page_view` on load and on every history change (marked `_ee=1`). Our code (D42) sent its own `page_view` on every route change as well. `send_page_view: false` in the config doesn't stop the enhanced-measurement one.
- **Decision:**
  - The storefront sends **no `page_view` of its own**. Enhanced measurement's page views, including "Page changes based on browser history events", **must stay on** in the GA4 web stream; turning them off would stop page views entirely. Its titles are right, because React Router updates `<title>` before GA reads it. Checked live: exactly one `page_view` per page, with the right URL and title.
  - **Ad tags after a late "Terima":** GA's automatic page view reads only the address bar. `page_location` and `campaign_*` in the config are ignored for it (both checked against the live tag). So on a fresh "Terima", `tagAddressBar()` puts this tab's ad tags back into the URL with `history.replaceState`, right before gtag.js loads. That's before GA's history listener exists, so it adds no extra page view, and the next navigation drops the tags. With consent already stored, GA saw the landing URL itself.
  - **The cookie-domain message stays on onrender.com.** The real tag ignores the page's `cookie_domain` (hostname or `none`) and first probes the top domain. On `*.onrender.com` that's a public suffix, so Firefox logs "Cookie _ga… has been rejected for invalid domain" before GA stores the cookie on the hostname. It's harmless, and it goes away on the shop's own domain. `cookie_domain` stays in the config as a best effort (PR #25).
- **The owner must check in GA:**
  - Enhanced measurement page views stay on.
  - **User-provided data collection is off.** The tag had automatic detection of emails, phones and addresses on, which contradicts D42's "no personal data to Google". That's a GA setting, not code. See `docs/ga4-setup.md`.

### D48 · One Belanja page for dog, cat and "both" products — Accepted, 2026-11-30 (changes P2, P4, P5, V3)
- **Context:** the storefront had three ways into the same catalog: "Belanja" (`/shop`) plus "Anjing" (`/anjing`) and "Kucing" (`/kucing`) in the header, and the A13 header menu pointed "Belanja" at `/belanja`, which didn't exist (404). The client wants one Belanja.
- **Decision:**
  - **P2 lives at `/belanja`**, the Indonesian slug the menu already used. It's the only shop page and sells `dog`, `cat` and `both` products.
  - **The pet is a filter, not a page:** Semua / Anjing / Kucing chips, `?jenis=dog|cat` in the URL. `both` products show under either pet (unchanged backend rule: `pet_type IN (pet, 'both')`).
  - **Old URLs answer 301:** `/shop` → `/belanja`, `/anjing` → `/belanja?jenis=dog`, `/kucing` → `/belanja?jenis=cat`. Other query params carry over, so old links, sent push URLs and search results keep working.
  - **Menus:** the header has one "Belanja" with no sub-items. Migration 0028 removes the seeded Anjing/Kucing sub-items from the header and points the footer's Anjing/Kucing links at the filtered shop. It only touches rows that still hold the seeded URLs, so staff edits in A13 stay.
  - **Home pet cards** (V6 item 2) and the footer link to the filtered shop. The sitemap lists `/belanja` only.
- **Why:** one place to shop is simpler for customers, and pages that differ only by a filter compete with each other in search.
- **Rejected:** keeping `/anjing` and `/kucing` as landing pages (the client asked for one Belanja), and keeping `/shop` (an English slug next to `/keranjang`, `/produk`, `/kontak`).

### D49 · Login: 5 wrong codes per minute per IP — Accepted, 2026-11-29 (refines D21, D39)
- **Context:** Iwan wants login capped at 5 wrong tries per minute. D39 allowed 30 code checks per 10 minutes per IP. The 5-wrong-tries burn (D21) only protects one code: someone can request a new code and keep guessing, or guess for many emails from one IP.
- **Decision:**
  - The `auth-verify` rule in `app/core/limits.py` is now **5 per 60 seconds per client IP, failures only**. It covers `POST /api/v1/auth/verify` for both the customer and admin scope.
  - Every attempt is counted when it arrives, so parallel guesses can't all slip past, and **refunded if the response is a success** (status < 400). A wrong, expired, burned or malformed code counts.
  - After 5 failures the IP gets `429 RATE_LIMITED` with `retry_after` and `Retry-After` for the rest of the minute, even with the right code.
  - The IP is the trusted client IP from `ProxyMiddleware` (D39). Limits on code *sending* stay in Postgres and don't change.
- **Why:** 5 a minute is plenty for someone mistyping a code and turns guessing across codes into a crawl. It reuses the existing limiter.
- **Trade-offs:** in memory per process like the rest of D39, so compose.prod's 2 workers allow up to 10. Shoppers behind one shared IP (office or carrier NAT) share the 5 failures.
- **Rejected:** SlowAPI. It would add a dependency and a second rate-limit mechanism for what one rule in `limits.py` already does, and it can't easily count only failures.

