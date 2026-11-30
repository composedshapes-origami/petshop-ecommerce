# Petshop E-commerce: requirements

What we're building, as numbered requirements. `CLAUDE.md` covers the stack and rules, `decisions.md` covers why, and `project_status.md` tracks progress. Every requirement has an ID so commits, tests and status can point to it.

**Source:** the client's Website Development Brief (sections 1–10) plus Iwan's stack list, both from 2026-11-04.
**Visual reference:** the "Petly" template screenshots in `docs/design-references/` (see V1–V6).

---

## 1. Business goals

The client sells snacks, treats and supplies for dogs and cats. The site has to:

- **G1** build brand identity and credibility
- **G2** sell direct, with no marketplace in between
- **G3** reduce dependence on Shopee and Tokopedia
- **G4** build a customer database the client owns
- **G5** drive repeat orders

When a feature trade-off comes up, pick the option that serves G2 and G5. Fewer checkout steps beats more homepage sections.

## 2. Users

| Role | Can do |
|---|---|
| **Guest** | Browse, search, filter, read the blog, add to cart, add to a local wishlist. Must log in with an email code to check out (R12). There's no separate sign-up. |
| **Customer** | Everything a guest can, plus checkout, pay, track orders, see order history, manage addresses, review purchased products, keep a server-side wishlist. |
| **Admin** | Everything in the admin dashboard (section 6). |
| **Staff roles** | Custom roles the admin creates (for example "Gudang" or "CS"). Only the SUPERADMIN can add staff, by email (A15). Each role sees and can do only the actions ticked for it per menu and sub menu (A14). |

## 3. Storefront pages

Language: Bahasa Indonesia by default. Currency: IDR shown as `Rp 125.000`, with no decimals.

| ID | Page | Route | Reference | Notes |
|---|---|---|---|---|
| P1 | Homepage | `/` | `14-home-variant-b`, `08-home-variant-a` | See section 8 for the sections |
| P2 | Belanja (shop / catalog) | `/belanja` | `13-shop-list-filters`, `09-collections-grid` | **The one shop page** for dog, cat and "both" products (D48). Pet filter Semua / Anjing / Kucing (`?jenis=dog|cat`); "both" products show under either pet. Grid/list toggle, filters, sorting, pagination. The old `/shop`, `/anjing` and `/kucing` answer 301 here |
| P3 | Product detail | `/produk/:slug` | `12-product-detail` | Gallery, variants, stock, reviews tab, related products |
| P4 | ~~Dog category~~ | ~~`/anjing`~~ | (none) | **Merged into P2** (D48): `/anjing` → 301 `/belanja?jenis=dog` |
| P5 | ~~Cat category~~ | ~~`/kucing`~~ | (none) | **Merged into P2** (D48): `/kucing` → 301 `/belanja?jenis=cat` |
| P6 | Cart | `/keranjang` | `15-cart` | Works for guests (R12) |
| P7 | Checkout | `/checkout` | `10-checkout` | Login required. Indonesian address form, not the template's |
| P8 | Payment | `/checkout/bayar/:orderId` | (none) | Midtrans Snap. Pending, success and failure states. Offers push notifications for this order's updates (R27) |
| P9 | My account | `/akun` | `01-login` style | Profile (name, phone), addresses. Changing the email sends a code to the **new** address and only switches after it's verified A "Notifikasi" section turns push on per device and category (R27). |
| P10 | Order history | `/akun/pesanan`, `/akun/pesanan/:id` | `15-cart` table style | List: newest first, 10 per page, status tabs (Semua, Belum dibayar, Diproses, Dikirim, Selesai, Dibatalkan), a pay link on unpaid orders. Detail: status timeline (R18), courier and resi, items, totals, address. Live tracking per R17 |
| P11 | About us | `/tentang-kami` | `11-about` | |
| P12 | Contact us | `/kontak` | `04-contact` | Form, WhatsApp button, Google Maps embed of the client's address |
| P13 | FAQ | `/faq` | (none) | Accordion, managed from admin |
| P14 | Shipping & return policy | `/kebijakan-pengiriman` | (none) | Static page managed from admin |
| P15 | Blog list and article | `/blog`, `/blog/:slug` | `06-blog-list`, `05-blog-detail` | Categories, tags, share buttons |
| P16 | Wishlist | `/wishlist` | `03-wishlist` | |
| P17 | Login (email → 6-digit code) | `/masuk` | `01-login` | Step 1 email, step 2 code, with "Kirim ulang kode" after 60 s. **No customer register, password or forgot-password pages** (R20). Admin users log in at `/admin/masuk` instead (A15) |
| P18 | 404 | `*` | `07-404` | |
| P19 | Search overlay | (overlay) | `02-search-overlay` | Opened from the header search icon |

## 4. Product and catalog

