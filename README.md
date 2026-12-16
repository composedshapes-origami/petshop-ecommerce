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
# .env: DOMAIN=…, strong POSTGRES_PASSWORD, PROXY_SECRET,
#       JWT_SECRET, AUTH_CODE_SECRET, SMTP_*, BACKUP_RCLONE_REMOTE (see .env.example)
docker compose -f compose.yaml -f compose.prod.yaml up -d --build
```

`migrate` runs `alembic upgrade head` and `media-init` hands the `media` volume to the app user first; the backend and worker start only if both succeed. Production always uses Midtrans and KiriminAja (`PAYMENT_GATEWAY`/`SHIPPING_PROVIDER` are pinned) and SMTP with STARTTLS (`SMTP_STARTTLS=false` in `.env` turns it off). Use a hex `POSTGRES_PASSWORD` (`openssl rand -hex 32`): `/ @ # ? :` break the database URL. If the SMTP provider restricts sending IPs (Brevo "Authorised IPs"), add the server's IP. The backend, worker and migrate share one production environment. Uploaded images live on the `media` volume and Caddy serves them at `https://DOMAIN/media`, the same setup as the Render Disk (D43). No S3 needed.

Caddy gets the HTTPS certificate automatically. Backups run nightly at 02:00 WIB: the database dump plus a `media-*.tar.gz` of the images.

## Deploy on Render (demo)

`render.yaml` defines `petshop-backend`, `petshop-frontend`, `petshop-db` and the cron jobs `petshop-data-retention`, `petshop-expire-orders` and `petshop-push-alerts` (D34, D36, R25, R27). The backend is on **Starter ($7/month) with a 1 GB Render Disk ($0.25/month)** for images (D43); the rest is free. In Render: **New → Blueprint**, then pick this repo.

After the first sync, set these to the real URLs and redeploy:

| Service | Variable | Value |
|---|---|---|
| `petshop-backend` | `APP_URL` | `https://<frontend>.onrender.com` |
| `petshop-backend` | `CORS_ORIGINS` | `["https://<frontend>.onrender.com"]` |
| `petshop-backend` | `MEDIA_PUBLIC_URL` | `https://<backend>.onrender.com/media` |
| `petshop-frontend` | `API_INTERNAL_URL` | `https://<backend>.onrender.com` |
| `petshop-frontend` | `IMAGE_ORIGINS` | `https://<backend>.onrender.com` (CSP img-src, so images load) |
| `petshop-data-retention` | `BACKEND_URL` | `https://<backend>.onrender.com` (the public URL; plain http gets a 308) |
| `petshop-expire-orders` | `BACKEND_URL` | Same as above |
| `petshop-backend` | `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT` | Push notifications (R27, D46). Generate the pair once with `npx web-push generate-vapid-keys`, keep the private key secret, set the subject to `mailto:<store email>`. Empty = push off. Changing the keys invalidates every existing subscription |
| `petshop-frontend` | `GA_MEASUREMENT_ID` | The shop's `G-XXXXXXXXXX` GA4 ID. Leave empty for no analytics (R26, D42; owner how-to: `docs/ga4-setup.md`) |

Also needed on the backend:

- `SUPERADMIN_EMAIL`
- `SMTP_USER`, `SMTP_PASSWORD` and `MAIL_FROM`. Without working email nobody can log in. If Brevo's Authorized IPs is on, allow the ranges under **Connect → Outbound**. Admin login shows the code screen even when sending fails, so check the backend logs.
- Images: nothing else to set. `STORAGE_BACKEND=local` and `MEDIA_DIR=/var/data/media` are in `render.yaml`, and the disk is mounted there. Only files on the disk survive a deploy.

Security (D39), already in `render.yaml`:

- `PROXY_SECRET` is generated on the backend and copied to the frontend (`fromService`). The backend refuses to start in production without it. If the frontend's copy is empty after the first sync, redeploy the frontend once the backend shows the value (**petshop-frontend → Manual Deploy → Deploy latest commit**).
- `CLIENT_IP_SOURCE=true-client-ip` (backend) and `TRUST_PROXY=1`, `CLIENT_IP_HEADER=true-client-ip` (frontend) read the shopper's IP from Render's edge.
- `CSP_REPORT_ONLY=true` on the frontend: the CSP only reports at first. When the frontend logs show no `CSP report` lines after some browsing (shop, checkout with Snap, admin), set it to `false` and redeploy.
- `IMAGE_ORIGINS` on the frontend must be the backend's origin, because images load from its `/media` (D43). If they ever move to a bucket, use the bucket's origin instead.

Check after a deploy: `curl -sI https://<frontend>.onrender.com/` should show `Strict-Transport-Security`, `Content-Security-Policy(-Report-Only)`, `X-Frame-Options` and friends.

Scheduled jobs (no worker on Render):

- **Data retention (R25)** is the cron job `petshop-data-retention`, monthly at 03:30 WIB on the 2nd. It runs `deploy/render/run_job.py data-retention`, which POSTs `/api/v1/jobs/data-retention` with the backend's `JOBS_SECRET` (copied by `fromService`). To test it: **petshop-data-retention → Trigger Run**, then check the log line and **Retensi Data → Terakhir dijalankan** in the admin. Render bills cron jobs per running minute, with a small monthly minimum.
- **Expiry backstop (D9, D36)** is the cron job `petshop-expire-orders`, daily at 00:00 WIB (`0 17 * * *` UTC). It runs `deploy/render/run_job.py expire-orders`: unpaid orders past their payment window are checked with Midtrans' Status API, then expired (stock and voucher released) or marked paid. The log line shows `{"checked": …, "expired": …, "paid": …}`. Shop requests also sweep lazily, so an order left unpaid overnight with no visitors can hold its stock until the next run.
- **Push alerts (R27, D46)** is the cron job `petshop-push-alerts`, every 10 minutes. It runs `deploy/render/run_job.py push-alerts`: the 30-minute payment reminder, paid orders not processed after 4 hours, reorder dates, marketplace connections about to expire and scheduled A24 broadcasts, then sends what's queued. It does nothing until the VAPID keys are set. Pushes caused by a request (payment received, shipped, new order) don't wait for it: the API sends them right after the commit.
- `marketplace-sync` can be added the same way once a real platform is connected (R24).

The free database expires after 30 days, so don't keep real customer data on it.

## Analytics (GA4) and ad sources

The storefront loads Google Analytics 4 only when `GA_MEASUREMENT_ID` is set on the frontend **and** the visitor clicks "Terima" in the cookie banner. Leave it empty in dev and tests. Every order also stores the first UTM / click-ID link the buyer came from, and **Laporan → Sumber Iklan** (`/admin/reports/attribution`) shows orders and revenue per source, medium and campaign. **Laporan → Kata Kunci Populer** (`/admin/reports/search-terms`) shows what shoppers search for in the shop and what finds nothing (organic Google keywords are in Search Console). How to create the GA4 property and tag ad links: [`docs/ga4-setup.md`](docs/ga4-setup.md).
