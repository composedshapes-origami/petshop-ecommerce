# Petshop E-commerce: status

**As of:** 2026-11-19.

**In one line:** M0, the email-code login, store branding (A17), the **whole Admin Dashboard (A1–A17)**, the storefront catalog and now **cart → checkout → payment (P6–P8)** are built and tested against fakes. The real Midtrans and KiriminAja sandboxes haven't been tried yet (no keys locally). CI passes on GitHub (private repo `composedshapes-origami/petshop-ecommerce`). The bid still hasn't been sent (proposal: `Work & Projects/Proposals/2026-11-04 - Petshop E-commerce Website.md`).

## Blockers

| What | Waiting on | Blocks |
|---|---|---|
| Bid accepted + 30% deposit | Client | M1 onwards (M0 was built ahead) |
| Add Iwan's user to the `docker` group | Iwan | Claude running and debugging the stack itself. For now Iwan starts it with `sudo` |
| D11: transactional email provider (Brevo or Mailchimp) | Client | **M3 login** (D21: no email, no login), R19, M8 |
| SUPERADMIN email (open question 10) | Client | Production start (D22) |
| Open questions 1–8 in `requirements.md` §12 | Client | Product import, design; Q1 origin answered (Cakung, Jakarta Timur), warehouse count still open |
| Midtrans and KiriminAja sandbox accounts (in the client's name) | Client | M4 |
| Render demo: an S3 bucket (`S3_*`) (D34) | Iwan | Image uploads on Render. The site is live at https://petshop-frontend-ei1r.onrender.com (backend https://petshop-backend-0qpm.onrender.com), and admin login by emailed code works. The free database expires 30 days after 2026-11-05 |
| Laptop disk is full (4 GB free of 461 GB), which made SeaweedFS refuse uploads | Iwan: free disk space, then recreate `s3` (compose now reserves only 256 MiB) | Real uploads in Docker dev. `STORAGE_BACKEND=local` works meanwhile |

## Milestones (12-week plan from the proposal)

| # | Milestone | Weeks | Covers | Status |
|---|---|---|---|---|
| M0 | Scaffold: compose, backend app factory, uuid7 ids, Alembic + TimescaleDB, RR7 frontend, `api:gen`, CI (lint, types, tests) | 1 | D3, D6, D14, D15 | Done. Docker stack and CI verified |
| M1 | Design in Figma: tokens, mobile + desktop for P1–P19, admin shell. Client approval = payment milestone 2 | 1–2 | V1–V7 | Not started |
| M2 | Catalog backend: products, variants, categories, stock movements, image upload, search and filters | 3–4 | R1–R5, D5, D18 | Not started |
| M3 | Auth + storefront: email-code login (R20, D21), SUPERADMIN bootstrap (R21, D22), Mailpit in dev, header/footer, home, shop, dog/cat, product detail, blog, static pages, wishlist | 4–6 | P1–P5, P9, P11–P19, R7, R20, R21, D17, D21, D22 | Not started |
| M4 | Cart → checkout → pay → ship: guest cart + merge, addresses, KiriminAja tiers, vouchers, Midtrans Snap + webhook, stock reservation, order statuses, tracking, emails | 6–8 | R8, R12–R19, D7–D10 | **In progress.** Cart, merge, addresses, tiers, vouchers, checkout, Snap, webhook and expiry built (branch `feat/checkout`). Left: pickup booking (open question 9), live tracking (R17), emails (R19). Order history (P10) built on `feat/order-history` |
| M5 | Admin dashboard: products, categories, inventory, orders, payments, customers, vouchers, content, reports + best sellers (continuous aggregates), Excel export, Menu Builder + Roles & Permissions with usednd-menu, SUPERADMIN adds/suspends staff by email, Roles/Permissions/RBAC per action, API permission checks, admin activity log (hypertable, SUPERADMIN-only, 18 months), D3 charts, admin data live on the storefront, store branding (versioned, CSS variables) | 8–10 | A1–A17, R22, D19, D20, D24–D29, D31 | Not started |
| M6 | Marketing + SEO: meta, JSON-LD, sitemap, GA4 + Pixel events, Search Console, WhatsApp, Instagram, newsletter | 9–10 | M1–M8 | Not started |
| M7 | Hardening + launch: Lighthouse ≥ 90, security pass (ZAP scan, CSP enforced, headers, CORS refusals), backups + restore drill, prod compose + Caddy + SSL, user manual, runbook, training | 11–12 | N1–N8, D30 | Not started |
| M8 | Marketplace channels (P2, quoted separately): price calculator (A18), platform connections, order import, stock sync, replenishment dates (A19), data retention (A20) | Not estimated | R23–R25, D40, D41 | **Built on `feat/marketplace` against a fake platform** (2026-11-19). Left: real connectors (open question 11 + API approval), reorder email, A8/A9 channel split. Rates, warranties and N wait on open questions 12–14 |

## Requirement tracker

Only the items that are started, done or at risk go here. Everything else is "Not started".

| ID | Status | Note |
|---|---|---|
| R20 | Done (backend + `/masuk`) | Guest cart is merged after the code is verified (R12) |
| P6 Cart / R8 / R12 | Done (fakes) | Guest preview, server cart, merge with adjustments, price-change note (D38) |
| P7 Checkout / R13 / R14 / R16 | Done (fakes) | Saved or new address with KiriminAja area pickers, tiers from config, cached 6 h (D37), voucher with locked usage count and a rate limit, server-priced summary |
| P8 Payment / R15 | Done (fake gateway) | Snap token after commit, webhook with signature + Status API + idempotency, 24 h / 15 min windows and the expiry backstop (D36). Real Snap.js not tried yet |
| R21 | Done | Bootstrap runs in the FastAPI lifespan |
| P17 | Done | Single page, email → code |
| P9 | Shell | Shows email and roles, a link to Pesanan Saya, plus logout. Profile and addresses come later |
| P10 Order history | Built (branch `feat/order-history`) | `/akun/pesanan`: my orders newest first, tabs (Semua, Belum dibayar, Diproses, Dikirim, Selesai, Dibatalkan), 10 per page, pay link on unpaid ones. `/akun/pesanan/:id`: status timeline from the status log, courier + resi with a copy button, items, totals, address. Live courier tracking (R17) waits on open question 9 |
| A1 Products | Done (API + page) | CRUD, variants, search (name/brand/SKU/tag), filters, sort, bulk activate, duplicate, soft delete, ordered images (max 8) |
| A2 Categories | Done (API + page) | 2 levels, slug, pet type, guarded delete |
| A3 Inventory | Done (API + page) | Quick edit (adjustment), restock, low stock, movement history. Row-locked, never below 0 |
| A4 Orders | Done (API + page) | Search/filters, R18 transitions (no staff `paid`), ship + resi, cancel (releases stock + voucher), refund (negative sales events, optional restock), packing slip. **Checkout (M4) not built**, so orders come only from `app.dev_seed` and test factories |
| A5 Payments | Done (API + page) | Read-only list, detail, notification log. The Midtrans webhook (M4) will fill it |
| A6 Customers | Done (API + page) | Spend, order count, last order, AOV, addresses, recent orders |
| A7 Vouchers | Done (API + page) | R14 rule engine (pure, unit-tested), CRUD, status filter, usage stats, used = no delete |
| A8 / A9 Reports | Done (API + page) | Continuous aggregates by WIB day (real-time), day/week/month, best sellers by qty/revenue |
| A10 Excel export | Done (API + page) | 9 exports, each needs its own `export` grant; rupiah numbers, WIB times, formula guard, 50k cap |
| A11 Content | Done (API + page) | Banners (scheduled), blog (sanitised, scheduled), FAQ, pages, store settings; public `/content/*` serves only live items |
| A12 Dashboard | Done (API + page) | Today/month revenue and orders, awaiting processing, pending, low stock, 30-day series |
| A13 Menu Builder | Done (API + page) | header/footer (needs `menus`), admin menu (SUPERADMIN only); public header/footer |
| A14 Roles & Permissions | Done (API + page) | Roles CRUD, 6 seeded permissions, per-role grants per menu node; any action implies List |
| A15 Staff | Done (API + page) | Add by email (email notice), roles, suspend (revokes sessions), remove; self and last-superadmin guards |
| A16 Activity log | Done (API + page) | Every admin request (allowed, denied, failed) logged; hypertable, 30-day compression, 18-month retention; SUPERADMIN-only, export |
| A17 Store branding | Done (API + page) | See D31 |
| A18 Marketplace pricing / R23 | Built (branch `feat/marketplace`) | Dated fee sets per platform, category and program; backwards price in integer rupiah; breakdown, payouts, profit, margin, listed-price warning, Excel export. Real Shopee order reproduced both ways in tests and in the browser |
| A19 Marketplace channels / R24 | Built against a fake platform | Interface + fake, order import as `marketplace_sale` movements, cancels/returns, oversold flag, SKU mapping (waiting lines take stock when mapped), push of our balance, mismatch flags, daily sales per platform, reorder dates, dashboard reminders. No real connector, no reorder email, no A8/A9 channel split yet |
| A20 Data retention / R25 | Built (branch `feat/marketplace`) | Warranty per product, N years (default 10) guarded both ways, logged, monthly purge (worker + jobs endpoint). Activity log untouched |

## Checks

| Check | Result |
|---|---|
| Backend tests (pytest) | **169 passed** on local Postgres 17; the last run on the TimescaleDB 2.31 container was 160, before the login work (CI runs it on every push). Covers auth, D30 security, branding, RBAC/activity log (16), catalog incl. concurrent restocks (9), vouchers incl. every R14 rule (17), orders/payments/customers (10), reports + WIB buckets + refunds + Excel files (7), media/content incl. SVG/GIF/fake-JPEG/EXIF (13) |
| Backend lint / types | ruff clean (incl. S608), pyright strict 0 errors |
| Frontend unit tests (Vitest) | 119 passed (formatRupiah, guest cart, session store, safeNext, brand, contrast, admin filters, WIB dates, menu node conversion, N9 validation). No tests for the admin page components yet; they were checked by hand in the browser (below) |
| Frontend typecheck / lint / build | Clean |
| Migration | 0001–0009 on TimescaleDB 2.31 (Docker `db`) and plain Postgres 17: each new revision upgraded, downgraded and upgraded again, and `alembic check` finds no drift. Hypertables: `admin_activity_log`, `sales_events`. Continuous aggregates: `sales_daily`, `sales_by_variant_daily` (real-time, checked with a live row) |
| Live check (local, no Docker) | M0 items, plus the login flow in the browser:
  - `/akun` → `/masuk?next=/akun`.
  - Code emailed (local SMTP catcher) to the normalised address.
  - Wrong code shows "Sisa 4 percobaan"; right code lands on `/akun` with the Superadmin badge.
  - Session survives reload. Logout ends it.
  - Token isn't in localStorage, and the refresh cookie isn't readable from JS.
  - `/daftar`, `/lupa-password` and register/reset APIs all 404. |
| Docker Compose (dev) | All 6 services up: db and backend healthy, plus mailpit, s3 (SeaweedFS), worker and frontend.
  - Health reports `ok` with TimescaleDB 2.31.0.
  - SSR shows it, and the `/api` proxy works.
  - The superadmin was bootstrapped from `.env`.
  - Login through Mailpit works: send → verify → `/me` → refresh 200 → logout → refresh 401.
  - In the browser, a brand-new email got a customer account by code alone.
  - Prod overlay only validated, not booted |
| CI (GitHub Actions) | First run green in 1m12s.
  - Backend: ruff, pyright, migrations up/down/up on TimescaleDB, `alembic check`, pytest.
  - Frontend: API-client drift check, typecheck, lint, prettier, tests, build. |
| E2E (guest → login → merge → pay) | Tried by hand in the browser on 2026-11-13 against a local stack with the fake providers (see the session log). No Playwright suite yet |
| Lighthouse mobile (Home, Shop, Product) | — |
| Restore-from-backup drill | — |

## Risks to watch

- **Marketplace APIs (R24, D40).** Each of the five platforms approves API access separately, and that can take weeks. Tokopedia's seller API may now be TikTok Shop's. Find out before quoting.
- **Marketplace fees change often (R23).** Rates are dated data in A18; someone has to keep them current, or the prices drift. Caps, bases and rounding per platform must be checked against real orders (open question 14).
- **Retention deletes data (R25).** The default N = 10 years is a guess until the client's accountant answers open question 13. The job is live wherever the worker or the scheduler runs it.

- **KiriminAja tiers.** Same-day and next-day availability depends on the courier, route and account. Confirm the client's account before promising four tiers (D10).
- **Pickup booking and tracking** (D10, open question 9). KiriminAja can book pickups, but the client hasn't chosen whether to use it. It may only track parcels booked through it, so a hand-entered resi might not be trackable. Check in the sandbox in M4.
- **Midtrans method codes** (QRIS = `other_qris`, GoPay, ShopeePay, Mandiri = `echannel`) are used as D8 says, but not yet confirmed in a sandbox run. The 15-minute window for QRIS and e-wallets is enforced on our side (D36), because Snap has one expiry per token. Also check that the client's Midtrans account has the e-wallets enabled (R15, D8).
- **Render demo checkout needs setup before it works:** `MIDTRANS_SERVER_KEY`/`MIDTRANS_CLIENT_KEY` (sandbox), the notification URL `https://petshop-frontend-ei1r.onrender.com/api/v1/payments/midtrans/notification` in the Midtrans dashboard, the store origin in A11 (Cakung, Jakarta Timur 13960; street in `requirements.md` §12 Q1) with KiriminAja's district ID for Cakung, **`2113`** (DKI Jakarta `6` → Jakarta Timur `154` → Cakung `2113`, from the sandbox on 2026-11-13; check it matches in production), typed by hand for now, and ideally a free scheduler POSTing `/api/v1/jobs/expire-orders` with `JOBS_SECRET`. Without the origin, shipping options answer `503 SHIPPING_ORIGIN_MISSING`.
- **Re-pack usednd-menu before vendoring.** The React peer fix (`^19.0.0`, its D37) is committed and pushed as `903e5ec` on `main`. Re-pack from that commit or later when vendoring it in M5.
- **Product data.** If the client has no clean spreadsheet, entering the content will eat the timeline. Product entry isn't in the quote.

## Session log
- **2026-11-19 (marketplace R23–R25, M8), branch `feat/marketplace` off `main` dda9a9b, not pushed:**
  - **R25 / A20** (`9f9de43`): `products.warranty_months`, `data_retention` (N = 10 by default), `/admin/settings/retention` (SUPERADMIN only, new hard-coded section `settings`), both-way guard, AuditDep log, `services/retention.purge()` from the worker (1st, 03:30 WIB) and `POST /api/v1/jobs/data-retention`. Migration 0015.
  - **R23 / A18** (`0f043f7`, `a143ddb`, `d6d892c`): fee sets and lines (migration 0016), `services/pricing_math.py`, `/admin/marketplace/pricing` with breakdown, listed price, warning and Excel export. New RBAC section `marketplace` with a Marketplace menu group before Pengaturan Admin.
  - **R24 / A19** (`2401a6d`): `integrations/marketplaces` (interface, fake, connector notes), connections, imported orders, SKU mapping, `marketplace_sale` stock reason, reorder point and lead time per variant, `marketplace_settings`, `/admin/marketplace` (channels, stock and reorder, SKU mapping, daily sales), sync job (worker every 15 min + `POST /api/v1/jobs/marketplace-sync`), dashboard reminders. Retention also covers marketplace orders. Migration 0017. `docs/marketplace-connectors.md` says what each real connector needs.
  - **Checks:** 281 backend tests (18 new: retention 4, pricing 7, channels 7), ruff, pyright strict 0 errors; migrations 0015–0017 up/down/up and base → head on plain Postgres 17, `alembic check` clean (not tried on TimescaleDB; CI does that). Frontend `api:gen`, typecheck, lint, prettier, 151 tests (+5), build.
  - **Browser (local stack, fake providers, `MARKETPLACE_CHANNELS=fake`):** A20 refused 2 years with a 30-month warranty under the field and saved 12; the product editor showed the warranty refusal from the API. A18: built the Shopee rate set in the form and got Rp 138.250 for a Rp 105.510 payout with the exact breakdown, plus the listed-price warning (fixed so it shows without reopening). A19: connected fake Shopee and Tokopedia, a test order for an unmapped SKU waited, mapping it took 3 units (61 → 58), sync pushed 58, reorder settings made it due and the dashboard showed the reminder; daily sales and orders listed it.
  - **Merging with PR #6 (`feat/security-hardening`):** checked against its `core/limits.py`. The new endpoints only fall under the global 600/min per-IP rule, and every new body is far below the 1 MiB cap (a fee set is at most 30 short lines), so no new rule is needed. Expect textual conflicts in `main.py` (`ORIGIN_EXEMPT_PATHS`, routers), `core/config.py`, `.env.example` and the docs; D39 sits before D40/D41. On Render, the outside scheduler should also call `/jobs/data-retention` monthly, and `/jobs/marketplace-sync` every 15 minutes once a real platform is connected.
- **2026-11-19 (marketplace requirements), branch `docs/marketplace-requirements`:** added R23 (selling-price calculator for TikTok Shop, Shopee, Tokopedia, Blibli and Lazada, with a real Shopee order as the acceptance example), R24 (marketplace orders, one stock balance, replenishment dates) and R25 (data retention of at least N years, never shorter than the longest warranty), admin A18–A20, proposed D40, open questions 11–14. Nothing built.
- **2026-11-15 (order history, P10), branch `feat/order-history`:**
  - **Backend:** `GET /api/v1/orders?group=&page=&page_size=` lists only the caller's orders, newest first. Groups: `unpaid` (pending_payment), `processing` (paid, processing), `shipped`, `done` (delivered, completed), `cancelled` (cancelled, expired, refunded). Before listing it settles up to 5 of the caller's overdue unpaid orders, so none shows as payable (D9, D36). `GET /orders/{id}` now also returns `resi`, the shipped/delivered/completed/cancelled/refunded times and a `timeline` (status and time only; staff notes and who made the change stay internal). No migration.
  - **Frontend:** `/akun/pesanan` (tabs in `?status=`, pages in `?hal=`, row per order: number, status badge, date, first product + count, resi, total, Bayar for unpaid, Lihat detail) and `/akun/pesanan/:id` (status, pay-before time and Lanjutkan pembayaran when unpaid, timeline, courier and resi with Salin, then the same items/totals/address block as the payment page, now `components/orders/OrderSummary.tsx`). `/akun` links to it; the payment page's result panel links to the order. Logged-out visitors go to `/masuk?next=…`.
  - **Checks:** 263 backend tests (4 new: only my orders, tabs and paging, overdue expiry on listing, timeline and resi without staff notes), ruff, pyright; frontend typecheck, lint, prettier, 146 tests (6 new for tabs and the timeline).
  - **Not done:** live courier tracking (R17) needs open question 9; the detail says to track on the courier's site with the resi.
- **2026-11-15 (Midtrans on the demo), branches `feat/midtrans-check`, `fix/midtrans-key-kind`:** first real sandbox payment on Render: GoPay QRIS for PSH-261115-QL8P settled in the Midtrans simulator, but its notification never reached us (the dashboard URL wasn't live yet). Added: an admin "Tes koneksi Midtrans" button in store settings (mode, key kinds by prefix only, whether Midtrans accepts the server key, its last refusal); a Status API re-check from the payment page; expiry without Midtrans for orders that never got a Snap token (PSH-261113-MA46 had kept its stock for a day because Midtrans was refusing us); dashboard test pings answered 200. Newer Midtrans accounts use `Mid-…` keys in sandbox too, so the check no longer calls them production. Checks: 258 backend tests, ruff, pyright; frontend typecheck, lint, prettier, 140 tests, build.
  - **Found while testing, fixed the same day (branch `fix/checkout-ui-nits`):** quick + clicks in a guest cart now each count; clearing the voucher field clears its error; services with no estimate show none; orders keep the service name ("SPX Economy", migration 0014) for the payment page, admin order and packing slip; a KiriminAja sandbox rate limit (a 302) is reported as such.
  - **Still open:** the shop's `/api` proxy gives up before a sleeping Render backend wakes (~42 s), so the first visitor after a quiet spell sees an empty shop.
- **2026-11-13 (cart, checkout and payment, M4 part 1), branch `feat/checkout`:**
  - **Backend:** `carts`/`cart_items`, `shipping_cache`, `rate_events` (migration 0013), plus area IDs on addresses and the Snap token on orders. `POST /cart/preview`, cart CRUD and `POST /cart/merge` (D7). `/addresses` and `/shipping/areas/*` through `ShippingProvider` (`KiriminAjaProvider` + fake). `GET /checkout/shipping-options`, `POST /checkout/quote`, `POST /checkout`, `GET /orders/{id}`, `POST /orders/{id}/payment`. Midtrans webhook `POST /payments/midtrans/notification`, jobs endpoint, worker job, lazy sweeps (D36). New settings in `.env.example` and `render.yaml`.
  - **Frontend:** `/keranjang` (guest preview or server cart), merge after login with a notice, `/checkout` (address pickers, tiers, voucher, summary, N9), `/checkout/bayar/:orderId` (Snap, polling, test buttons with the fake gateway). Add to cart and the header badge use the server cart when logged in.
  - **Checks:** 248 backend tests (43 new: cart merge, stock reservation and release incl. a race for the last item, voucher rules at checkout, the Midtrans webhook's signature, idempotency and each status, tier mapping and caching), ruff, pyright strict, migration up/down/up and `alembic check` on plain Postgres 17, frontend typecheck, lint, prettier, 140 unit tests (+9) and build.
  - **Browser, local stack (8013/3003, fakes, seeded data):** guest adds 2 products → cart priced by preview → `/masuk?next=/checkout` → code login → cart merged (4 items) → empty submit shows N9 errors under each field → new address via the cascading pickers → tiers shown (no cargo under 10 kg) → wrong voucher shows "Kode voucher tidak ditemukan." → HEMAT10 −10 % → order placed, stock reserved, address saved, voucher counted → VA pending (method `bca_va`) → settlement → "Pembayaran diterima", paid with sales events. Second order at 375 px with the saved address (no sideways scroll), pushed past its window → the page expired it and released the stock with no worker running.
  - **Bug found and fixed in the browser:** quick successive inputs (autofill) overwrote each other in the address form; it now uses functional state updates.
  - **Not checked:** real Midtrans Snap.js and sandbox notifications, the real KiriminAja API (the response shapes come from its OpenAPI spec), TimescaleDB for migration 0013, Docker, and the Render deploy (nothing pushed).
  - **KiriminAja sandbox run (2026-11-13):** areas and `shipping_price` work against `tdev.kiriminaja.com` with the real client. Cakung → Tebet, 1 kg gave 23 services across the groups `regular`, `economy`, `next_day`, `one_day`, `same_day` and `cargo`, all mapped. No JNE in the sandbox. AnterAja Same Day (`anteraja:SD`) and NCS Food Same-Day (`ncs:NFS`) come back in group `one_day`, so they land in *Besok sampai*; add `SHIPPING_TIER_OVERRIDES` if the client wants them under *Sampai hari ini*.
  - **Next:** Midtrans sandbox keys and a Snap run; P10 order history; R19 order emails; tracking (R17) and pickup booking once open question 9 is answered; an origin-district picker in A11 using the same area endpoints.
- **2026-11-13 (KiriminAja webhook), branch `feat/kiriminaja-webhook`:** `POST /api/v1/shipping/kiriminaja/webhook` checks the Bearer API key, is exempt from the Origin check, answers `GET` for reachability, and logs events to `shipping_notifications` (migration 0012). New setting `KIRIMINAJA_API_KEY`, also in `render.yaml`. Events aren't applied to orders yet (M4).
  - **Checks:** 198 backend tests (9 new), ruff, pyright, migrations up, down and up, `alembic check`, frontend typecheck and lint. Through the local shop proxy: `GET` 200, a KiriminAja-style `POST` passes the Origin check, and a normal `POST` without Origin still gets 403.
  - **Not checked:** a real KiriminAja event, and the Render deploy.
  - **Order number prefix:** KiriminAja needs a prefix of at least 3 characters, so order numbers are now `PSH-YYMMDD-XXXX`, with the prefix set by `ORDER_NUMBER_PREFIX` (D6).
- **2026-11-12 (shipping provider), branch `docs/kiriminaja-shipping`:** KiriminAja replaces RajaOngkir (D10) across the docs, `.env.example` and the admin store settings label. Added open question 9 (pickup booking and tracking). No shipping code existed yet, so nothing else changed.
- **2026-11-07 (brand logo upload), branch `feat/brand-logo-upload`:** staff can upload, replace and remove the header and footer logos in A17, and the shop shows them after publish, with the store name as text when none is set. Staff preview shows draft logos. Logos in any brand version can't be deleted, and brand images check the 100 px minimum on width only.
  - **Checks:** backend tests (7 new), ruff, pyright, frontend tests (5 new), typecheck, lint and build pass. Tried end to end in a browser against local storage: upload, save, preview, publish, SSR HTML, refused files, and phone width.
  - **Not done:** real S3 and the Render demo weren't tested, because Render has no `S3_*` settings yet. Logos aren't in emails or the admin top bar yet. Favicon and share image are still to do.
- **2026-11-06 (e-wallet payment method), branch `feat/storefront-catalog`:** added GoPay and ShopeePay to R15 and D8 with a 15-minute window, and to the admin method labels. Checkout and the webhook are still M4, so no payment runs with them yet.
- **2026-11-06 (storefront, part 1 of P2–P16, P19), branch `feat/storefront-catalog`:**
  - **Built:** public catalog API (`/catalog/products|{slug}|related|categories|facets`; live items only, no cost price) with 8 tests (suite 182 green); P2 `/shop`, P4 `/anjing`, P5 `/kucing` (filters, sort, grid/list, URL-driven paging); P3 `/produk/:slug` (gallery, variants, stock, sticky mobile bar, JSON-LD, related); P19 search overlay; P16 guest wishlist store + hearts + header icon; Vitest +7.
  - **Checked:** SSR returns 200/404 with right titles against a seeded local DB; lint, types, build clean. **Not checked in a browser** (no browser tool installed), so layout and mobile are unseen.
  - **Not built yet:** P3 reviews tab (needs `reviews` table, R6), `/wishlist` page and server wishlist, P6 server cart + merge, P7 checkout, P8 payment, P9 profile/addresses, P10 orders (these four need Midtrans/KiriminAja sandbox accounts, still blocked), P11–P15 pages.
- **2026-11-05 (N9 form validation):** every form now follows N9, on `feat/n9-form-validation`.
  - **Built:** `lib/validation.ts` (N9's email regex and field checks), `lib/apiFieldErrors.ts` (422s and conflict codes onto their fields), `lib/useFormErrors.ts`, `lib/admin/formRules.ts` (one set of rules per admin form, D35), and `required` on the kit's `Field`. Save buttons no longer go disabled on bad input, because a disabled button can't show an error.
  - **Browser-checked against the real API (3100/8012, local Postgres, Mailpit):** login, product, variant, category, stock, voucher, ship and refund dialogs, staff, roles, banners, blog, pages, FAQ, settings and branding. Real 422 and 409 responses land on their fields without a toast. All test submits were invalid or refused, so no data changed apart from activity-log rows.
  - **Not browser-checked:** the code step (unit-tested instead), the cancel dialog (same pattern as refund), and image-upload errors.
  - **Not covered by N9 yet:** the Menu Builder's add and edit form lives in usednd-menu, so it needs a library change. `contact_email` in store settings has no backend email check, though N9 says the backend validates every email: only `max_length` in `StoreSettingsData`.
- **2026-11-05 (admin login):** built `/admin/masuk` (D25). Codes and sessions are scoped `shop` or `admin` (migration 0011), so a shop login never opens the admin and codes can't be swapped. Non-staff emails get the same answer, same limits and no email. Admin login events are in the activity log (D27). Everyone must log in again at `/admin/masuk` after this deploy. Backend tests: 169 (+9). Browser-checked: redirect keeps `next`, unregistered email gets no email and the same wrong-code message, SUPERADMIN lands on the requested page, the session survives reload, the log shows the attempts.
- **2026-11-05 (admin frontend):** built the pages for A1–A16 on the admin API.
  - **Foundation:** usednd-menu vendored (sidebar, Menu Builder, access matrix), staff gate, `<Can>`, UI kit, URL filters, TipTap editor (D33), D3 charts (D28), Excel download.
  - **Browser-checked on a local run (3001/8011, plain Postgres, local storage):** all pages load with seeded data. Role + matrix (Update implies List) → add staff (email sent) → log in as that staff (sidebar and pages limited, no Export). Product with upload, inventory restock + history, Excel download, order paid → packing → shipped, cancel (stock back), refund (dashboard goes down), voucher with WIB dates, blog with typed rich text reaching the public API, FAQ, page, settings, banner, Menu Builder autosave reaching the public menu. Phone width: no page-level side scroll.
  - **Not browser-checked:** drag-to-reorder (images and menu tree), variant edit dialog, the print view of the packing slip, Docker (dev runs only locally until Iwan rebuilds), TimescaleDB for this frontend pass.
  - **Bugs found and fixed:** admin data stayed cached after logout (a next user could see it), no logout button in the admin, raw English validation errors, usednd-menu icon names (migration 0010), Dockerfile missing `vendor/`, SeaweedFS's free-space reserve on a full disk.
  - **Added:** `python -m app.dev_seed`, `STORAGE_BACKEND=local` (dev only, production refuses it).
  - **Still to do:** CSP (D30), the `petshop_app` DB role (D27). usednd-menu's own labels ("Add New", "Reorder") are English; the library has no i18n option yet.
- **2026-11-04 (admin API):** built the FastAPI backend for every Admin Dashboard section, in 6 tested commits:
  1. RBAC (menus, permissions, roles, staff, activity log, `AuditDep` unit of work).
  2. Catalog.
  3. Vouchers.
  4. Orders, payments, customers.
  5. Reports, dashboard, Excel export.
  6. Media and content.

  Migrations 0004–0009. TS client regenerated (16 admin groups), and the frontend still typechecks, lints, tests and builds.
  - **Bugs caught by tests and fixed:** lost stock updates under concurrency (`populate_existing` on the row lock); the 422 handler crashing on validator context; an expired ORM user breaking failure logs; the partial-index `ON CONFLICT`.
  - **Not built:**
    - Admin pages (except Store branding); this is the M5 frontend.
    - Checkout and the Midtrans webhook (M4), so orders and payments exist only from test factories.
    - Public catalog endpoints (M3).
  - **Deviation from D27:** the backend still connects as the DB owner, so the log is append-only at the API level only. The `petshop_app` non-owner role is still to do.
- **2026-11-04 (branding):** built A17 Store branding (D31) ahead of M5.
  - **Backend:** `brand_versions` table (migration 0003, seeded with the theme.css defaults), public `GET /api/v1/brand` with ETag, and admin draft/publish/versions/restore/reset. WCAG AA contrast check on publish, strict hex and font allow-list. `require_permission(menu, action)` exists, superadmin-only until D26.
  - **Frontend:** the root loader injects the published brand as CSS variables. Fonts are self-hosted from `@fontsource` (8 allow-listed), and Google Fonts was removed. Header, footer, titles and the manifest use the store name. New `/admin` shell (neutral theme) and `/admin/branding` with live preview, contrast panel and history. `?brand_preview=1` is the staff-only preview on the real shop.
  - **Checks:** 88 backend tests (+20), 34 frontend (+9), migrations up/down clean, `alembic check` clean. Browser-verified on a local run (3001/8011): edit → contrast block → save → shop preview → publish → SSR shows the new brand → restore → publish back.
  - **Not yet:** favicon and share image uploads, brand in emails, activity log entries.
  - **Iwan's Docker stack needs** `sudo docker compose up -d --build frontend`, because the image predates the font packages (it 500s until rebuilt). The db is already at 0003.

- **2026-11-04 (security):** backend now enforces D30's CORS rules. `Settings` rejects inexact origins everywhere and, in production, any non-https or local origin or `APP_URL`. A new `OriginCheckMiddleware` returns `403 BAD_ORIGIN` for POST/PUT/PATCH/DELETE under `/api/` without an allowed `Origin` (webhooks will be exempted by path). CORS methods and headers narrowed to the D30 list, `max_age=600`. Still open from D30: `--forwarded-allow-ips` is `*` in `compose.prod.yaml`, the CSP and headers, the dev `https` profile, and the CI audits.
- **2026-11-04:** wrote `CLAUDE.md`, `requirements.md`, `coding_style.md`, `decisions.md` and this file from the client brief, Iwan's stack list and 16 Petly screenshots (saved in `docs/design-references/`).
- **2026-11-04:** Iwan accepted D1 (React 19) and D2 (React Router v7 framework mode with SSR). The stack is final, and the scaffold is blocked only by the bid.
- **2026-11-04:** added usednd-menu for the Menu Builder (A13), Roles & Permissions (A14) and the admin sidebar. Decided it's vendored as a `.tgz` and the API enforces grants (D19, D20). Custom staff roles replace the P2 "Staff" role.
- **2026-11-04:** built M0.
  - Backend: FastAPI app factory, UUIDv7 ids, async SQLModel session, one error shape, readable operation ids, `/api/v1/health`, Alembic baseline (TimescaleDB extension), APScheduler worker.
  - Frontend: React Router 7 SSR, Tailwind v4 tokens, generated client + React Query with SSR hydration, Zustand guest cart, header/footer/home/cart/404 shells.
  - Infra: compose (dev + prod overlay with Caddy and backups), `.env.example`, GitHub Actions CI.
  - Upgraded local uv 0.8 → 0.13.7 to get the final Python 3.14 (rc2 broke Pydantic).
- **2026-11-04:** switched to passwordless login. Everyone uses email + 6-digit code, and there's no register page (R20, D21, which supersedes D17's password parts). Added the SUPERADMIN from `SUPERADMIN_EMAIL` as the first user (R21, D22). Renamed the system role `admin` → `superadmin`. Docs only, no code changed yet.
- **2026-11-04:** built R20/R21.
  - Backend: `users`, `roles`, `user_roles`, `login_codes` and `refresh_tokens` tables (migration 0002). Email-code login with HMAC-stored codes and DB-backed rate limits. JWT access token plus a rotating refresh cookie with reuse detection. `ensure_superadmin()` in the lifespan. SMTP sender. Production refuses to start without SUPERADMIN_EMAIL or with dev secrets.
  - Frontend: `/masuk` (two steps, auto-submit, resend countdown), `/akun` shell, session restore on load, refresh-and-retry on 401.
  - Infra: Mailpit in dev compose, `.env.example` vars, CI test DB plus `alembic check`.
- **2026-11-04:** first real Docker boot. Fixed three blockers:
  - Commands were run outside the project folder.
  - `minio/minio` is gone from Docker Hub, so dev S3 is now SeaweedFS (D23).
  - `bun install` stalled inside the image build, so builds now use `network: host` and Bun is capped at 16 parallel downloads.
  - Host ports are now configurable (`BACKEND_PORT` etc.). On Iwan's machine the backend uses 8010 because another app holds 8000.
- **2026-11-04:** created the private GitHub repo `composedshapes-origami/petshop-ecommerce` and pushed `main`. Added `workflow_dispatch` to CI. The first run (manual) was green. Handover note: transfer the repo to the client's GitHub account at launch (N8).
