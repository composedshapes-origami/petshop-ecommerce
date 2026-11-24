# Petshop E-commerce

Direct-to-customer shop for dog and cat treats, snacks and supplies. It has a storefront and an admin dashboard.
Spec: `requirements.md`. Architecture: `decisions.md`. Progress: `project_status.md`.

## Run it

```bash
cp .env.example .env
docker compose up -d --build
```

| URL | What |
|---|---|
| http://localhost:3000 | Storefront (React Router SSR) |
| http://localhost:8000/api/docs | API docs (Swagger UI, dev only). Port is `BACKEND_PORT` in `.env` |
| http://localhost:8000/api/v1/health | Health: API, database, TimescaleDB |
| http://localhost:8025 | Mailpit: every email sent in dev, including login codes |
| http://localhost:8333 | SeaweedFS S3 API (dev image storage) |

The backend runs `alembic upgrade head` on start in dev.

## Everyday commands

```bash
# Backend (uv, Python 3.14)
cd backend
uv sync
uv run pytest -q
uv run ruff check . && uv run ruff format . && uv run pyright
uv run alembic revision --autogenerate -m "add products"   # then READ and fix it

# Frontend (Bun, Node 24)
cd frontend
bun install
bun run api:gen      # regenerate the TS client from FastAPI (no server needed)
bun run dev          # http://localhost:3000, proxies /api to :8000
bun run typecheck && bun run lint && bun run test && bun run build
```

`bun run api:gen` dumps the OpenAPI schema with `python -m app.openapi_dump` and regenerates `frontend/app/api/generated/`. Commit both. CI fails if they're stale.

## Demo data

Checkout isn't built yet, so seed orders to see the admin with data (refuses to run in production, and does nothing if products exist):

```bash
cd backend && uv run python -m app.dev_seed
```

Log in at `/admin/masuk` with `SUPERADMIN_EMAIL`. The code is in Mailpit. Without S3, set `STORAGE_BACKEND=local` and `S3_PUBLIC_URL=http://localhost:8000/media`.

## Production

```bash
# .env: APP_ENV=production, DOMAIN=…, strong POSTGRES_PASSWORD, S3_*, BACKUP_RCLONE_REMOTE
docker compose -f compose.yaml -f compose.prod.yaml up -d --build
docker compose -f compose.yaml -f compose.prod.yaml exec backend alembic upgrade head
```

Caddy gets the HTTPS certificate automatically. Backups run nightly at 02:00 WIB.

## Deploy on Render (demo)

`render.yaml` defines `petshop-backend`, `petshop-frontend` and `petshop-db` on the free plan (D34). In Render: **New → Blueprint**, then pick this repo.

After the first sync, set these to the real URLs and redeploy:

| Service | Variable | Value |
|---|---|---|
| `petshop-backend` | `APP_URL` | `https://<frontend>.onrender.com` |
| `petshop-backend` | `CORS_ORIGINS` | `["https://<frontend>.onrender.com"]` |
| `petshop-frontend` | `API_INTERNAL_URL` | `https://<backend>.onrender.com` |
| `petshop-frontend` | `GA_MEASUREMENT_ID` | The shop's `G-XXXXXXXXXX` GA4 ID. Leave empty for no analytics (R26, D42; owner how-to: `docs/ga4-setup.md`) |

Also needed on the backend:

- `SUPERADMIN_EMAIL`
- `SMTP_USER`, `SMTP_PASSWORD` and `MAIL_FROM`. Without working email nobody can log in. If Brevo's Authorized IPs is on, allow the ranges under **Connect → Outbound**. Admin login shows the code screen even when sending fails, so check the backend logs.
- `S3_*`. Without a bucket, image uploads fail.

The free database expires after 30 days, so don't keep real customer data on it.

## Analytics (GA4) and ad sources

The storefront loads Google Analytics 4 only when `GA_MEASUREMENT_ID` is set on the frontend **and** the visitor clicks "Terima" in the cookie banner. Leave it empty in dev and tests. Every order also stores the first UTM / click-ID link the buyer came from, and **Laporan → Sumber Iklan** (`/admin/reports/attribution`) shows orders and revenue per source, medium and campaign. **Laporan → Kata Kunci Populer** (`/admin/reports/search-terms`) shows what shoppers search for in the shop and what finds nothing (organic Google keywords are in Search Console). How to create the GA4 property and tag ad links: [`docs/ga4-setup.md`](docs/ga4-setup.md).