- **R1 Products.** Name, slug, description (rich text), short description, brand, category, `pet_type` (`dog` / `cat` / `both`), tags, images (up to 8, the first is the cover), weight in grams per variant (for shipping), SEO title and meta description, active/draft.
- **R2 Variants.** Every product has one or more variants: size or weight (for example 100 g / 500 g / 1 kg) and/or flavour. Each variant has its own SKU, price, compare-at price (shows the "Sale" or "-20%" badge), stock, weight and image. A product with no options still has one default variant.
- **R3 Categories.** Two levels at most, for example Makanan → Treats. A category can be tied to a pet type.
- **R4 Stock.** Tracked per variant. Every change is written to a `stock_movements` log with the reason (sale, restock, adjustment, return, cancel). Stock is **reserved when an order is created** and **released if payment expires or fails** (see decision D9). Out-of-stock variants show but can't be added to the cart. Admins get a low-stock alert at a threshold set per variant.
- **R5 Catalog browsing.** Filters for category, pet type, price range, brand, in stock and on sale. Sorting by newest, price ascending/descending, best-selling and top-rated. Search by name, SKU and tag. Results are paginated, with page and filters in the URL so they're shareable and work for SEO.
- **R6 Reviews and ratings.** 1–5 stars plus text and optional photos. Only customers with a **delivered** order containing the product can review it, once per order item. Admins can hide reviews. The product shows the average rating and review count.
- **R7 Wishlist.** Guests' wishlists are kept in local storage and merged into the server wishlist on login.

## 5. Cart, checkout, payment, shipping

- **R8 Cart.** Add, change quantity and remove. Price and stock are re-checked against the server on every cart view and at checkout. Show a message if a price changed or an item ran out.
- **R12 Guest cart → login → checkout.** Guests can fill a cart without an account. Pressing "Checkout" while logged out sends them to `/masuk?next=/checkout`. After the code is verified, the guest cart **merges** into the server cart (quantities add up, capped at stock) and they land back on checkout with nothing lost. Details are in D7.
- **R13 Checkout.** Steps on one page:
  1. Shipping address: saved address or a new one. Fields: recipient, phone (+62), province → city → district picked from KiriminAja's coverage areas, postal code, street, notes. "Save to my addresses" checkbox.
  2. Shipping option (R16).
  3. Voucher code (R14).
  4. Summary: subtotal, discount, shipping, total.
  5. "Bayar Sekarang" creates the order and opens payment.
- **R14 Vouchers and discounts.** Types: percentage (with a max cap), fixed amount, and free shipping (with a max cap). Rules: minimum spend, start and end date, total usage limit, per-customer limit, limit to categories or products, first-order-only. One voucher per order. Product-level sale prices come from compare-at price (R2) and stack with a voucher.
- **R15 Payment (Midtrans).** Methods are **QRIS**, **credit card** (3DS), **virtual account** (BCA, BNI, BRI, Mandiri, Permata) and **e-wallet** (GoPay, ShopeePay). Use Snap and limit `enabled_payments` to those methods.
  - Payment window: 24 hours for VA, 15 minutes for QRIS and e-wallet. Then the order expires and stock is released.
  - Order status is driven **only by the Midtrans HTTP notification webhook**. It's verified by `signature_key` and re-checked with the Midtrans Status API. The redirect back from Snap is never trusted.
  - The webhook is idempotent: the same notification twice changes nothing.
