# Petshop E-commerce: coding style

How code in this repo is written. `CLAUDE.md` says *what* to build, and this file says *how* to write it. Nothing has been built yet, so these are the rules to start with. Once code exists, new code should read like the code around it.

## Repo layout

```
petshop-ecommerce/
├── compose.yaml              # dev: db, backend, worker, frontend, mailpit, s3 (SeaweedFS)
├── compose.prod.yaml         # prod overlay: proxy (Caddy), backup, no dev mail/S3, no bind mounts
├── .env.example              # every env var, with safe dummy values
├── backend/
│   ├── pyproject.toml        # uv
│   ├── alembic/              # migrations
│   ├── app/
│   │   ├── main.py           # app factory, routers, middleware
│   │   ├── core/             # config, db session, security, ids (uuid7), errors, logging
│   │   ├── models/           # SQLModel table=True classes, one file per aggregate
│   │   ├── schemas/          # Pydantic request/response models (…Create, …Update, …Read)
│   │   ├── api/v1/           # routers: thin, one file per resource; admin/ subfolder
│   │   ├── services/         # business logic: cart, checkout, orders, stock, vouchers, reports
│   │   ├── integrations/     # midtrans/, shipping/ (kiriminaja), email/, storage/
│   │   └── worker/           # scheduled jobs + outbox sender
│   └── tests/
├── frontend/
│   ├── package.json          # bun
│   ├── react-router.config.ts
│   ├── app/
│   │   ├── routes.ts         # route config (storefront SSR, account/checkout/admin client)
│   │   ├── routes/           # route modules
│   │   ├── components/       # ui/ (primitives), layout/, product/, cart/, checkout/, admin/
│   │   ├── api/
│   │   │   ├── generated/    # swagger-typescript-api output — never edit
│   │   │   ├── client.ts     # configured instance (base URL, auth header, refresh retry)
│   │   │   └── queries/      # React Query hooks + query key factories
│   │   ├── stores/           # Zustand: guestCart, guestWishlist, ui, session
│   │   ├── lib/              # formatRupiah, analytics (GA4/Pixel), seo helpers
│   │   └── styles/theme.css  # Tailwind v4 @theme tokens
│   └── tests/ , e2e/
└── docs/                     # design-references/, user manual, runbook
```

## Backend (Python)

### General
- Python 3.14, `from __future__ import annotations` isn't needed. Fully type every function, and Pyright runs in **strict** mode.
- Ruff handles both linting and formatting, with a line length of 100. Don't hand-format.
- Everything is async: async routes, `AsyncSession`, `httpx.AsyncClient` for third-party calls. Never call blocking I/O from a route. Pillow work goes through `anyio.to_thread.run_sync`.
- **Money is `int` rupiah** (D16). Don't use `float` anywhere near prices.
- **Time:** always `datetime` with `tzinfo=UTC`. Columns are `timestamptz`. Convert to WIB only for display.

### Layers
- **Routers** (`api/v1/`) parse input, check auth, call one service function and return a schema. No queries or business rules in routers.
- **Services** (`services/`) hold the rules (stock reservation, voucher validation, cart merge). Public and auth services own the transaction boundary. **Admin services only `flush()`**: the request's `AuditDep` commits, together with the activity log row (D27, D32). They take an `AsyncSession` and plain arguments, and return models or domain dataclasses. They never return HTTP responses.
- **Integrations** (`integrations/`) wrap each third-party API behind a small interface (`ShippingProvider`, `PaymentGateway`, `EmailSender`, `ObjectStorage`). Services depend on the interface. Tests use fakes.

### Models and schemas
- Table models: `class Product(ProductBase, table=True)` with `id: UUID = Field(default_factory=new_id, primary_key=True)`. Always use `new_id()` from `app.core.ids`, never `uuid4`.
- Schemas: `ProductBase` (shared fields), `ProductCreate`, `ProductUpdate` (all optional), `ProductRead`. Read schemas use `model_config = ConfigDict(from_attributes=True)`.
- Don't return table models from routes. Always use a `…Read` schema so the OpenAPI types stay deliberate.
- Each table name is a plural snake_case word (`order_items`). Each foreign key is `<thing>_id`.
- Every table has `created_at` and `updated_at`, and soft delete via `deleted_at` applies only to products, variants and blog posts.

### OpenAPI (it feeds the frontend)
- Every route sets `response_model`, `status_code`, `summary` and `tags`.
- Operation IDs come from `generate_unique_id_function` as `<tag>_<function_name>` (D3). Name route functions as verbs: `list`, `get`, `create`, `update`, `delete`, `merge`, `preview`.
- Errors use one shape: `{"error": {"code": "OUT_OF_STOCK", "message": "...", "details": {...}}}`. Codes are `SCREAMING_SNAKE`, and the frontend switches on `code`, never on `message`.

