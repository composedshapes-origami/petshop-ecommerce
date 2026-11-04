# Petshop E-commerce: status

**As of:** 2026-11-04.

**In one line:** M0 and the email-code login are built, and the full Docker stack runs and passes its checks. CI passes on GitHub (private repo `composedshapes-origami/petshop-ecommerce`). The bid still hasn't been sent (proposal: `Work & Projects/Proposals/2026-11-04 - Petshop E-commerce Website.md`).

## Blockers

| What | Waiting on | Blocks |
|---|---|---|
| Bid accepted + 30% deposit | Client | M1 onwards (M0 was built ahead) |
| Add Iwan's user to the `docker` group | Iwan | Claude running and debugging the stack itself. For now Iwan starts it with `sudo` |
| D11: transactional email provider (Brevo or Mailchimp) | Client | **M3 login** (D21: no email, no login), R19, M8 |
| SUPERADMIN email (open question 9) | Client | Production start (D22) |
| Open questions 1–8 in `requirements.md` §12 | Client | Shipping origin, product import, design |
| Midtrans and RajaOngkir sandbox accounts (in the client's name) | Client | M4 |

## Milestones (12-week plan from the proposal)

| # | Milestone | Weeks | Covers | Status |
|---|---|---|---|---|
| M0 | Scaffold: compose, backend app factory, uuid7 ids, Alembic + TimescaleDB, RR7 frontend, `api:gen`, CI (lint, types, tests) | 1 | D3, D6, D14, D15 | Done. Docker stack and CI verified |
| M1 | Design in Figma: tokens, mobile + desktop for P1–P19, admin shell. Client approval = payment milestone 2 | 1–2 | V1–V7 | Not started |
| M2 | Catalog backend: products, variants, categories, stock movements, image upload, search and filters | 3–4 | R1–R5, D5, D18 | Not started |
| M3 | Auth + storefront: email-code login (R20, D21), SUPERADMIN bootstrap (R21, D22), Mailpit in dev, header/footer, home, shop, dog/cat, product detail, blog, static pages, wishlist | 4–6 | P1–P5, P9, P11–P19, R7, R20, R21, D17, D21, D22 | Not started |
| M4 | Cart → checkout → pay → ship: guest cart + merge, addresses, RajaOngkir tiers, vouchers, Midtrans Snap + webhook, stock reservation, order statuses, tracking, emails | 6–8 | R8, R12–R19, D7–D10 | Not started |
| M5 | Admin dashboard: products, categories, inventory, orders, payments, customers, vouchers, content, reports + best sellers (continuous aggregates), Excel export, Menu Builder + Roles & Permissions with usednd-menu, SUPERADMIN adds/suspends staff by email, Roles/Permissions/RBAC per action, API permission checks, admin activity log (hypertable, SUPERADMIN-only, 18 months), D3 charts, admin data live on the storefront, store branding (versioned, CSS variables) | 8–10 | A1–A17, R22, D19, D20, D24–D29, D31 | Not started |
| M6 | Marketing + SEO: meta, JSON-LD, sitemap, GA4 + Pixel events, Search Console, WhatsApp, Instagram, newsletter | 9–10 | M1–M8 | Not started |
| M7 | Hardening + launch: Lighthouse ≥ 90, security pass (ZAP scan, CSP enforced, headers, CORS refusals), backups + restore drill, prod compose + Caddy + SSL, user manual, runbook, training | 11–12 | N1–N8, D30 | Not started |

## Requirement tracker

Only the items that are started, done or at risk go here. Everything else is "Not started".

| ID | Status | Note |
|---|---|---|
| R20 | Done (backend + `/masuk`) | Guest-cart merge after login waits for M4 cart tables (TODO in `login.tsx`) |
| R21 | Done | Bootstrap runs in the FastAPI lifespan |
| P17 | Done | Single page, email → code |
| P9 | Shell | Shows email and roles, plus logout. Profile and addresses come later |

## Checks

| Check | Result |
|---|---|
| Backend tests (pytest) | 88 passed on local Postgres 17: auth/bootstrap, D30 security (26), A17 branding (20: public read + ETag, permission checks, draft → publish, contrast refusal, CSS-injection refusal, history/restore/reset, one-draft rule). Earlier 42 also ran on the TimescaleDB container |
| Backend lint / types | ruff clean, pyright strict 0 errors |
| Frontend unit tests (Vitest) | 34 passed (formatRupiah, guest cart, session store, safeNext, brand normalisation/CSS/font faces, contrast) |
| Frontend typecheck / lint / build | Clean |
| Migration | On TimescaleDB 2.31.0 (compose `db`): upgrade head → downgrade base → upgrade head all clean, and `alembic check` finds no drift |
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
| E2E (guest → login → merge → pay) | — |
| Lighthouse mobile (Home, Shop, Product) | — |
| Restore-from-backup drill | — |

## Risks to watch

- **RajaOngkir tiers.** Same-day and next-day availability depends on the courier, route and plan. Confirm the client's plan before promising four tiers (D10).
- **No pickup booking** in RajaOngkir. The client needs to know the resi is entered by hand (D10).
- **Midtrans method codes** (QRIS in Snap). Check them against the current docs in M4 (D8).
- **Re-pack usednd-menu before vendoring.** The React peer fix (`^19.0.0`, its D37) is committed and pushed as `903e5ec` on `main`. Re-pack from that commit or later when vendoring it in M5.
- **Product data.** If the client has no clean spreadsheet, entering the content will eat the timeline. Product entry isn't in the quote.

## Session log
- **2026-11-04 (branding):** built A17 Store branding (D31) ahead of M5.
  - **Backend:** `brand_versions` table (migration 0003, seeded with the theme.css defaults), public `GET /api/v1/brand` with ETag, and admin draft/publish/versions/restore/reset. WCAG AA contrast check on publish, strict hex and font allow-list. `require_permission(menu, action)` exists, superadmin-only until D26.
  - **Frontend:** the root loader injects the published brand as CSS variables. Fonts are self-hosted from `@fontsource` (8 allow-listed), and Google Fonts was removed. Header, footer, titles and the manifest use the store name. New `/admin` shell (neutral theme) and `/admin/branding` with live preview, contrast panel and history. `?brand_preview=1` is the staff-only preview on the real shop.
  - **Checks:** 88 backend tests (+20), 34 frontend (+9), migrations up/down clean, `alembic check` clean. Browser-verified on a local run (3001/8011): edit → contrast block → save → shop preview → publish → SSR shows the new brand → restore → publish back.
  - **Not yet:** logo/favicon uploads (M2), brand in emails, activity log entries.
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
