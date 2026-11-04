# Petshop E-commerce: status

**As of:** 2026-11-04.

**In one line:** M0 (scaffold) is built and its checks pass locally. The full Docker stack hasn't been booted yet, because this machine's user isn't in the `docker` group. The bid still hasn't been sent (proposal: `Work & Projects/Proposals/2026-11-04 - Petshop E-commerce Website.md`).

## Blockers

| What | Waiting on | Blocks |
|---|---|---|
| Bid accepted + 30% deposit | Client | M1 onwards (M0 was built ahead) |
| Add Iwan's user to the `docker` group | Iwan | Booting the stack locally |
| D11: transactional email provider (Brevo or Mailchimp) | Client | **M3 login** (D21: no email, no login), R19, M8 |
| SUPERADMIN email (open question 9) | Client | Production start (D22) |
| Open questions 1–8 in `requirements.md` §12 | Client | Shipping origin, product import, design |
| Midtrans and RajaOngkir sandbox accounts (in the client's name) | Client | M4 |

## Milestones (12-week plan from the proposal)

| # | Milestone | Weeks | Covers | Status |
|---|---|---|---|---|
| M0 | Scaffold: compose, backend app factory, uuid7 ids, Alembic + TimescaleDB, RR7 frontend, `api:gen`, CI (lint, types, tests) | 1 | D3, D6, D14, D15 | Built. Docker boot + CI run not verified |
| M1 | Design in Figma: tokens, mobile + desktop for P1–P19, admin shell. Client approval = payment milestone 2 | 1–2 | V1–V7 | Not started |
| M2 | Catalog backend: products, variants, categories, stock movements, image upload, search and filters | 3–4 | R1–R5, D5, D18 | Not started |
| M3 | Auth + storefront: email-code login (R20, D21), SUPERADMIN bootstrap (R21, D22), Mailpit in dev, header/footer, home, shop, dog/cat, product detail, blog, static pages, wishlist | 4–6 | P1–P5, P9, P11–P19, R7, R20, R21, D17, D21, D22 | Not started |
| M4 | Cart → checkout → pay → ship: guest cart + merge, addresses, RajaOngkir tiers, vouchers, Midtrans Snap + webhook, stock reservation, order statuses, tracking, emails | 6–8 | R8, R12–R19, D7–D10 | Not started |
| M5 | Admin dashboard: products, categories, inventory, orders, payments, customers, vouchers, content, reports + best sellers (continuous aggregates), Excel export, Menu Builder + Roles & Permissions with usednd-menu, API permission checks | 8–10 | A1–A14, D19, D20 | Not started |
| M6 | Marketing + SEO: meta, JSON-LD, sitemap, GA4 + Pixel events, Search Console, WhatsApp, Instagram, newsletter | 9–10 | M1–M8 | Not started |
| M7 | Hardening + launch: Lighthouse ≥ 90, security pass, backups + restore drill, prod compose + Caddy + SSL, user manual, runbook, training | 11–12 | N1–N8 | Not started |

## Requirement tracker

Only the items that are started, done or at risk go here. Everything else is "Not started".

| ID | Status | Note |
|---|---|---|
| (none yet) | | |

## Checks

| Check | Result |
|---|---|
| Backend tests (pytest) | 10 passed (uuid7 ordering, health ok/degraded/down, error shape, operation ids) |
| Backend lint / types | ruff clean, pyright strict 0 errors |
| Frontend unit tests (Vitest) | 12 passed (formatRupiah, guest cart incl. persist + rehydrate) |
| Frontend typecheck / lint / build | Clean |
| Migration | Renders offline. Against plain Postgres 17 it fails at `CREATE EXTENSION timescaledb`, as it should. Not yet run on TimescaleDB |
| Live check (local, no Docker) | SSR home shows health from the API, `/api` proxy works, unknown route returns 404, guest cart survives reload and remove updates the badge, no horizontal scroll at 375 px |
| Docker Compose | `config` validates (dev and prod overlay). Not booted |
| CI workflow | Written, never run (no GitHub remote yet) |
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

- **2026-11-04:** wrote `CLAUDE.md`, `requirements.md`, `coding_style.md`, `decisions.md` and this file from the client brief, Iwan's stack list and 16 Petly screenshots (saved in `docs/design-references/`).
- **2026-11-04:** Iwan accepted D1 (React 19) and D2 (React Router v7 framework mode with SSR). The stack is final, and the scaffold is blocked only by the bid.
- **2026-11-04:** added usednd-menu for the Menu Builder (A13), Roles & Permissions (A14) and the admin sidebar. Decided it's vendored as a `.tgz` and the API enforces grants (D19, D20). Custom staff roles replace the P2 "Staff" role.
- **2026-11-04:** built M0.
  - Backend: FastAPI app factory, UUIDv7 ids, async SQLModel session, one error shape, readable operation ids, `/api/v1/health`, Alembic baseline (TimescaleDB extension), APScheduler worker.
  - Frontend: React Router 7 SSR, Tailwind v4 tokens, generated client + React Query with SSR hydration, Zustand guest cart, header/footer/home/cart/404 shells.
  - Infra: compose (dev + prod overlay with Caddy and backups), `.env.example`, GitHub Actions CI.
  - Upgraded local uv 0.8 → 0.13.7 to get the final Python 3.14 (rc2 broke Pydantic).
- **2026-11-04:** switched to passwordless login. Everyone uses email + 6-digit code, and there's no register page (R20, D21, which supersedes D17's password parts). Added the SUPERADMIN from `SUPERADMIN_EMAIL` as the first user (R21, D22). Renamed the system role `admin` → `superadmin`. Docs only, no code changed yet.
