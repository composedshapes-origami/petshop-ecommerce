# Petshop E-commerce

A direct-to-customer online shop for an Indonesian business that sells snacks, treats and supplies for **dogs and cats**. It has a mobile-first storefront and an admin dashboard. The point is to make the client less dependent on Shopee and Tokopedia: sell direct, own the customer list, and win repeat orders. The client also keeps selling on five marketplaces (TikTok Shop, Shopee, Tokopedia, Blibli, Lazada), so the admin prices for them and keeps one stock across all channels (R23–R25, D40, D41, M8: built against a fake platform; real connectors wait on open question 11). To see which ads (Meta, TikTok, Google) bring visitors and sales, the storefront runs GA4 behind a consent banner and stores each order's first-touch ad source itself (R26, D42).

Read these before writing code:

| File | What it holds |
|---|---|
| `requirements.md` | Every page and feature, with IDs (P*, R*, A*, M*, V*, N*). **The spec.** |
| `decisions.md` | Why the stack and architecture are what they are (D1–D44). Check it before changing anything structural. |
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
| Admin rich text | **TipTap** (`@tiptap/react`, StarterKit, Link) | One component, `components/admin/RichText.tsx`. The backend still sanitises with `nh3` (D30, D33) |
| Admin charts | **D3.js** (`d3` modules: scales, shapes, axes, time) | React renders the SVG, D3 only does the maths. Admin only (D28) |
| Admin menus + RBAC | **[usednd-menu](https://github.com/composedshapes-origami/usednd-menu)** (Iwan's library) | Menu Builder, Roles & Permissions table and admin sidebar. Vendored `.tgz`, see below (D19, D20) |
| Backend | **FastAPI** + **Pydantic 2** + **SQLModel** + **SQLAlchemy 2 (async, asyncpg)** + **Alembic** | Python 3.14, uv (D15) |
| Database | **TimescaleDB** (Postgres 17) | Plain tables for transactions, hypertables for time series (D5) |
| Primary keys | **UUIDv7** via `app.core.ids.new_id()` | Never `uuid4`. Orders also get a human number `PSH-YYMMDD-XXXX`, prefix from `ORDER_NUMBER_PREFIX` (D6) |
| Payments | **Midtrans Snap**: QRIS, credit card, virtual account, e-wallet | Only the webhook changes order status (D8) |
| Shipping | **KiriminAja** behind `ShippingProvider`: rates, pickup booking, tracking | Tiers: `sameday`, `nextday`, `regular`, `cargo` (R16, D10) |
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
   - The one other path is the expiry backstop for missed webhooks, which also acts only on the Status API (`services/payment_status.py`, D36).
5. **Hypertables and continuous aggregates are created in migrations by hand** (`op.execute`). Autogenerate won't see them (D5).
6. **No template copying.** Petly is a mood board. Build our own components, use the client's brand, and don't bring in its assets or text (D12).
7. **Scope is dogs and cats, products only.** No grooming, vet, adoption, events or app-download sections, even though the template has them (V6).
8. **SEO is a requirement, not a nice-to-have.** Every public route has `meta`, canonical and OG tags; product and article routes have JSON-LD; the sitemap is generated (M1).
9. **Secrets only in `.env`** (gitignored). Keep `.env.example` complete and up to date. Midtrans and KiriminAja run in sandbox mode unless `APP_ENV=production`.
10. **The UI is in Bahasa Indonesia** and the strings live in `app/i18n/id.ts`. Code, comments and commits are in English.
11. **No passwords anywhere.** Everyone logs in by email + 6-digit code (see below). There is no register page for anyone: customers sign up by their first code login, and staff are added by the SUPERADMIN (D25). Never add a password field or a "forgot password" flow (D21).
12. **The first user is the SUPERADMIN from `.env`.** It's the first account with Admin Dashboard access, and the only one that can add, suspend or remove other admin users. Never hard-code an admin email or seed an admin in a migration (D22, D25).
13. **Admin access = added by the SUPERADMIN + active + role + action.** Nobody can make themselves an admin. Every admin API call checks the user is active staff, then `(menu, action)` against their roles (D20, D25, D26).
14. **Everything added in the Admin Dashboard shows up in the shop** (R22). Exception: the GA4 ID is server config (`GA_MEASUREMENT_ID`), not the A11 field (D42). The storefront has no hard-coded catalog, banners, menus or page text. See "Admin data on the storefront".
15. **Security is part of done** (N2, D30). Frontend and backend are HTTPS only, CORS lets only our frontend in, all SQL is parameterised and all user content is escaped or sanitised. See "Security".

## Admin Dashboard (`/admin`, A1–A17)

**Status (2026-11-05):** A1–A17 are built, API and pages: `backend/app/api/v1/admin/` and `frontend/app/routes/admin/`. Every router uses `admin_router()`; every page is wrapped in `<Can>`, uses the kit in `app/components/admin/ui.tsx`, keeps filters in the URL with `useUrlFilters`, and has its strings in `app/i18n/admin.ts`. Checkout (P6–P8) is built since 2026-11-13, so real orders come from the shop; `python -m app.dev_seed` still fills a local database with demo orders.

One client-rendered route tree (D2) under `app/routes/admin/`, with its own layout: the usednd-menu sidebar, a top bar and the page. A customer who opens `/admin` gets a 404, not a login prompt (only `/admin/masuk` is public). Each section has a **permission key**. The sidebar node's `url` is `/admin/<key>`, the backend router is `api/v1/admin/<key>.py`, and every route in it depends on `require_permission("<key>", "<action>")` (D20, D26).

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
| A11 | Content | `/admin/content/*` | `content` | Banners, blog, FAQ, static pages, store settings (address, WhatsApp, social links, tracking IDs, the Beranda hero photo) |
| A17 | Store branding | `/admin/branding` | `branding` | Store name, tagline, logos, favicon, colours, fonts, corner style. Draft → preview → publish, version history (see "Store branding") |
| A13 | Menu Builder | `/admin/menus/:menuKey` | `menus` | usednd-menu tree editor (next section) |
| A14 | Roles & Permissions | `/admin/roles`, `/admin/permissions` | `roles` | Roles CRUD, the Permissions list, and the usednd-menu RBAC table (see "Roles, Permissions and RBAC") |
| A16 | Activity log | `/admin/activity` | **SUPERADMIN only** | Every staff action, the SUPERADMIN's included, kept 18 months, filterable and exportable. Read-only (D27) |
| A15 | Admin users | `/admin/users` | **SUPERADMIN only** | Add staff by email, assign roles, suspend, reactivate and remove staff (see "Admin access") |
| A18 | Marketplace pricing (R23) | `/admin/marketplace/pricing` | `marketplace` | Recommended selling price per variant and platform from HPP, target profit and the platform's dated fee rates, worked backwards, since fees are a % of the price. Breakdown like the platform's own |
| A19 | Marketplace channels & stock (R24) | `/admin/marketplace` | `marketplace` | Platform connections, daily orders per platform, one stock balance pushed to every platform, SKU mapping, reorder dates from sales speed and lead time |
| A20 | Data retention (R25) | `/admin/settings/retention` | **SUPERADMIN only** (section `settings`) | Keep business data at least N years. N can't be shorter than the longest product warranty. Changes are logged |
| A22 | Popular search terms (R26) | `/admin/reports/search-terms` | `reports` | Top storefront search terms and zero-result terms from the anonymous search log. Organic Google keywords are in Search Console, not here (D42) |
| A23 | Push notifications (R27) | `/admin/notifikasi` | every staff member, own settings only | Turn push on for this device, pick events (only sections they can List), own devices, "Kirim tes" (D46) |
| A24 | Push broadcasts (R27) | `/admin/content/push` | `content` | Promo or store notice to customers who turned on "Promo & info toko": compose, preview, send or schedule, max one a day, counts. Logged (D27) |
| A21 | Ad sources (R26) | `/admin/reports/attribution` | `reports` | Paid orders and revenue by first-touch source / medium / campaign for a WIB date range. Reads `orders`, not the aggregates (D42). A4 order detail shows the same source |

### Rules
- **Pages follow one pattern:** a list with URL-driven filters (`?status=paid&from=…`, so a reload or shared link keeps them), server-side pagination and sorting, and a detail or edit page. Filters live in the URL, not in Zustand.
- **Inventory never writes `stock` directly.** Quick edit, restock and order flows all go through `services/stock.py`, which locks the row and writes a `stock_movements` row with the reason, the user and a note (R4, D9). Movement history is that table.
- **Order status changes go through one transition table** in `services/orders.py`. Staff can't set `paid`. Only the Midtrans webhook can (D8). Cancelling an unpaid order releases stock. "Refunded" is marked by hand after the refund is done in the Midtrans dashboard, and it writes negative `sales_events` rows.
- **Payments is a monitor, not a control panel.** No buttons that change money. It shows what Midtrans told us, including signature failures and duplicate notifications.
- **Vouchers:** the same `services/vouchers.py` validates at checkout and computes the admin usage stats. Usage counts are locked with `FOR UPDATE`. A voucher that has been used can be deactivated but not deleted.
- **Reports read only the continuous aggregates** (`sales_daily`, `sales_by_variant_daily`), never a `GROUP BY` over `orders` (D5). The exceptions are A21, which groups paid orders by their attribution label, and A22, which reads the search log (D42). Dates are picked and shown in **WIB**, sent to the API as UTC. Today's numbers come from real-time aggregation, so they're live.
- **Excel export is generated by the backend** (D24): `GET /api/v1/admin/<key>/export.xlsx` takes the same query params as the list endpoint and streams the file with `openpyxl` in write-only mode. Money goes in as numbers with an `"Rp" #,##0` format, not text, so the client can sum it. File name: `<section>-<YYYYMMDD-HHmm>-WIB.xlsx`. Cap it at 50,000 rows and return `422 EXPORT_TOO_LARGE` beyond that.
- **Every staff activity is logged, the SUPERADMIN's included** (D27). See "Admin activity log" below.
- **Admin requests have one transaction boundary: `AuditDep`** (`app/core/audit.py`, D32). Every admin router is created with `admin_router()`, which wraps each route in it. Admin services only `flush()`. On success `AuditDep` adds the activity row and commits both together. On any error it rolls back, then commits a row recording the refused or failed attempt. Describe changes with `audit.record(entity, id, before=…, after=…)`. Never `commit()` inside an admin service.
- **Permission dependencies:** `require_permission("<key>", "<action>")` for RBAC sections, `require_superadmin("<section>", "<action>")` for `users`, `roles` and `activity`. Both run `require_admin` first: customers get 404, suspended staff 403. Keys live in `app/core/admin_sections.py`.
- **Export routes are registered first** (`admin/exports.py`), so `…/export.xlsx` never reaches a `/{id}` route.
- **Charts use D3.js** (D28) across A8, A9 and A12. Components live in `app/components/admin/charts/` (`LineChart`, `BarChart`, `ChartTooltip`). **React owns the DOM:** use `d3-scale`, `d3-shape`, `d3-axis` maths, `d3-time` and `d3-format` to compute paths and ticks, then render `<svg>` elements in JSX. Never let `d3.select()` mutate React-rendered nodes. Size charts with a `ResizeObserver` hook. Axis money labels go through `formatRupiah()` (short form, `Rp 1,2 jt`), and dates are shown in WIB. Every chart has a table of the same numbers beside or under it, and colours come from `theme.css` tokens.

- **Desktop first, mobile usable.** The storefront is mobile-first, but staff work on laptops. Admin tables must still scroll horizontally on a phone, and orders (A4) must be workable on one.
- **Every action is gated by its permission (D26, D27).** In every admin section, a staff member can only List, View Details, Create New (Add New), Update, Delete or Export (Excel) if one of their roles has been granted that permission on that menu. No grant means `403`, the button is hidden, and the attempt is still logged.

### Admin data on the storefront (R22)
Whatever staff add or change in the admin appears in the Petshop shop. The admin is the **only** source of storefront content.

| Added in | Shows up on the storefront |
|---|---|
| A1 Products, A3 Inventory | Shop, category, search and product pages (P3–P6): name, variants, prices, images, stock status, SEO fields |
| A2 Categories | Category pages, filters and the header dropdowns |
| A7 Discounts & vouchers | Sale prices and badges on product cards and pages; vouchers work at checkout. Codes are never listed publicly unless marked "show on shop" |
| A11 Content | Homepage hero photo, banners and promo blocks (on schedule), blog, FAQ, About, Shipping & Return, store name, WhatsApp, social links in the footer |
| A13 Menu Builder | Header and footer menus |
| A17 Store branding | Every page: logo, store name, colours, fonts, favicon, default share image, plus emails and the web manifest |

- **Only published data shows.** Products need `is_active` and at least one image and variant. Banners show within their schedule. Blog posts need `published_at` in the past. Drafts, deactivated and soft-deleted items never reach public APIs.
- **Public and admin APIs are separate.** The storefront reads `/api/v1/<resource>` (public schemas, no cost price, no internal notes). The admin writes to `/api/v1/admin/<resource>`. They share services and tables, so there's no copying or syncing step.
- **Changes appear on the next page load.** SSR pages fetch on every request, with `Cache-Control: public, max-age=0, s-maxage=60, stale-while-revalidate=300` at most. An admin save also invalidates the matching public React Query keys. No rebuild or redeploy is ever needed to show new data.
- **Admin-only data never appears in the shop:** customers, orders, payments, staff, roles, reports and the activity log.

### Beranda hero photo (A11)
Staff upload the photo in the hero of `/` from the **Beranda** panel of `/admin/content/settings`. It's one photo, not a schedule: scheduled hero *banners* (`placement=hero`) still exist in A11 but the homepage doesn't render them.

- **Storage:** `StoreSettingsData.home_hero_image` (media ID, default `null`) and `home_hero_alt` (≤ 200 chars, default "Anjing dan kucing peliharaan yang sehat dan bahagia") in the `store_settings` JSONB row. No migration: older rows get the defaults. `save_settings` checks the ID with `media.require_media(..., "hero")`.
- **Upload:** `POST /api/v1/admin/media` with `purpose=hero`, which needs `update` on `content` (the photo is saved with the settings). The photo must be at least **1200 × 500 px**; anything smaller is `422 IMAGE_TOO_SMALL`. Same pipeline as other images (D18, D30).
- **APIs:** `GET /api/v1/content/home` (public, `s-maxage=60`) returns `hero_image` as a full `MediaRead` (or `null`) and `hero_alt` (a blank alt falls back to the default). The admin settings responses return `home_hero_image` as a `MediaRead` beside `data`.
- **Deleting:** `media.usage()` counts `store_settings.data->>'home_hero_image'`, so the photo in use answers `409 MEDIA_IN_USE`.
- **Admin:** `components/admin/SingleImageField.tsx` (upload, thumbnail, Ganti, Hapus), the generic half of `BrandLogoField`. The shop changes after **Simpan**, and the change is in the activity log with before/after (D27).
- **Storefront:** `components/home/HeroPhoto.tsx`, server-rendered under the CTA: `srcset` from `srcSetOf`, `sizes`, the stored `width`/`height`, `fetchpriority="high"`, never lazy (it's the LCP image). It's cropped with `object-cover` to 4:3 on phones, 16:9 from `sm` and 21:9 from `lg`, so the subject belongs in the middle. With no photo the hero is exactly the plain one.
- **SSR rule:** a route's `useQuery` calls must sit *under* its `<HydrationBoundary>` (`Home` → `HomeSections`). A hook beside the boundary runs before it hydrates, and SSR renders that section empty.

### Admin activity log (D27)
- **What's logged:** every request a staff member or the SUPERADMIN makes to `/api/v1/admin/*`, allowed or denied, plus admin login events. Each row records which permission the request needed and whether the user's roles granted it. That covers:
  - **Auth:** code requested, login succeeded, code failed or locked, logout, refresh-token reuse.
  - **Reads:** List, View Details and Export (with the filters used and the row count for exports).
  - **Writes:** Create New, Update and Delete, with a `before` and `after` JSON snapshot of the changed fields.
  - **Staff and RBAC:** staff added, suspended, reactivated or removed, roles changed, role permissions changed, menu edited.
- **Where:** `admin_activity_log`, a **TimescaleDB hypertable** on `created_at` (D5): `id, created_at, user_id, user_email, role_names, ip, user_agent, request_id, menu_key, action` (one of the 6 permissions, or `login`, `logout`, …), `entity, entity_id, method, path, status_code, before, after, details`. Compressed after 30 days.
- **How:**
  - A `log_activity()` dependency runs on every admin router. It records reads and denied requests (`403`s are logged too) after the response.
  - Writes log **inside the same transaction** as the change, from the service, so a change can't happen without its log row and a failed change leaves none.
  - Never log codes, tokens, cookies or full customer addresses. Snapshots store only changed fields.
- **Nobody can edit or delete it, the SUPERADMIN included.** No update or delete endpoint exists. The backend runs as a **non-owner DB role** (`petshop_app`, created in a migration) that has only `INSERT, SELECT` on this table. Alembic and the TimescaleDB retention job run as the owner (`petshop`). A table owner can always delete rows, so the app must not connect as the owner.
- **Viewing: SUPERADMIN only.** `/admin/activity` is guarded by `require_superadmin()`, a hard-coded check like staff management (A15). It is **not** in the RBAC matrix, so no role can be granted it. The SUPERADMIN can list, view details and export (Excel) entries. Filter by staff member, action, menu, entity and date range in WIB.
- **Retention: 18 months.** A TimescaleDB retention policy (`add_retention_policy('admin_activity_log', INTERVAL '18 months')`) drops older chunks automatically. Set in the migration, not in `.env`.

## Marketplace channels and data retention (A18–A20, R23–R25, D40, D41)

**Built (2026-11-19, branch `feat/marketplace`)** against a fake platform only. Real connectors wait on open question 11 and each platform's API approval; `docs/marketplace-connectors.md` lists what each one needs. Fee rates, the retention period and the warranty per product are settings, not code, because open questions 12–14 are still open.

### A18 pricing (`/admin/marketplace/pricing`, key `marketplace`)
- **Rates are dated data:** `marketplace_fee_sets` (platform, name, category or all, seller program, `effective_from`, percentage base, rounding step) with `marketplace_fee_lines` (group, the platform's own label, fixed Rp, `percent_bp`, optional cap). A variant uses the newest set already in effect for its own category, then its parent, then "all categories". A rate change is a new set ("Salin jadi tarif baru"), so the old one stays as history.
- **Percentages are basis points** (`950` = 9.50 %), so all maths stays integer (D16). The UI types "9,5" and converts with `percentToBp()`.
- **The maths lives in `services/pricing_math.py`, pure:** `forward(price)` gives the breakdown, `backward(payout)` gives the lowest price whose final payout reaches it (`price = V + (N + F) / (1 − r)`, rounded up, then checked against `forward()`, caps included). Refuse `r ≥ 100 %` (`RATE_TOO_HIGH`). The rounding step is off by default. The expected adjustment (Biaya Penyesuaian) comes after the estimate and is covered by the price.
- **HPP is `ProductVariant.cost_price`.** No HPP gives `NO_COST_PRICE`, and no rate set gives `NO_FEE_SET`, shown per cell, never a guess.
- **Listed prices** live on `marketplace_listings`, refreshed from the platform on every sync when the connector sends one (staff can still type them). A listed price below the recommendation is flagged. Prices are never pushed to a platform (D40).
- The tests reproduce the real Shopee order in R23 in both directions. Keep them green.

### A19 channels and stock (`/admin/marketplace`, key `marketplace`)
- **`MarketplaceChannel`** (`integrations/marketplaces/`, D44): `authorize_url()`, `exchange()`, `refresh()`, `orders(since)`, `listings()`, `push_stock(target)`. Real connectors for Shopee, TikTok Shop (also Tokopedia, which moved onto TikTok Shop's API in 2025), Lazada and Blibli, plus the fake. `MARKETPLACE_CHANNELS=live` turns on each platform whose app keys are set; `fake` is local only; `none` (default) answers `422 MARKETPLACE_CONNECTOR_MISSING`. Setup: `docs/marketplace-connectors.md`.
- **Connecting is SUPERADMIN only.** OAuth platforms: a hashed single-use `state` (15 min) and a redirect to the platform, back to the one callback `GET /api/v1/marketplace/callback`, which logs the connection itself (no AuditDep there). Blibli: the seller's API key, checked with one call. Tokens and keys are stored **encrypted** with `MARKETPLACE_TOKEN_KEY` (`core/crypto.py`); never log or return them. Tokens are refreshed before they end and once on refusal; after that the connection shows expired.
- **Each connector keeps its response field names in `_parse_*` functions.** They are unverified against live platforms (Blibli's endpoints especially); fix them there.
- **Our stock is the only stock (D9).** `services/marketplace.py` imports orders into `marketplace_orders`/`marketplace_order_items`. Each mapped line takes stock through `services/stock.py` as a `marketplace_sale` movement with `marketplace_order_id`. A cancel or return gives it back. Never write `stock` here either. A sale we can't cover is recorded as `stock_short` (oversold) rather than driving stock below 0. A line for an unmapped platform SKU waits, and mapping the SKU takes the stock then. Each sync auto-maps a platform SKU equal to one of ours (trimmed, case-sensitive) unless that variant is already linked there or is at 0 while the platform still lists stock (`auto_map`). **"Buat produk dari <platform>"** (`POST …/listings/import-products`, needs `marketplace` update + `products` create) turns every unmapped SKU into a variant of a new **draft** product (one product per platform item; name and price from the platform, placeholder weight 1 kg) and maps it. Opening stock = platform stock + units of orders already waiting for that SKU, so after mapping takes them we equal the platform (`import_products`).
- **Sync = import every connected platform, then push our balance** to each mapped SKU whose listed stock differs (that covers shop sales too). It's idempotent, and a failing platform is recorded on its connection without stopping the others. It runs from the worker every 15 minutes, from `POST /api/v1/jobs/marketplace-sync` (JOBS_SECRET) on Render, and from the "Sinkronkan sekarang" button.
- **Replenishment:** `product_variants.reorder_point` (falls back to `low_stock_threshold`) and `lead_time_days`. The average daily sales over `marketplace_settings.sales_window_days` (28) across the shop (`sales_by_variant_daily`, D5) and platform orders give the date stock reaches the minimum; the reorder date is that minus the lead time. No sales means no date. Due ones (within `reminder_days`) show on the dashboard (A12).
- Daily sales per platform sit beside the shop's own (`sales_daily`). The marketplace side groups `marketplace_orders`, which is fine at this shop's size; move it to a continuous aggregate if it grows.

### A20 data retention (`/admin/settings/retention`, SUPERADMIN only)
- `data_retention.years` (default 10, open question 13) and `products.warranty_months` (0 = none) guard each other: N below the longest warranty (`RETENTION_BELOW_WARRANTY`) and a warranty longer than N (`WARRANTY_EXCEEDS_RETENTION`) are both refused. Changes go through `AuditDep` (D27).
- `services/retention.purge()` removes, older than N calendar years: orders in a final status untouched since then (items, payments, history and voucher redemptions cascade), Midtrans and KiriminAja notification logs, marketplace orders, stock movements and sales events. Open orders are never removed. **The activity log isn't touched** (its own 18 months, D27). It runs from the worker on the 1st at 03:30 WIB and from `POST /api/v1/jobs/data-retention` on Render.
- A new table with business data must be added to `retention._targets()`.

## Store branding (A17, D31)

**Built (2026-11-04):** backend (`brand_versions`, `/api/v1/brand`, `/api/v1/admin/branding/*`), storefront theming (`root.tsx` loader → `<BrandStyle>`, self-hosted fonts in `app/lib/brandFonts.ts`, `/manifest.webmanifest`), the `/admin/branding` page, and the logo and footer logo (2026-11-07, see "Brand logo upload"). **Not yet:** favicon and share image, emails (M3/M4), and activity logging (D27, M5). Admin access is superadmin-only until the D26 tables land.

The Petshop brand is **data, not code**. It's edited in `/admin/branding` and stored in the database, and the storefront reads it on every SSR request. `theme.css` keeps the defaults only, so the site still renders if the API is down. Not to be confused with **product brands** (R1, for example "Royal Canin"), which are a catalog field.

### What's editable
| Group | Fields | Rules |
|---|---|---|
| Identity | `store_name`, `tagline`, `legal_name` | Store name 2–60 chars. Used in the header alt text, `<title>` suffix, JSON-LD `Organization`, emails and the web manifest |
| Logos | `logo` (on light), `logo_inverse` (on the dark footer), `favicon` (square, ≥ 512 px), `og_image` (1200×630 default share image) | Uploaded through the image pipeline (D18): PNG, JPEG or WebP, re-encoded, **no SVG** (D30). The favicon is resized to 32, 180, 192 and 512 px |
| Colours | one hex per theme token: `navy-950`, `navy-900`, `navy-700`, `sun-400`, `sun-500`, `aqua-100`, `aqua-300`, `card`, `lavender`, `sage`, `ink`, `muted` | Admin labels are plain Indonesian ("Warna utama", "Warna aksen", …). Only `#rrggbb` is accepted |
| Fonts | `font_display`, `font_body` | Picked from an **allow-list** of self-hosted fonts in `frontend/public/fonts/` (Fredoka, Jost, Nunito, Quicksand, Poppins, Baloo 2, Plus Jakarta Sans, Inter). No free-text font names or uploaded font files |
| Shape | `radius` | `small`, `medium` or `large`, mapped to `--radius-card` |

### Storage
- **`brand_versions`**: `id, status (draft | published | archived), data JSONB, created_by, created_at, published_by, published_at`. `data` is validated by one Pydantic model, `BrandData`, on every write. At most one `draft` and exactly one `published` row exist at a time.
- **Seeded by migration** with today's `theme.css` values and the placeholder name, so the site looks the same until the client changes it. "Reset to default" creates a new draft from those seed values.
- Logos are `media` rows (D18) referenced by ID, never raw URLs.

### Brand logo upload
Staff upload `logo` and `logo_inverse` in `/admin/branding` (`components/admin/BrandLogoField.tsx`), and the shop shows them in the header and footer (`components/brand/BrandLogo.tsx`). Favicon and share image come later, because they need their own sizes.

- **Admin:** each logo has an upload button, a thumbnail, Replace and Remove. Uploading calls `POST /api/v1/admin/media` with `purpose=brand`, which needs `update` on `branding`, then puts the returned ID in the draft. The shop doesn't change until publish, and the preview panel and `?brand_preview=1` show the draft logos.
- **`BrandData`:** `logo` and `logo_inverse` are optional media IDs, defaulting to `null` so older `brand_versions` rows stay valid. `save_draft` checks them with `media.require_media(..., "brand")`.
- **APIs:** `GET /api/v1/brand` and the admin brand responses return each logo as a full `MediaRead` beside `data`, with URLs and dimensions. The storefront never builds S3 URLs itself.
- **Storefront:** the header renders `logo` and the footer renders `logo_inverse`, both server-rendered, with `alt` set to `store_name`, `srcset` from the stored sizes, and `width` and `height` to prevent layout shift. With no logo set, show `store_name` as text. Never put `logo` on the dark footer as a fallback.
- **Image rules:** same pipeline as other uploads: PNG, JPEG or WebP, no SVG (D30), re-encoded to WebP with transparency kept. `MIN_SIDE` (100 px) applies to the shortest side, but for `purpose=brand` only to the width, so a wide, short logo is accepted.
- **Deleting:** `media.usage()` counts `brand_versions` of every status, including archived ones, because "Pulihkan" can bring them back. A logo in any version answers `409 MEDIA_IN_USE`.
- **Logging and cache:** upload, publish and restore go through `AuditDep` (D27, D32). A new logo appears on the next page load (R22).
- **Storage:** uploads go to the Render Disk / compose `media` volume (`STORAGE_BACKEND=local`, D43). With `STORAGE_BACKEND=s3` and no working `S3_*` they fail with `503 STORAGE_UNAVAILABLE`.

### Flow in `/admin/branding`
1. **Edit the draft.** The form shows a live preview panel (header, product card, button, footer) using the same CSS variables. Saving needs `update` on `branding` (D26).
2. **Preview on the real shop.** "Pratinjau di toko" saves, then opens the storefront with `?brand_preview=1`. The SSR HTML is always the published brand, so caches never hold a draft. In the browser, a logged-in staff member with `view` on `branding` gets the draft from the admin API, and it's layered on top as a second `<style>` with a "Pratinjau draf" banner. For everyone else the parameter does nothing.
3. **Publish.** The draft becomes `published`, and the old published version becomes `archived`. The shop changes on the next page load (R22).
4. **History.** Every published version is listed with who published it and when. "Pulihkan" copies an old version into a new draft, and it then goes through publish like any other.
- Every save, publish and restore is in the activity log with before/after (D27).

### Rules
- **Colours go into a `<style>` tag, so validate strictly.** The backend accepts only `^#[0-9a-f]{6}$`, and the frontend re-checks before rendering. Anything else is a CSS-injection hole.
- **Contrast is checked on save (N3, WCAG 2.2 AA).** The backend refuses to **publish** (`422 BRAND_CONTRAST`, listing each failing pair and its ratio) if any of these is below 4.5:1: `ink` on white, `muted` on white, white on `navy-900` (primary buttons, footer), `navy-950` on `sun-400` (accent buttons), and `ink` on `card`. Drafts can be saved anyway, with warnings, so staff can experiment.
- **How the storefront applies it:**
  - `root.tsx`'s loader gets the brand from `GET /api/v1/brand` (public, `ETag`, `s-maxage=60`).
  - It renders `<style nonce>` with `:root { --color-navy-900: #…; --font-display: "…"; … }`. Tailwind v4 utilities read those CSS variables, so every component follows without any change.
  - It preloads only the two chosen font files.
  - **Never** build Tailwind classes from brand data, and never hard-code a colour or the store name in a component.
- **Favicon and manifest:** `<link rel="icon">` and `apple-touch-icon` URLs carry `?v=<version id>` so browsers refresh them. `/manifest.webmanifest` is a route generated from the brand (`name`, `short_name`, `theme_color` = `navy-900`, icons).
- **Emails** (D11) use the published logo, store name and `navy-900`/`sun-400` from the same record.
- **The admin dashboard keeps its own neutral theme.** Only the logo and store name appear in its top bar, so a bad colour choice can't make the admin unusable.
- **Fallback:** if the brand API fails during SSR, render with the `theme.css` defaults and log an error. Never return a 500 for a branding problem.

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

## Admin access: the SUPERADMIN adds staff by email (A15, D25)

Nobody registers for the Admin Dashboard. **The SUPERADMIN adds each staff member directly.** It's the safer option: no public form, no queue of requests to approve by mistake.

1. **The SUPERADMIN comes first.** `ensure_superadmin()` creates them from `.env` as active staff with the `superadmin` role (D22). Until they add someone, they're the only admin.
2. **Add staff: `/admin/users`, SUPERADMIN only.** Enter name, email and **at least one role**. The backend normalises the email, creates the user if needed (or reuses an existing customer account with that email), sets `users.staff_status = "active"` and writes `user_roles`. The new staff member gets an email: "You've been added to the {store} admin, log in at /admin/masuk". No password and no invite link. It's just a notice.
3. **Login: `/admin/masuk`, two steps, the same for every staff member and the SUPERADMIN.**
   - **Step 1, email:** the staff member enters the email the SUPERADMIN registered for them. `POST /api/v1/auth/code` with `scope: "admin"` sends a 6-digit code to that email, **only if it belongs to `active` staff** with at least one role. Everyone else (suspended, customers, unknown emails) gets the same `202` and the same "Kode dikirim" screen, but no email, so the form can't be used to probe accounts.
   - **Step 2, code:** they type the 6-digit code from the email. `POST /api/v1/auth/verify` with `scope: "admin"` checks it (same 10-minute, single-use, 5-tries rules as below), re-checks that the user is still active staff, issues the D17 tokens and redirects to `/admin` (or the `next` admin page).
   - An admin-scope verify **never creates a user.** Only the SUPERADMIN creates staff. Codes requested with `scope: "admin"` can't be used on the storefront's `/masuk`, and the other way round.
   - **The session has a scope too:** `scp` in the access token and `refresh_tokens.scope`, kept on refresh. Only an `admin` session opens the admin. Staff logged in on the shop get `403 ADMIN_LOGIN_REQUIRED` from the API and are sent to `/admin/masuk` by the layout; customers get a 404.
   - **The form can't reveal who is staff.** Ineligible emails still store a code row that nobody ever receives, so the resend wait and hourly limits behave the same. Admin emails go out in a background task after the response, so timing and SMTP errors say nothing either. A send failure is only logged.
   - Admin login events go to the activity log (D27): `login_code`, `login`, `login_failed`, `logout`, `token_reuse`. `granted=false` on `login_code` marks an email that isn't staff.
4. **Every admin request re-checks the status.** `require_admin()` runs before `require_permission`, so a suspension works on the next request, not when the token expires. Suspending also revokes the user's refresh tokens.

Rules:
- **Managing staff is not a permission.** It isn't in the RBAC matrix. Only the `superadmin` role can add, suspend, reactivate or remove staff and change their roles. That's a hard-coded check, not a grant, so nobody can tick themselves into it.
- **Removing staff** sets `staff_status = "none"` and deletes their `user_roles`. The user row stays, because orders and the activity log point to it. Their customer side keeps working.
- A SUPERADMIN can't suspend, remove or demote themselves, and there must always be at least one active SUPERADMIN.
- `staff_status` is separate from the customer account: `none` (customer only), `active`, `suspended`. Changes go through `services/staff.py` only, and each one is written to `admin_activity_log` (D27). Logging in on the storefront's `/masuk` never opens `/admin`.

## Roles, Permissions and RBAC (A14, D26)

RBAC is built from three tables. **The Roles and Permissions must exist before any access can be granted.**

| Table | What it holds | Who edits it |
|---|---|---|
| `roles` | `id, name, description, is_system`. The `superadmin` system role, plus the roles the client creates (for example "Gudang", "CS", "Finance"). | SUPERADMIN, in `/admin/roles`: create, rename, describe, delete. A role that still has users can't be deleted. |
| `permissions` | The 6 actions: `list` (List), `view` (View Details), `create` (Create New), `update` (Update), `delete` (Delete), `export` (Export), with labels and sort order. | **Seeded by migration, read-only in the UI** (`/admin/permissions` lists them). A new action only means something once code checks it, so adding one is a code change plus a migration. |
| `role_permissions` | `(role_id, menu_node_id, permission_code)`. One row per granted action on a menu or sub menu node. | SUPERADMIN, through the usednd-menu RBAC matrix. |

And `user_roles(user_id, role_id)` assigns roles to users (by the SUPERADMIN in `/admin/users`).

How the matrix works:
- **Pick a role**, then `/admin/roles/:roleId/access` renders the usednd-menu table with `roles = permissions` (the 6 actions as columns) and the `admin` menu tree as rows. The library's tri-state ticks work per action: ticking **Update** on "Katalog" grants Update on every sub menu under it.
- Save on `onChange`, debounced 500 ms, to `PUT /api/v1/admin/roles/{roleId}/permissions` with `{ list: [...], view: [...], ... }`. The backend stores only **terminal nodes** (leaves and childless parents). Parents are derived, so the stored form doesn't depend on how the tree is folded.
- **Dependencies are enforced on save:** `view`, `create`, `update`, `delete` and `export` all need `list` on the same node. The API adds `list` automatically and the UI shows it ticked.
- **A user's grants are the union of all their roles.** `GET /api/v1/auth/me` returns `permissions: { [menuKey]: action[] }` so the frontend can hide buttons (no "Hapus" button without `delete`, no "Export" without `export`). Hiding is for UX only. The API checks again.
- **Mapping actions to routes:** `GET` list → `list`; `GET /{id}` → `view`; `POST` → `create`; `PATCH/PUT` → `update`; `DELETE` → `delete`; `GET …/export.xlsx` → `export`. Odd actions map to the nearest one (changing an order status or restocking → `update`; cancelling an order → `update`, not `delete`).
- **Changing the menu tree:** a node deleted in the Menu Builder (A13) cascades its `role_permissions`. A new node starts with no grants for anyone except `superadmin`.

### Installing it
- The repo is private and not on npm, and the client must own every line of source (N8). So **vendor the packed build**: `frontend/vendor/usednd-menu-<version>.tgz`, with `"usednd-menu": "./vendor/usednd-menu-<version>.tgz"` in `package.json`. Pack from `Work & Projects/Side Projects/useDnd-menu`; the other copy under `Documents/workspace` lacks the peer-range fix. The frontend Dockerfile copies `vendor/` before `bun install`.
- To update it, run `bun run build && bun pm pack` in the library, replace the `.tgz`, bump the path and commit. **Re-pack before every update.** The old `0.1.0` tarball in the library folder is stale.
- It needs `react` / `react-dom` `^19.0.0` as peers. The old exact `19.3.1` pin was loosened in usednd-menu D37, so pack a version that includes that fix.
- Bugs in the library get fixed **in the library repo**, then re-vendored. Never patch files inside `node_modules` or the tarball.

## Login: email + 6-digit code, no passwords (D21)

There is **no password**, and **customers have no register page**. The same code flow works for customers, staff and the SUPERADMIN. Staff must be added by the SUPERADMIN first (D25):

1. **`/masuk` step 1:** the user enters their email. `POST /api/v1/auth/code` sends a 6-digit code.
2. **Step 2:** the user types the code. `POST /api/v1/auth/verify` checks it and logs them in, using the D17 tokens: a 15-minute access token plus the rotating refresh cookie.
3. **First successful verify for an unknown email creates the customer account.** That's the whole sign-up. Then cart merge (R12), then redirect to `next`.

### Rules for the code
- **Generation:** 6 digits from `secrets.randbelow(10**6)`, zero-padded. Never use `random`.
- **Storage:** only an HMAC-SHA256 of the code is stored, keyed with `AUTH_CODE_SECRET`, in `login_codes(id, email, code_hash, expires_at, attempts, consumed_at, ip, created_at)`. Never store or log the plain code. In development it shows up in Mailpit only.
- **Lifetime:** the code expires after **10 minutes** and works **once**. Requesting a new code invalidates the previous one for that email.
- **Wrong guesses:** after **5** wrong tries the code is burned and the user must request a new one. Compare with `hmac.compare_digest`.
- **Per-IP limit on wrong codes (D49):** `POST /api/v1/auth/verify` allows **5 failed attempts per minute per client IP**, shop and admin scope alike. The 6th gets `429 RATE_LIMITED` with `retry_after`, even with the right code. A successful verify is refunded, so it never counts. It's the `auth-verify` rule in `app/core/limits.py` (`failures_only=True`), no extra library. The burn rule protects one code; this one stops an IP guessing across new codes and emails.
- **Send limits:**
  - Per email: 1 code every 60 seconds, 5 per hour.
  - Per IP: 20 per hour.
  - Over the limit returns `429 RATE_LIMITED` with `retry_after`.
- **No account probing:** `/auth/code` always answers `202` with the same message, whether the email exists or not.
- **Normalisation:** emails are trimmed and lowercased before every lookup, insert and comparison. `users.email` is unique.
- **Who can reach the admin:** only `active` staff added by the SUPERADMIN, and only what their roles allow. Admin codes are sent only to active staff (D25). A customer who logs in never sees `/admin`, and the API checks with `require_admin` + `require_permission` (D20, D26).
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
- Staff are added by a SUPERADMIN in `/admin/users` by email, with at least one role. They then log in at `/admin/masuk` with a code like everyone else (D25).

## Security (N2, D30)

### HTTPS for the frontend and the backend
- **Production and staging are HTTPS only.** Caddy terminates TLS for both: `https://<domain>/` → frontend, `https://<domain>/api/*` → backend, with automatic Let's Encrypt certificates and renewal. Plain HTTP on `:80` only redirects to HTTPS (`308`). TLS 1.2 is the minimum (Caddy's default, TLS 1.3 preferred).
- **The backend and frontend are never exposed directly.** In `compose.prod.yaml` they publish no ports. They're reachable only through Caddy on the internal Docker network, which is the only place plain HTTP is allowed.
- **HSTS:** `Strict-Transport-Security: max-age=31536000; includeSubDomains`. Add `preload` only after the client confirms every subdomain is HTTPS.
- **Render demo (D34):** Render's edge terminates TLS and redirects HTTP for `*.onrender.com`. There's no Caddy, so the apps set every header themselves (D39).
- **The backend knows it's behind HTTPS (D39):** uvicorn runs with `--no-proxy-headers`, never `--forwarded-allow-ips=*` (that trusts the client-written leftmost X-Forwarded-For entry). `app.core.proxy.ProxyMiddleware` sets the client IP and scheme from `CLIENT_IP_SOURCE`: `peer` (dev), `x-forwarded-for` with `TRUSTED_PROXY_HOPS` counted from the right (Caddy: 1), or `true-client-ip` (Render's Cloudflare edge). The frontend's /api proxy sends `X-Petshop-Client-IP` + `X-Petshop-Proxy-Secret`; only the right `PROXY_SECRET` makes the backend trust it, and SSR calls with the secret alone skip the per-IP limits. In production a proxied plain-http request gets a `308` to https (not `/api/v1/health`).
- **Cookies:** the refresh cookie is `Secure; HttpOnly; SameSite=Lax; Path=/api/v1/auth` in every non-dev environment. Production refuses to start if `APP_URL` isn't `https://`, if `PROXY_SECRET` is under 32 chars, if a set `JOBS_SECRET` is under 32 chars, or with `RATE_LIMIT_ENABLED=false`.
- **Third parties:** the Midtrans notification URL, KiriminAja, SMTP (STARTTLS or TLS) and S3 are all called over HTTPS/TLS. `httpx` keeps certificate verification on, and `verify=False` is never allowed.
- **Dev:** plain `http://localhost` is fine by default. `docker compose --profile https up` adds Caddy with `tls internal` at `https://petshop.localhost:8443` for testing Secure cookies, CSP and Midtrans redirects like production.

### CORS: only our frontend can call the backend
- `CORSMiddleware` with an **exact allow-list** from `CORS_ORIGINS`. In production that's only `https://<domain>` (and `https://www.<domain>` only if it isn't just redirected). Never `"*"`, never `allow_origin_regex`, never reflect the request's `Origin`.
- `allow_credentials=True` (for the refresh cookie), `allow_methods=["GET","POST","PUT","PATCH","DELETE"]`, `allow_headers=["Authorization","Content-Type","X-Request-ID"]`, `max_age=600`.
- **Production refuses to start** if any origin is `*`, isn't `https://`, or contains `localhost`. This is the same `model_validator` that checks secrets.
- **CORS only stops browsers**, not `curl`, so it isn't the access control. Auth and `require_permission` are. On top of CORS:
  - **Origin check (CSRF):** every cookie-authenticated request (`/auth/refresh`, `/auth/logout`) and every state-changing request must carry an `Origin` header that's in `CORS_ORIGINS`, or it gets `403 BAD_ORIGIN`.
  - **Midtrans webhooks** are server-to-server, so CORS doesn't apply. They're trusted only through the `signature_key` check and a Status API re-check (D8).
  - **KiriminAja webhooks** (`POST /api/v1/shipping/kiriminaja/webhook`) are exempt from the Origin check too (`ORIGIN_EXEMPT_PATHS` in `main.py`). They must carry `Authorization: Bearer <KIRIMINAJA_API_KEY>`, compared with `hmac.compare_digest` (D10).
  - The Midtrans notification (`POST /api/v1/payments/midtrans/notification`) and the job endpoints (`POST /api/v1/jobs/expire-orders`, `/jobs/marketplace-sync`, `/jobs/data-retention`, `/jobs/push-alerts`, all `Authorization: Bearer <JOBS_SECRET>`) are in `ORIGIN_EXEMPT_PATHS` as well (D8, D36, R24, R25).
- Storefront and API share one origin in production (`/api` behind Caddy), so normal traffic never needs a CORS preflight. The allow-list is there to refuse every other site.

### SQL injection
- **Only SQLAlchemy/SQLModel expressions, always with bound parameters.** `select(Product).where(Product.slug == slug)`, never string-built SQL.
- **`text()` only with named binds** (`text("… WHERE id = :id").bindparams(id=…)`). Never put user input into SQL with an f-string, `%`, `.format()` or concatenation, and that includes `ORDER BY`, column names, `LIMIT` and `INTERVAL`.
- **Sort and filter fields come from allow-lists:** `SORTS = {"price": Product.price, "newest": Product.created_at}`. An unknown key returns `422`. A user string never becomes an identifier.
- **Search:** `ilike` with `%` and `_` escaped in the user's term (`escape="\\"`), or Postgres full-text with `plainto_tsquery(:q)`.
- **Least privilege:** the app connects as `petshop_app`, with no DDL, no superuser and only `INSERT, SELECT` on the activity log (D27). Only migrations run as the owner. **Not built yet** (M5/M7, compose.prod); the Render demo keeps one owner user (D39).
- **Ruff `S608`** (SQL built from strings) is on and must not be ignored. Tests send `' OR 1=1 --`, `'; DROP TABLE …` and similar payloads to every search, filter and sort parameter and expect normal results or `422`.

### XSS
- **React escapes by default. Keep it that way.** `dangerouslySetInnerHTML` is banned by ESLint (`no-restricted-syntax` in `eslint.config.js`) except inside `<RichHtml>`, `<JsonLd>` and `<BrandStyle>` (validated colours and fonts, D31):
  - `<RichHtml html>` (`components/ui/RichHtml.tsx`) renders blog, static page and product description HTML. That HTML is **sanitised on the backend when it's saved** with `nh3`, using an allow-list of tags and attributes (`p, h2–h4, ul, ol, li, a[href], strong, em, img[src alt], blockquote`). No `script`, `style`, `iframe`, event handlers or `style` attributes. The CSP blocks inline script on top. A second DOMPurify pass in the browser is planned but not built.
  - `<JsonLd>` serialises with `JSON.stringify` and escapes `<`, `>` and `&` as `\u003c` etc., so a product name can't close the `<script>` tag.
- **URLs from admin input** (menu items, banner links, social links) must be `https:`, `http:`, `mailto:`, `tel:` or a relative `/path`. This is validated in Pydantic and again at render, so `javascript:` and `data:` links are rejected.
- **Content-Security-Policy**, set by `frontend/server.js` with a per-request nonce (`server/security.js` builds it; `entry.server.tsx` puts the nonce on `<ServerRouter>`, React's streaming scripts, `<Scripts>` and `<ScrollRestoration>` via `lib/nonce.ts`). `react-router dev` sends none:
  `default-src 'self'; script-src 'self' 'nonce-…' https://app.midtrans.com https://app.sandbox.midtrans.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: <IMAGE_ORIGINS>; font-src 'self' data:; connect-src 'self' https://*.midtrans.com; worker-src 'self'; manifest-src 'self'; frame-src https://app.midtrans.com https://app.sandbox.midtrans.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests` (over https) `; report-uri /csp-report`.
  When `GA_MEASUREMENT_ID` is set the server adds GA4's hosts (`https://www.googletagmanager.com` to script-src, `https://*.google-analytics.com` and `https://*.analytics.google.com` to img-src/connect-src, D42). Meta (`https://connect.facebook.net`, `https://www.facebook.com`) is added when its pixel ships. `CSP_REPORT_ONLY=true` ships it as `Content-Security-Policy-Report-Only` (the Render demo starts there); `/csp-report` logs violations. Add any new third party to the CSP deliberately, and set `IMAGE_ORIGINS` to wherever images come from when they aren't same-origin: the backend's origin on Render (`/media`, D43), or an S3/CDN origin.
  Checkout (P8) injects Midtrans `snap.js` at runtime (`lib/snap.ts`, only from `app.midtrans.com` or `app.sandbox.midtrans.com`), so the CSP nonce can't cover it: keep those two hosts in `script-src`, `https://*.midtrans.com` in `connect-src` and both in `frame-src`. Snap renders inside its own iframe, so its images don't need `img-src`.
- **Other headers**, set by both apps (and Caddy in compose.prod, D39): `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, `X-Frame-Options: DENY`, HSTS over https. COOP is `same-origin-allow-popups` on the storefront (Snap's bank windows) and `same-origin` on the API. The API also sends `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` and `Cache-Control: no-store` on credentialed calls.

### Abuse limits (D39)
- **Body caps:** 1 MiB by default (`MAX_BODY_BYTES`), multipart uploads under `/api/v1/admin/` get `UPLOAD_MAX_BYTES` + 64 KiB, the /api proxy refuses anything over 10 MiB + 64 KiB. `413 BODY_TOO_LARGE`.
- **Per-IP rate limits** (`app/core/limits.py`, in memory per process): checkout, order payment, checkout quotes, cart and address writes, wrong login codes (5/min, failures only, D49), refresh/logout, catalog reads, shipping lookups, each webhook, and 600/min across all of /api. `429 RATE_LIMITED` with `retry_after` and `Retry-After`. Add a rule there for any new expensive or abusable endpoint. Login-code and voucher limits stay in Postgres (exact, shared).
- **Tokens never live in `localStorage`.** The access token is in memory (Zustand session store) and the refresh token is an httpOnly cookie, so an XSS bug can't read a long-lived credential.
- **Uploads:** images are re-encoded with Pillow to WebP/AVIF and JPEG. SVG, HTML and anything else is rejected, and the original file is never served. Stored files get a fixed `Content-Type` and `Content-Disposition: inline` (S3 objects and `/media` alike, D43).
- **Emails:** Jinja2 templates with `autoescape=True`. Order notes, names and addresses are escaped.
- **Excel exports (formula injection):** a cell whose text starts with `=`, `+`, `-`, `@`, tab or carriage return gets a leading `'`, so a customer named `=HYPERLINK(…)` can't run in the client's Excel (D24).

### Checks
- CI runs `uv run pip-audit --strict` (any finding fails; PyPI has no severity) and `bun audit --audit-level=high` on every push, PR and weekly on main.
- Before launch: an OWASP ZAP baseline scan against staging, plus a manual check of the headers, the CSP and the CORS refusals (`curl -H "Origin: https://evil.example"` must get no `Access-Control-Allow-Origin`).

## Analytics and ad attribution (R26, M2, D42)

- **GA4, storefront only.** `GA_MEASUREMENT_ID` (frontend env: Render, compose) → `root.tsx` loader (`gaIdFrom()` validates `G-…`) → `<StorefrontAnalytics>` in `routes/shop-layout.tsx`. Empty = no gtag.js, no banner. Admin pages never mount it. Owner set-up: `docs/ga4-setup.md`.
- **Consent first (UU PDP).** Banner "Terima" / "Tolak". gtag.js is added from our bundle only after "Terima", with Consent Mode v2 defaults pushed as denied first, then analytics and ad measurement granted (`ad_personalization` stays denied). "Pengaturan cookie" in the footer asks again. Never load gtag.js, set `_ga` cookies or call Google before consent.
- **Events go through `lib/analytics.ts`** (`track()`, `trackPurchaseOnce()`), never `gtag` directly. **Page views are GA's own** (enhanced measurement, on load and on every history change); never send `page_view` from our code, or every page counts twice (D47). Our events: `view_item` (product page), `add_to_cart`, `begin_checkout` (checkout page), `purchase` (payment page, paid only, once per order, within 24 h of payment). Items carry catalog data only. **Never send names, emails, phones, addresses or user IDs to GA.**
- **First-party attribution (`lib/attribution.ts`).** First link with `utm_*` or `gclid`/`fbclid`/`ttclid` wins for 30 days, kept in `localStorage`, sent as `attribution` with `POST /checkout`, cleaned by `schemas/attribution.py` (never refused), stored on `orders` (migration 0018), cleared after the order. No consent needed (D42 explains why); don't use it for anything but per-order reporting.
- **Search:** the shop page sends one `search` event (`search_term`) per submitted term and posts it to `POST /api/v1/catalog/search-log` (term + server-side result count, no user or IP, `search_events`, migration 0019). Never log from `GET /catalog/products`: the suggestions box calls it per keystroke. `searchTermOf()` / `search_log.normalize()` drop anything that looks like an email or phone.
- **CSP:** no inline GA snippet, so GA needs hosts, not a nonce: `script-src https://www.googletagmanager.com`, `connect-src https://*.google-analytics.com https://*.analytics.google.com https://www.googletagmanager.com`, `img-src https://*.google-analytics.com https://www.googletagmanager.com`. `server/security.js` on PR #6 (D39) adds them only when `GA_MEASUREMENT_ID` is set (D42).

## Push notifications (R27, D46)

- **Standard Web Push, no SDK.** `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` and `VAPID_SUBJECT` on the backend. With no keys, push is off and the opt-in UI is hidden. The browser reads the public key from `GET /api/v1/push/config`, never from a build-time constant.
- **One service worker:** `frontend/public/sw.js` at scope `/`, for both the shop and the admin. It handles `push` and `notificationclick` only. No offline caching, and no `fetch` handler.
- **Never prompt on load.** `Notification.requestPermission()` runs only from a click on our own button: the P8 card, `/akun` → Notifikasi, or A23. Handle `denied` by showing "Diblokir di browser" with how to unblock. On iOS Safari outside a Home Screen app, explain "Add to Home Screen" instead.
- **Subscriptions:** `POST`/`DELETE /api/v1/push/subscriptions` (login required, Origin-checked, rate-limited) store one row per device with its categories. Logout deletes the device's row. 404/410 from the push service deletes it.
- **Sending goes through `services/push.py` only,** after the commit. Hooks only *queue*: `notify_users()` / `notify_staff()` add a `push_outbox` row in the caller's transaction, so a rolled-back change sends nothing. Then `deliver_pending()` claims rows (`FOR UPDATE SKIP LOCKED`), sends each once with `pywebpush` and never retries. `PUSH_DELIVERY=background` (Render): an `after_commit` listener starts it as a task in the API process. `PUSH_DELIVERY=worker` (compose): the worker polls every 10 s. TTL 24 h (30 min for the reminder), urgency `high` for new paid orders and the reminder. 404/410 deletes the row; 3 failures in a row disable it until the browser subscribes again. Only known push-service hosts are accepted as endpoints (no requests to internal hosts). Hook points:
  - **Order transitions** in `services/orders.py` `_move()`: paid (+ staff "Pesanan baru"), shipped, delivered, expired.
  - **The 30-minute reminder:** `remind_expiring()`, run by `expire_due()` (worker, `/jobs/expire-orders`, the shop's lazy sweep) and by `/jobs/push-alerts`. Once per order (`push_alert_marks`). Skipped for QRIS/e-wallets (15-minute window).
  - **Low stock** in `services/stock.py`: only when a decrease crosses `low_stock_threshold`.
  - **Marketplace sync failure** (once a day per platform) and **connections expiring within 3 days**.
  - **Reorder date reached** (R24), checked hourly.
  - **The contact form** (no name, email or text in the push).
  - **Midtrans bad signature** (at most one alert an hour).
  - **Paid but not processed** after `PUSH_UNPROCESSED_HOURS` (default 4), once per order.
- **Time-based alerts run from `run_alerts()`:** worker every minute, `POST /api/v1/jobs/push-alerts` (Render cron `petshop-push-alerts`, every 10 minutes), and the lazy sweep. On Render the reminder lands 20–30 minutes before expiry, or as soon as a shop request comes in.
- **A23** is section key `notifikasi` in `SELF_SECTIONS` (`core/admin_sections.py`): every active staff member sees it in the sidebar, it has no grants and isn't in the RBAC matrix. Its API is `/api/v1/admin/notifikasi/{events,test}`; saving a device is `POST /push/subscriptions` with `audience: staff` (needs an admin session). A browser used for the shop and the admin keeps one row; each side only changes its own categories.
- **A24** is `/api/v1/admin/content/push` (`content` list/create/update). One broadcast per WIB day (partial unique index on `send_day`, cancelled ones excluded). Scheduled ones go out from `run_alerts()`. The send is logged to the activity log with its counts. `PUSH_BROADCASTS_ENABLED=false` (open question 17) refuses A24 and hides the customer "Promo" switch.
- **Staff events are filtered by RBAC at send time:** `list` on `orders`, `inventory`, `marketplace`, `content` or `payments` (D26). Customers only ever get their own orders, plus promos if they opted in.
- **Payload** `{title, body, url, tag}` in Bahasa Indonesia, with no names, emails, phones or addresses. `tag` is per order or per event, so repeats replace each other.
- **Email stays:** R19 emails go out whether or not push is on.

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

- Iwan is strongest in React and FastAPI. Explain anything TimescaleDB-specific, or anything about Midtrans or KiriminAja, in plain words when you add it.
- Commit after each working step, using Conventional Commits with `Refs: R12, D7` in the body.
- Don't email, message or deploy anything to the client without Iwan's yes.
- When a requirement is unclear, check "Open questions" in `requirements.md`. If it's not there, add it and ask. Don't guess on money, shipping or payment behaviour.
- At the end of every session, update `project_status.md` (what changed, what checks pass, what's next) and add a `decisions.md` entry for any structural choice.