### Database and migrations
- Generate with `alembic revision --autogenerate -m "..."`, then **read and fix** the result before committing.
- Never edit a migration that has run anywhere except your laptop. Add a new one instead.
- Hypertables, continuous aggregates, refresh policies and compression go in migrations with `op.execute()` (D5), with a working `downgrade()`.
- Add an index for every column used in a filter, sort or join. Name indexes `ix_<table>_<cols>`.
- Concurrency-sensitive code (stock, voucher usage counts) uses `SELECT … FOR UPDATE` and locks rows in ID order, **with `.execution_options(populate_existing=True)`**. Otherwise the session's identity map returns the already-loaded, stale row and updates get lost.
- Wide queries (aggregates, many columns) use `sqlalchemy.select` on `sa.inspect(Model).local_table` and run through `app.core.db.fetch_rows` / `fetch_scalar`. SQLModel's typed `select()` only covers a few columns.
- Search uses `like_pattern(q)` with `escape="\\"`. Never build a LIKE pattern by hand.
- Tests create tables with `create_all`. Seed data and views that migrations make (permissions, admin menu, report views) are loaded **from the migration file itself** (see `tests/factories.py`, `tests/conftest.py`), so there's one copy.

### Tests
- pytest + `pytest-asyncio`, with `httpx.AsyncClient` against the app.
- Tests run against a real TimescaleDB started by testcontainers (same image tag as compose), with a transaction rolled back after each test. Don't use SQLite.
- Midtrans and KiriminAja are replaced by fakes behind their interfaces. One opt-in test suite (`-m sandbox`) hits the real sandboxes.
- These must have tests before they're called done: cart merge, stock reservation and release, voucher rules, Midtrans webhook (signature, idempotency, each status), order status transitions, and shipping tier mapping.

## Frontend (TypeScript + React)

### General
- TypeScript strict, plus `noUncheckedIndexedAccess`. Never use `any`. Use `unknown` and narrow it.
- No `enum`s. Use string-literal unions and `as const` objects.
- Use named exports only. The exception is route modules, which React Router requires to have a default export.
- Use 2-space indents, double quotes, semicolons and trailing commas, enforced by Prettier and ESLint.
- File names: `PascalCase.tsx` for components and `camelCase.ts` for everything else. Hook names start with `use`.

### Data
- **The generated API client is the only way to call the backend.** No hand-written `fetch` to `/api`.
- Put every query in `api/queries/<resource>.ts`, with a key factory (`productKeys.list(filters)`, `productKeys.detail(slug)`) and a hook (`useProducts(filters)`).
- Mutations invalidate exact keys and don't refetch the world.
- SSR routes prefetch through the route `loader` into a per-request `QueryClient` and pass it to the client with `HydrationBoundary`. Don't fetch the same data twice.
- The route's default export renders only the `<HydrationBoundary>`; an inner component under it holds the `useQuery` calls (`Product` → `ProductView`). A hook beside the boundary runs before it hydrates, so SSR renders that section empty.
- **Zustand only for browser state** (D4). One store per file in `stores/`, using selectors (`useGuestCart((s) => s.items)`), never the whole store. Persist with the `persist` middleware and a `version` field so the shape can change later.

### Components and UI
- Mobile-first: write the base classes for 375 px, then `md:` and `lg:`.
- Style with Tailwind tokens from `theme.css` only, with no hard-coded hex colors in components. Arbitrary values (`w-[37px]`) need a reason.
- Build interactive primitives on Radix (dialog, dropdown, tabs, accordion, popover). Don't hand-roll focus traps.
- Every image uses `<ProductImage>` / `<Img>`, which sets `srcset`, `sizes`, `width`, `height`, `loading="lazy"` (except the LCP image) and required `alt`.
- Format prices only through `formatRupiah(amount)`, which gives `Rp 125.000`.
- UI text is in Bahasa Indonesia and kept in `app/i18n/id.ts`, so English (P2) is just adding a file. Don't hard-code strings in components.

### SEO and analytics
- Every SSR route exports `meta` (title, description, canonical, OG). Product and article routes also render JSON-LD through `<JsonLd>`.
- Analytics events go through `lib/analytics.ts` (`track("add_to_cart", …)`), which sends to both GA4 and Meta Pixel. Components never call `gtag` or `fbq` directly.

### Tests
- Vitest + Testing Library for components and stores (guest cart, formatting, voucher UI).
- Playwright e2e, Chromium + WebKit, desktop + mobile, covering:
  - browse → add to cart as guest → login → cart merged → checkout → Midtrans sandbox → paid
  - admin: create a product with variants → it shows in the shop

## Git

- `main` is always deployable. Work on `feat/…`, `fix/…` and `chore/…` branches.
- Use Conventional Commits (`feat(cart): merge guest cart on login`), and add the requirement ID in the body when there is one (`Refs: R12, D7`).
- Never commit `.env`, keys, database dumps or customer data. Only `.env.example`.