- **R16 Shipping (KiriminAja, D10).** Live shipping cost from the store's origin to the customer's district, by total cart weight. Options are grouped into four tiers that the customer picks from:

  | Tier | Label | Example courier services *(map in config, confirm with KiriminAja's live list)* |
  |---|---|---|
  | `sameday` | Sampai hari ini | Courier same-day services where the origin/destination supports it |
  | `nextday` | Besok sampai | JNE YES, SiCepat BEST, J&T Next Day class |
  | `regular` | Reguler | JNE REG, SiCepat REG, J&T EZ, POS Reguler |
  | `cargo` | Kargo (berat) | JNE JTR, SiCepat GOKIL, J&T Cargo |

  - Each tier shows its available courier services with price and ETA. Hide a tier when nothing is available for that route.
  - Show `cargo` only when the cart is ≥ 10 kg (configurable).
  - Cache rate lookups for 6 hours per origin, destination, weight bucket and courier.
- **R17 Order tracking.** The admin enters the waybill (resi) number when shipping. The customer's order page shows status plus courier tracking from the KiriminAja tracking API, refreshed when opened and cached for 1 hour. Whether KiriminAja can track a resi for a parcel not booked through it is unconfirmed (open question 9).
- **R18 Order statuses:** `pending_payment` → `paid` → `processing` → `shipped` → `delivered` → `completed`, plus `cancelled`, `expired` and `refunded`. Every change is logged with who made it and when.
- **R19 Order notifications.**
  - Email to the customer on order created, paid, shipped (with resi) and delivered.
  - Email plus an admin-dashboard badge to the admin on a new paid order.
  - WhatsApp notifications are P2 (they need the WhatsApp Business API, which costs extra). P1 is a click-to-chat link with the order number filled in.
  - Browser push notifications on top of email, for customers and staff who opt in (R27). Email always goes out; push never replaces it.
- **R27 Push notifications** (added 2026-11-25, D46; **built 2026-11-27**, branch `feat/push-notifications`, migration 0027). Standard Web Push (Push API + a service worker, VAPID keys), so it works in Chrome, Edge, Firefox and Safari without a Firebase SDK or a paid push service. **Opt-in only, per device**, and the browser's permission prompt is never shown on page load: only after a click on our own button.
  - **Storefront (customers, logged in):**
    - **Where they turn it on:** a card on the payment page (P8) after an order is placed ("Kabari saya lewat notifikasi"), and a "Notifikasi" section on `/akun` (P9) with a switch per category and the list of devices that receive them (remove any).
    - **Order updates** (on by default once a device opts in): payment received (`paid`), shipped (courier and resi), delivered, plus a reminder 30 minutes before an unpaid order expires and a note when it has expired. A tap opens the order page (P10).
    - **Promo & info toko** (a separate switch, **off by default**, UU PDP): broadcasts written by staff in A24. At most one a day per customer.
  - **Admin Dashboard (staff):**
    - **Where they turn it on:** A23 `/admin/notifikasi`, per staff member and per device, with a switch per event and "Kirim tes".
    - **Events:** new paid order (order number and total); paid order not processed after N hours (default 4); stock of a variant at or below its low-stock level (A3); reorder date reached (R24); marketplace sync failed or a platform connection about to expire (R24); new contact-form message (P12); Midtrans notification with a bad signature (A5).
    - **Only what the person may see:** each event needs `list` on its section (`orders`, `inventory`, `marketplace`, `content`, `payments`), checked when the notification is sent, so a role change or suspension stops it at once.
  - **Content:** title, short body, icon (store logo) and the URL to open. **No personal data** in the payload: no customer name, email, phone or address, only order number, status and total. Payloads are encrypted end to end (RFC 8291), but they show on lock screens.
  - **iPhone and iPad:** Web Push only works after "Add to Home Screen" (iOS/iPadOS 16.4+). On iOS Safari the opt-in card explains that step instead of asking for permission.
  - **Delivery:** sent after the database change is committed, never inside the request that made it; a background task on Render, the worker in compose. A subscription the push service reports as gone (404/410) is deleted. Logging out removes that device's subscription.
  - **Acceptance:**
    - No permission prompt appears until the user clicks our button; "Block" in the browser leaves the shop working and the switch shows "Diblokir di browser".
    - A customer who opted in gets "Pembayaran diterima" within a minute of the Midtrans `settlement` notification, and a tap opens `/akun/pesanan/:id`. A second device gets it too; a removed device doesn't.
    - A staff member with `list` on `orders` gets "Pesanan baru" for a paid order; one without it gets nothing. Suspending them stops it on the next event.
    - A promo broadcast reaches only devices with "Promo & info toko" on, and a second broadcast the same day is refused.
    - The payload of every push contains no name, email, phone or address.

- **R20 Passwordless login.** Everyone logs in the same way: customers, staff and superadmins.
  1. Enter an email.
  2. Receive a 6-digit code by email.
  3. Enter it.

  A first-time email becomes a customer account on its first successful verify. No passwords and no register page. Details in `CLAUDE.md` § Login and D21.
- **R21 SUPERADMIN from `.env`.** `SUPERADMIN_EMAIL` names the very first user.
  - The backend creates that user and gives them the `superadmin` role on start. This is idempotent and only ever grants.
  - Production refuses to start without it.
  - Details in D22.
- **R22 Admin data appears in the shop.** Everything staff add in the Admin Dashboard (products and variants, categories, prices, discounts, banners, blog posts, FAQ, static pages, store settings, menus, store branding) shows on the Petshop storefront on the next page load, with no developer or redeploy. Only active or published items show. Customers, orders, payments, staff, reports and logs stay admin-only (D29).

## 6. Admin dashboard (`/admin`)

Separate route tree with an admin-only layout. Reuses the same API with admin scopes.

- **A1 Products:** list with search and filters, create/edit with variants, image upload with drag-to-reorder, bulk activate/deactivate, duplicate.
- **A2 Categories:** CRUD, ordering, pet type.
- **A3 Inventory:** stock per variant, quick edit, restock with a note, movement history, low-stock list.
- **A4 Orders:** list filtered by status, date and payment method; order detail; change status; enter resi; print packing slip and shipping label data; cancel and refund (refund is marked manually and the Midtrans refund is done in its dashboard).
- **A5 Payments:** list of Midtrans transactions with status, method, amount and a raw notification log per order.
- **A6 Customers:** list, detail (orders, total spend, last order date), search, CSV/Excel export.
- **A7 Vouchers:** CRUD for R14 with usage stats.
- **A8 Sales reports:** revenue, order count and average order value by day, week and month, with a date range picker. Chart (D3.js, D28) plus table. Built on TimescaleDB continuous aggregates (D5).
- **A9 Best sellers:** top products and variants by quantity and by revenue for a date range.
- **A10 Excel export:** `.xlsx` export for orders, customers, products/stock, sales reports and best sellers, with the current filters applied.
- **A11 Content:** the homepage hero photo (one image with alt text, at least 1200 × 500 px), homepage banners (image, link, schedule), blog posts (rich text, cover, category, tags, SEO fields), FAQ entries, static pages (About, Shipping & Return), store settings (store name, origin address, WhatsApp number, social links, tracking IDs).
- **A13 Menu Builder** (`/admin/menus/:menuKey`, built with usednd-menu's tree editor). Covers three menus: `header` (storefront main nav, 2 levels), `footer` (link groups, 2 levels) and `admin` (dashboard sidebar).
  - Drag to reorder and nest, plus Add New, Edit and Delete for text, URL and icon.
  - Changes save automatically. The storefront picks them up on the next page load.
- **A14 Roles & Permissions** (built with usednd-menu's RBAC table, D26).
  - **Roles** (`/admin/roles`): create, rename, describe and delete roles. A role with users can't be deleted.
  - **Permissions** (`/admin/permissions`): the fixed list of 6 actions, List, View Details, Create New, Update, Delete and Export. Seeded, read-only.
  - **Access matrix** (`/admin/roles/:roleId/access`): for one role, a row for each `admin` menu and sub menu, a column for each action, with tri-state "tick all" per action. Ticking any action also ticks List.
  - The sidebar shows each user the menus they can List. Buttons for actions they lack are hidden, and the **API refuses** any (menu, action) their roles don't grant.
  - The built-in `superadmin` role always has full access and is locked (R21).
- **A15 Admin users** (`/admin/users`, SUPERADMIN only, D25).
  - The SUPERADMIN adds staff by name, email and at least one role. That creates the user if needed, and the staff member is emailed a notice to log in at `/admin/masuk`. There's no admin registration page.
  - Only active staff can get a login code at `/admin/masuk`. Suspended users, customers and unknown emails get the same response and no email.
  - The SUPERADMIN can change roles, suspend (effective on the next request), reactivate and remove staff. They can't do this to themselves, and at least one active SUPERADMIN must remain.
- **A16 Activity log** (`/admin/activity`, D27): **viewable by the SUPERADMIN only.** Records every Admin Dashboard activity by every staff member, the SUPERADMIN included: logins, lists, views, creates, updates (before/after), deletes, exports, denied requests, staff and RBAC changes. Filter by person, action, menu and date, and export to Excel. Nobody can edit or delete entries. **Records are kept for 18 months**, then deleted automatically.
- **A17 Store branding** (`/admin/branding`, D31): edit the Petshop brand without a developer, saved in the database: store name, tagline, legal name, logo, footer logo, favicon, default share image, the theme colours, display and body fonts (from an allow-list) and corner style.
  - Save as a draft, preview it on the real shop (staff only), then publish. The shop updates on the next page load.
  - Version history with who published what and when, restore any earlier version, and reset to default.
  - Publishing is refused if text or button colours fail WCAG AA contrast (N3).
  - Logos are PNG, JPEG or WebP (no SVG, N2). The brand also applies to emails, the favicon and the web manifest.
- **A12 Dashboard home:** today's and this month's revenue, orders waiting to be processed, low-stock count, a 30-day sales chart.
- **A23 Push notifications** (`/admin/notifikasi`, every staff member for themselves, R27): turn push on for this device, choose events, see and remove own devices, "Kirim tes". Only events for sections the person can List are offered.
- **A24 Push broadcasts** (`/admin/content/push`, key `content`, R27): write a promo or store notice (title, body, link, optional image), preview it, send now or schedule. Goes only to customers with "Promo & info toko" on; at most one a day. Shows sent, delivered and failed counts. Every send is in the activity log.
- **A21 Ad sources** (`/admin/reports/attribution`, key `reports`, R26): paid orders, revenue, average order value and share by first-touch source / medium / campaign for a WIB date range, with a chart and a table. Also on order detail (A4): source, medium, campaign, landing page, first visit and which click IDs came along.
- **A22 Popular search terms** ("Kata kunci populer", `/admin/reports/search-terms`, key `reports`, R26): the most searched storefront terms and the terms whose last search found nothing, for a WIB date range. Organic Google keywords are not here; they're in Google Search Console (M3).

## 6A. Marketplace channels and data retention (added 2026-11-19)

The shop also sells on the five biggest Indonesian marketplaces: **TikTok Shop, Shopee, Tokopedia, Blibli and Lazada**. These features help the client price for each one and keep one stock across all of them. They're P2 (quoted separately, section 11) unless the client moves them into launch (open question 11). D40 and D41 have the design.

**Status (2026-11-19, branch `feat/marketplace`):** R23 and R25 are built. R24 is built against a fake platform: the interface, order import, one stock balance, SKU mapping, mismatch flags, reorder dates and dashboard reminders all work. Real platform connectors, the reorder email and the A8/A9 channel split are not built (see each requirement). The defaults below are settings, so the client's answers to open questions 12–14 change data, not code.

- **R23 Marketplace selling-price calculator** (admin A18). For each product variant and each platform, estimate the selling price that leaves the target profit after every cost the platform takes.
  - **Costs, in the order the platforms list them** (Shopee's "Rincian Penghasilan" names in brackets):
    1. Cost of goods sold (HPP, from the variant's cost price).
    2. Target net profit (Rp or % of HPP).
    3. Promotion cost (*Biaya Layanan Promo XTRA+*).
    4. Vouchers and subsidies borne by the seller (*Voucher Toko yang ditanggung Penjual*).
    5. Basic delivery cost: paid by the buyer, paid to the courier, and the platform's shipping discount (*Estimasi Subtotal Ongkos Kirim*). Usually nets to 0.
    6. Free-shipping extra cost (*Biaya Gratis Ongkir XTRA*, by size category).
    7. Platform service cost (*Biaya Platform*: *Biaya Administrasi* plus the flat *Biaya Proses Pesanan*).
    8. Misc cost (*Biaya Lainnya*), plus the seller's own costs such as packaging.
    9. Tax (*Pajak*, e.g. PPh 22).
    10. Additional service cost (*Subtotal Biaya Layanan Tambahan*).
    11. Adjusted cost (*Biaya Penyesuaian*): corrections the platform makes after the estimate, positive or negative. It's applied last: *Estimasi Total Penghasilan* − adjustment = *Penghasilan Akhir* (final payout). For pricing it's an expected amount (default 0); for real orders it comes from the platform.
  - **Each cost is a fixed Rp amount, a % of a base, or both.** Most platform fees are a percentage of the price, so the price is **worked backwards**, not added up. With `V` = seller voucher, `F` = all fixed Rp costs, `r` = the sum of percentage rates and `N` = HPP + target profit + seller's own costs:
    `price = V + (N + F) / (1 − r)`, rounded up to whole rupiah. Rounding up to a tidier step (Rp 100, Rp 500) is an option per platform, off by default. Refuse if `r ≥ 100%`.
  - **Base for percentages:** the price after the seller's voucher, which is how Shopee charges (see the example). Each platform's rule is configurable, since they differ.
  - **Rates are data, not code.** Kept per platform, per category (and seller program, e.g. Gratis Ongkir XTRA, Promo XTRA+) with an effective date, edited in A18, because platforms change them often. A price shows which rate set it used.
  - **Output per variant:** recommended price per platform, a line-by-line breakdown like the platform's own, the estimated payout, the final payout after adjustment, profit in Rp and margin %, and a warning when the current listed price is below the recommendation. Exportable to Excel (A10 rules).
  - **Built defaults:** rates are stored as basis points (9.5 % = 950) and each fee line rounds half up to the rupiah; a line can have a cap. The expected adjustment is covered by the recommended price. HPP missing or no rate set in effect shows as such per platform, never a guess. No rates are seeded.
  - **Acceptance example (real Shopee order, 2026-11-19):** price Rp138.250, seller voucher Rp2.250, administrasi 9.5%, Gratis Ongkir XTRA 5.5%, Promo XTRA+ 6.5% (all on Rp136.000), proses pesanan Rp1.250, ongkir net Rp0, PPh 22 Rp0, additional services Rp0 → Estimasi Total Penghasilan **Rp105.510**; Biaya Penyesuaian Rp0 → Penghasilan Akhir **Rp105.510**. Going backwards, a required payout of Rp105.510 with those rates must give a price of **Rp138.250** (no rounding step).
- **R24 Marketplace inventory management** (admin A19). Connect each platform's seller API.
  - **Connections:** each platform is linked once by the SUPERADMIN through the platform's own authorisation flow. Tokens are stored encrypted, refreshed automatically, and the connection status is shown (connected, expired, error).
  - **Daily selling transactions:** import every order and its line items from each platform at least daily (and live through the platform's webhooks where it has them), shown per day and per platform next to our own shop's orders. They also feed reports (A8, A9) as separate channels.
  - **One stock balance:** our `stock` (R4, D9) is the single source of truth. A sale on any platform reduces it with a `stock_movements` row (reason `marketplace_sale`, with the platform and its order ID), and the new balance is pushed to every other platform. The admin sees the overall balance and each platform's listed stock, and mismatches are flagged.
  - **Replenishment schedule:** per variant, a minimum stock level (the reorder point) and a supplier lead time in days. From average daily sales across all channels (last 28 days, configurable), show the date stock will hit the minimum and the **date to reorder** (that date minus the lead time). Reminders appear in the dashboard (A12) and by email a set number of days before. A variant with no sales has no date.
  - Mapping: each of our variants links to the platform's product/SKU ID. Unmapped platform SKUs are listed for the admin to link.
  - **Built (fake platform only):** sync every 15 minutes (worker, or `POST /api/v1/jobs/marketplace-sync` on Render) plus a button. A sale we can't cover is recorded as oversold and flagged, never refused. Orders for unmapped SKUs wait and take the stock when mapped. The minimum stock falls back to the low-stock threshold. **Connectors (2026-11-25, D44):** Shopee, TikTok Shop, Tokopedia (on TikTok Shop's API since 2025), Lazada and Blibli are built with the authorisation flow and encrypted tokens, tested against recorded responses but **not yet against any live platform** (none has approved our app, open question 11). **Not built yet:** the reorder **email**, and marketplace sales as separate channels in A8/A9.
- **R25 Data retention** (admin A20, SUPERADMIN only). Keep business data for **at least N years**, with N set in the Admin Dashboard.
  - **Covers:** orders, payments, marketplace transactions, stock movements and sales events.
  - **N can't be shorter than the longest product warranty.** Products get a warranty period (months, 0 = none); saving N below the longest warranty in the catalog, or a warranty longer than N, is refused with an explanation.
  - **Nothing is deleted before N years.** After that a monthly job removes or anonymises the data. Changing N is logged in the activity log (D27). Backups (N4) follow their own schedule.
  - Not covered unless decided otherwise: the admin activity log keeps its fixed 18 months (D27).
  - **Built defaults:** N = 10 years until the client's accountant answers open question 13. Old data is removed, not anonymised; open orders are never removed. The job runs on the 1st of each month at 03:30 WIB (worker) or through `POST /api/v1/jobs/data-retention` on Render.

## 7. Marketing and SEO

- **M1 SEO.** Server-rendered public pages (D2). Unique `<title>` and meta description, canonical URLs, Open Graph and Twitter cards, JSON-LD (`Product` with offers and aggregateRating, `BreadcrumbList`, `Article`, `Organization`), `sitemap.xml` generated from the database, `robots.txt`, clean Indonesian slugs.
- **M2 Google Analytics 4** with the e-commerce events `view_item`, `add_to_cart`, `begin_checkout`, `add_payment_info` and `purchase`. `purchase` fires server-confirmed: only when the order page loads with status `paid`. Built with R26, except `add_payment_info`: the method is picked inside Midtrans Snap, so the shop doesn't see the moment.
- **R26 Which ads bring visitors and sales** (added 2026-11-24, admin A21, D42). The owner runs ads on Meta (Facebook/Instagram), TikTok and Google and needs to know which ones sell.
  - **GA4 on the storefront only**, with gtag.js. The measurement ID comes from `GA_MEASUREMENT_ID` on the server, reaches the browser through the root loader and is never in the code. Empty (the default in dev and tests) or malformed: nothing loads. Admin pages never load it.
  - **Page views on every client-side navigation**, not only the first load. They come from GA's enhanced measurement, exactly one per page (D47). Events `view_item`, `add_to_cart`, `begin_checkout` and `purchase` with currency `IDR`, items (SKU, product and variant name, brand, category, price, quantity) and the voucher as `coupon`.
  - **`purchase` fires once per order**, on the payment confirmation page: only for a paid order, only within 24 hours of payment, and never again on reload. It sends the order number as `transaction_id`, the order total in rupiah as `value`, and shipping.
  - **No personal data goes to Google:** no names, emails, phones, addresses or user IDs, in events or URLs.
  - **Consent (UU PDP):** a cookie banner in Bahasa Indonesia with "Terima" and "Tolak", shown only when GA is configured. Google Consent Mode v2 starts with everything denied. gtag.js loads, and GA cookies are set, only after "Terima". "Tolak" sends nothing. "Pengaturan cookie" in the footer asks again, and "Tolak" after "Terima" deletes the `_ga` cookies.
  - **Search:** each search submitted on the shop page (not the as-you-type suggestions) sends the GA4 `search` event with `search_term`, and is logged by our backend as the normalised term (lowercase, single spaces, ≤ 100 chars), the server's own result count and the time. Nothing about the searcher is stored (no user, IP or session). Terms that look like an email, phone or other long number are sent nowhere. A22 reports them. **Organic Google keywords** (what people typed into Google before landing) come from Google Search Console, not GA4; linking GA4 to Search Console and to Google Ads is an owner set-up step (`docs/ga4-setup.md`).
  - **First-party ad attribution, which ad blockers can't hide:** on landing, the shop keeps `utm_source`, `utm_medium`, `utm_campaign`, `utm_term`, `utm_content`, `gclid`, `fbclid` and `ttclid` in the browser. **First touch wins for 30 days**; a later tagged link doesn't replace it, and after 30 days it's dropped. It's sent with checkout and stored on the order. It needs no consent, because it's kept for the order only and never used to profile anyone (D42).
  - **Acceptance:**
    - With `GA_MEASUREMENT_ID` empty: no request to googletagmanager.com or google-analytics.com, no banner, no `_ga` cookie.
    - With an ID: no request to Google and no `_ga` cookie before "Terima"; after it, gtag.js loads and page views go to `region1.google-analytics.com` (or another regional GA host); after "Tolak", nothing.
    - Reloading the confirmation page of a paid order doesn't send a second `purchase`; a `pending_payment` or `expired` order sends none.
    - Opening `/?utm_source=instagram&utm_medium=paid_social&utm_campaign=promo_1212`, then `/?utm_source=google&gclid=…` the next day, then ordering: the order shows Instagram / paid_social / promo_1212 in A4 and counts under it in A21.
    - A checkout with malformed attribution (too long, control characters, unknown keys) still succeeds; the values are cleaned or dropped, never refused.
    - A21 and A22 need `list` on `reports` (403 without it, 404 for customers) and are in the activity log.
    - Searching "Mangkuk" from the header search sends one `search` (`mangkuk`) and one log row with the real result count; typing in the suggestions box logs nothing; searching `budi@example.com` logs nothing and sends nothing to GA. A22 lists the term, and a term with no products appears under "Tanpa hasil".
- **M3 Google Search Console:** verification via a meta tag set in admin settings, and the sitemap submitted.
- **M4 Meta Pixel** with the matching standard events (ViewContent, AddToCart, InitiateCheckout, Purchase). Conversions API is P2.
- **M5 WhatsApp:** a floating chat button on every page, a button on product pages with the product prefilled, and a contact page link.
- **M6 Instagram:** homepage gallery section (`14-home-variant-b`, "Happy Pets Gallery") from the client's feed, with links to the posts. Use the Instagram Graph API if the client has a Business account, otherwise images curated in admin.
- **M7 Promo banners:** homepage hero slider and the "Up to 30% OFF" style promo block, both managed in A11.
- **M8 Email marketing:** newsletter signup (footer and homepage) synced to Brevo or Mailchimp (client's choice, D11). New customers see an opt-in checkbox on their first login (unticked by default).

## 8. Design (from the reference screenshots)

The screenshots are the **Petly** HTML template. Use them for layout, spacing, components and mood only. **Don't copy its logo, name, text, photos or icons.** The client's brand replaces all of it (D12).

- **V1 Look.** Clean and friendly with rounded shapes:
  - Navy primary `#0A2E4A` (headings, buttons, footer).
  - Sunflower yellow accent `#FFD100` (CTAs, active pagination, badges).
  - Hero with an aqua gradient (`#D4F5F7` → `#9BE6EE`), a wave bottom edge and faint paw prints.
  - Cards on pale blue `#EEF5FD`.
  - Soft section tints: lavender `#EDE3FB`, sage `#E5EED3`.
  - Corner radius 12–16 px on cards and full pills on buttons.
  - Hex values are sampled from the screenshots. Final values come from the client's brand, entered by the client in A17 Store branding (D31).
- **V2 Type.** Rounded heavy display font for headings (Fredoka-like, weight 700) and a clean geometric sans for body text (Jost-like). Load from Google Fonts or self-host. Pick final fonts with the client. The client can switch between allow-listed fonts in A17.
- **V3 Header:** logo, main nav with dropdowns (default items Beranda, Tentang Kami, Belanja, Blog, Kontak; editable in A13). **One Belanja link** to `/belanja`, with no Anjing/Kucing sub-items (D48), language switch (P2), search, account, wishlist, and cart with a count badge. Sticky. On mobile it becomes a hamburger plus cart icon.
- **V4 Inner page hero:** big centered title, breadcrumb, aqua gradient with a wave (every inner screenshot).
- **V5 Footer:** dark navy with a faint pet photo overlay. Tagline, logo, social icons, address, email, WhatsApp, and Terms/Privacy/Cookie links. **Drop the "Download For" app-store buttons** since there's no app.
- **V6 Homepage sections**, in this order (from `14-home-variant-b`, trimmed to scope):
  1. Hero with headline, CTA and pet photo (the photo is uploaded in A11; with none the hero is plain)
  2. Pet categories: **Anjing and Kucing only**, not the template's birds, fish, hamster and rabbit, plus product-type chips (Treats, Snack, Makanan, Aksesoris). The two cards open Belanja with the pet filter (`/belanja?jenis=dog|cat`), not separate pages (D48)
  3. Featured products
  4. Promo banner ("Up to 30% OFF" block)
  5. "Why choose us" (4 cards, rewritten for products: Original, Fast shipping, Secure payment, Responsive CS)
  6. Customer reviews carousel (pulled from real R6 reviews)
  7. Instagram gallery (M6)
  8. Newsletter signup (M8)
  9. Latest blog posts (3 cards)

  **Out of scope from the template:** grooming, vet, adoption, events, community and app-download sections. The client sells products only.
- **V7 Mobile-first.** Design at 375 px first, then 768 and 1280. Tap targets ≥ 44 px. A sticky "Add to cart" bar on mobile product pages. Checkout fits on a phone without sideways scrolling.

## 9. Non-functional

- **N1 Speed.** Lighthouse mobile ≥ 90 for Performance, SEO, Accessibility and Best Practices on Home, Shop and Product. LCP < 2.5 s on 4G. Images are served as WebP/AVIF, resized, and lazy-loaded below the fold.
- **N2 Security.** Details in `CLAUDE.md` § Security and D30.
  - **HTTPS for frontend and backend.** Production and staging serve both only over HTTPS (Let's Encrypt via Caddy, auto-renewed). HTTP redirects to HTTPS. HSTS is on, and the backend and frontend containers are never exposed except through the proxy. Cookies are `Secure`.
  - **CORS: only our frontend can talk to the backend.** An exact allow-list of the shop's own HTTPS origin, with no wildcards. Requests from any other site are refused, and production won't start with a wildcard, HTTP or localhost origin. Cookie and state-changing requests must also carry an allowed `Origin` (CSRF protection).
  - **SQL injection.** Parameterised queries only, through SQLModel/SQLAlchemy. No SQL built from strings. Sort and filter fields come from allow-lists. The app's database role has least privilege. Injection payloads are covered by tests.
  - **XSS.** React's escaping is kept, and raw HTML renders only through one sanitised component (rich text sanitised server-side with `nh3` on save and in the browser with DOMPurify). JSON-LD is escaped. `javascript:` links are rejected. A nonce-based Content-Security-Policy is enforced. Tokens are never in `localStorage`. Uploads are re-encoded images only (no SVG). Excel exports are protected from formula injection.
  - No passwords are stored (R20). Login codes are stored only as an HMAC-SHA256, expire in 10 minutes, work once, and are burned after 5 wrong tries.
  - JWT access token (15 min) plus a rotating refresh token in an httpOnly, Secure, SameSite=Lax cookie.
  - Rate limits on login-code sending (per email: 1 a minute, 5 an hour; per IP: 20 an hour) and voucher check.
  - **Login: at most 5 wrong codes per minute per IP**, on `/masuk` and `/admin/masuk` alike. After the 5th the IP waits out the minute (`429`), even with the right code. Successful logins don't count (D49).
  - Input validated by Pydantic. Admin routes check roles and permissions on the server (D26).
  - Secrets live only in env vars, never in the repo.
  - Dependency audits (`pip-audit`, `bun audit`) in CI, and an OWASP ZAP baseline scan of staging before launch.
- **N3 Accessibility:** WCAG 2.2 AA contrast, keyboard navigation, labels on every input, alt text required on product images in admin.
- **N4 Backups.** Daily `pg_dump` (TimescaleDB-aware) at 02:00 WIB, 14 daily + 8 weekly kept, copied off the server to S3-compatible storage. Uploaded images are backed up too: a nightly archive of the `media` volume in compose, Render Disk snapshots (daily, 7 days) on Render (D43). The restore steps are written down in the docs and tested once before launch.
- **N5 Scalability:** stateless API (any number of replicas). Images sit on one persistent disk for now (D43), which limits the backend to one instance; moving them to S3-compatible storage (D18) lifts that. Indexes on every filter/sort column.
- **N6 Observability:** structured JSON logs, a request ID on every request, a `/health` endpoint, error tracking (Sentry, free tier).
- **N7 Time.** Store everything in UTC and show it in `Asia/Jakarta` (WIB).
- **N8 Handover.** Source code in a Git repo owned by the client, database access, domain/hosting/Midtrans/KiriminAja accounts in the client's name, `README` that boots everything with `docker compose up`, an admin user manual (Bahasa Indonesia, with screenshots), a maintenance runbook (deploy, backup, restore, rotate keys), and a 1–2 hour training session.
- **N9 Form validation.** Applies to every form, on the storefront and in the Admin Dashboard.
  - **Required fields** show a `*` right beside the label text.
  - **Errors** appear directly under the input they belong to, in Bahasa Indonesia, and say exactly what is missing or wrong. For example, "Nama produk wajib diisi" rather than "Input tidak valid".
  - **Email fields** are checked against this regex before submitting: `^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$`. The backend still validates every email itself.

## 10. Deliverables (from brief section 9)

Live website · admin dashboard · source code · database access · domain and hosting access · documentation and user manual · tested and bug-fixed build · admin training · 3-month warranty after launch.

## 11. Priorities

- **P1 (launch):** everything above unless marked P2.
- **P2 (after launch, quoted separately):** Google/Facebook login, WhatsApp Business API notifications, Meta Conversions API, English language, marketplace channels (R23–R25: pricing calculator, stock sync and replenishment, data retention), abandoned-cart emails.

## 12. Open questions for the client

1. Store origin address (district) for shipping cost. One warehouse or several?
   - **Answered 2026-11-13 (address):** Perum Metland Menteng Tahap 1, Jl. Menteng Kejora 6 Blok C3 No. 19, Ujung Menteng, Cakung, Jakarta Timur 13960. Still open: whether there's more than one warehouse (we build for one).
2. How many products and variants at launch? Who uploads them, and is there a spreadsheet to import?
3. Will they keep selling on Shopee/Tokopedia? If yes, do they need stock synced (P2)?
   - **Answered 2026-11-19 (Iwan):** yes, on five marketplaces, with pricing, stock sync and replenishment (R23–R25). Timing is open question 11.
4. Brevo or Mailchimp for email marketing?
5. Instagram Business account available for the Graph API?
6. Do they have a brand guide (logo, colors, fonts), or does the design start from the template mood? Either way they can change it later in A17. We need the logo as a PNG (transparent, ≥ 1000 px wide) since SVG uploads are blocked (D30).
7. Which couriers should be enabled in KiriminAja? Does their account cover same-day or instant couriers from the store's area (the `sameday` tier)?
8. Do they accept returns for opened food or treats? This sets the Shipping & Return policy text and the refund flow. **Draft written** in `docs/content/kebijakan-pengiriman.html`; it proposes: report damage, wrong item or expiry within 2 x 24 hours with photo/video; no returns on opened food or for change of mind; refund to the original payment method; same-day packing before 15.00 WIB. The client must confirm each before the page is published.
9. Should pickups be booked through KiriminAja (automatically after payment, or by the admin from A4), or will they keep shipping their own way and type in the resi? KiriminAja may only track parcels booked through it, so this also decides how R17 tracking works.
10. Which email should be the SUPERADMIN (R21)? It has to be an inbox they actually check, since every login goes through it.
11. Marketplace channels (R23–R25): are they needed at launch, or after (P2)? Which of TikTok Shop, Shopee, Tokopedia, Blibli and Lazada do they sell on today, and can they register as developers or partners on each (each platform approves API access separately)?
12. Which products have a warranty, and how long? Food and treats usually have an expiry date, not a warranty, so for most of the catalog the warranty would be 0 (R25).
13. What should N be at minimum? Ask their accountant: Indonesian tax rules require keeping bookkeeping records for years (commonly cited as 10), which may be longer than any warranty (R25).
14. Which seller programs are they in on each platform (e.g. Shopee Gratis Ongkir XTRA, Promo XTRA+), and what fees does each charge for their categories? The calculator needs these rates (R23).
15. Ads and privacy (R26): which ad platforms do they run today (Meta, TikTok, Google), and who builds the ad links? They need UTM tags on every link (`docs/ga4-setup.md`). Is there a privacy policy page (Kebijakan Privasi) that can name Google Analytics, what it measures and how to withdraw consent? UU PDP expects one.
16. **Public address.** The contact page map (P12) shows only district, city and province, because the shipping origin looks like a home address. Does the client want the full street shown and a pin on the map?
17. **Push notifications (R27):** are promo broadcasts (A24) wanted at launch, or only order updates? Who may send them? Is 4 hours the right "paid but not processed" alert for staff, and should staff get alerts outside working hours?
