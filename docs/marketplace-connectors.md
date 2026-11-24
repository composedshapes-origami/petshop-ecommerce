# Marketplace connectors (R24, D40, D41)

Only a fake connector exists (`backend/app/integrations/marketplaces/fake.py`, `MARKETPLACE_CHANNELS=fake`, refused in production). A real one is a class that implements `MarketplaceChannel` in `backend/app/integrations/marketplaces/`, plus a branch in `get_marketplace_channel()`. Don't start one before the client answers open question 11 (launch or P2, which platforms) and the platform approves API access, which can take weeks.

## What every real connector needs

- **An approved app** on the platform's developer or partner programme, registered in the client's name (N8). The keys go in `.env` and `render.yaml`, never in the repo.
- **The platform's own authorisation flow.** "Hubungkan" in A19 (SUPERADMIN only) must redirect to the platform and come back with a code. `connect(code)` exchanges it for tokens. That needs a callback route (`GET /api/v1/marketplace/{platform}/callback`, exempt from the Origin check, `state` tied to the SUPERADMIN's session) that isn't built yet.
- **Encrypted tokens.** A migration adds `access_token_enc`, `refresh_token_enc` and `token_expires_at` to `marketplace_connections`, encrypted with a key from `.env` (for example Fernet with `MARKETPLACE_TOKEN_KEY`). `refresh_token()` runs before each sync when the token is close to expiry. A refused refresh raises `AppError("MARKETPLACE_TOKEN_EXPIRED", …)`, and the sync marks the connection `expired`.
- **Errors as `MarketplaceUnavailableError`.** Timeouts, 5xx and rate limits become that error, so a failing platform is recorded without stopping the others. `httpx` keeps certificate checks on (D30).
- **Status mapping** to `unpaid | paid | shipped | completed | cancelled | returned`. Only `cancelled` and `returned` give stock back.
- **Webhooks, where offered,** call the same import for one order, after checking the platform's signature. The 15-minute sync stays as the backstop.
- **Rate limits.** `orders(since)` pages through results. `push_stock` only runs for SKUs whose listed stock differs from ours.
- **Prices are never pushed** (D40).

## Per platform (check each against the live docs before building)

| Platform | Programme and auth | Orders | Stock | Notes |
|---|---|---|---|---|
| TikTok Shop | TikTok Shop Partner Center app (Indonesia seller), app key + secret, OAuth shop authorisation, signed requests | Order API (list + detail), webhooks for order status | Product API inventory update | Probably also covers Tokopedia shops that moved to TikTok Shop |
| Shopee | Shopee Open Platform partner (partner_id + key), shop authorisation link, HMAC-signed calls | `v2.order.get_order_list` / `get_order_detail`, push mechanism | `v2.product.update_stock` | Access token about 4 h, refresh token about 30 days |
| Tokopedia | First check whether the shop now runs on TikTok Shop's API. If not: Tokopedia Open API `fs_id` + client credentials | Order endpoints, webhooks registered per `fs_id` | Stock update endpoint | Tokopedia joined TikTok Shop in 2024 |
| Blibli | Blibli Seller API (Seller Center → API integration): API key + seller code | Order list/detail, polling | Product stock update | No webhooks confirmed |
| Lazada | Lazada Open Platform app (Indonesia), app key + secret, seller OAuth, signed calls | `GetOrders` / `GetOrderItems`, push messages | `UpdatePriceQuantity` (send the quantity only) | |

The same text is in `CONNECTOR_NOTES` and shows on each platform card in A19.
