# Marketplace connectors (R24, D40, D41, D44)

The admin's **Kanal & Stok** page (A19) connects the shop to TikTok Shop, Shopee, Tokopedia, Blibli and Lazada. Each platform is a `MarketplaceChannel` in `backend/app/integrations/marketplaces/`. Orders come in, take our stock, and the new balance goes back out every 15 minutes (D9, D40). Prices are never pushed.

**Status (2026-11-25):** all four connectors are written and tested against recorded responses. **None has been tried against a real platform yet**, because none has approved our app. Expect small fixes on the first sandbox run; the last section says what is verified and what isn't.

## Turning a platform on

1. **Register an app** on the platform's developer programme, in the client's name (N8). Approval can take weeks.
2. **Register the callback URL**, the same for every OAuth platform:
   `https://<shop domain>/api/v1/marketplace/callback`, today `https://elpoly.com/api/v1/marketplace/callback`.
   It goes through the shop's own domain (the frontend's `/api` proxy, D34), so it must be the domain in `APP_URL`, not `api.elpoly.com`.

   **Shopee** asks for a domain, not the full URL, and it lives on the app, not behind "Get Access":
   - "Get Access" / "Get Access Now" on open.shopee.com is for signing up as a developer and getting into the Console. It doesn't ask for any URL.
   - After that: **Console → App List → your app → Edit**. Fill **Test Redirect URL Domain** with `https://elpoly.com` and save. Use the app's **Test Partner ID** and **Test API Partner Key** with `MARKETPLACE_SANDBOX=true`.
   - For real shops: press **Go Live** on the same app page, fill **Live Redirect URL Domain** with `https://elpoly.com`, and wait for Shopee's review. The **Live Partner ID** and **Live API Partner Key** then appear on the app page; use them with `MARKETPLACE_SANDBOX` empty or `false`. Test and live keys don't mix.
   - Test keys work only on Shopee's current sandbox, `openplatform.sandbox.test-stable.shopee.sg` (the old `partner.test-stable.shopeemobile.com` answers `error_sign` to them). Authorising there needs a **sandbox test shop**: Console → Sandbox → Create Test Account (seller, Indonesia), then log in with its Shop Account and Password on Shopee's page. A real seller account can't authorise against the sandbox.
   - Shopee refuses an authorisation whose redirect isn't on the registered domain. Our redirect is `https://elpoly.com/api/v1/marketplace/callback?state=…`, which matches.
   - These labels come from integration guides, not Shopee's own docs; if your Console names them differently, look for the redirect domain on the app's edit page.
3. **Set the keys** on the backend (`.env`, or Render → petshop-backend → Environment):

   | Setting | What |
   |---|---|
   | `MARKETPLACE_CHANNELS=live` | Turns the real connectors on (`none` by default, `fake` for local runs only) |
   | `MARKETPLACE_TOKEN_KEY` | Encrypts tokens and seller keys at rest. Required with `live`. Make one with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. **Keep it safe: if it changes, every platform must be reconnected.** |
   | `SHOPEE_PARTNER_ID`, `SHOPEE_PARTNER_KEY` | Shopee Open Platform |
   | `TIKTOK_SHOP_APP_KEY`, `TIKTOK_SHOP_APP_SECRET` | TikTok Shop Partner Center. **Also used for Tokopedia** |
   | `TIKTOK_SHOP_SHOP_CODE`, `TOKOPEDIA_SHOP_CODE` | Only if the seller account has several shops: which one is which |
   | `LAZADA_APP_KEY`, `LAZADA_APP_SECRET` | Lazada Open Platform |
   | `BLIBLI_CLIENT_ID`, `BLIBLI_CLIENT_KEY` | Blibli API client |
   | `MARKETPLACE_SANDBOX` | Empty = test hosts unless `APP_ENV=production`. Set `true` to use the sandboxes on the Render demo |

4. **Connect in the admin** (SUPERADMIN only): Kanal & Stok → Hubungkan. OAuth platforms send you to their approval page and back. Blibli asks for the seller's **API Seller Key** (Seller Center → Seller API Manager), seller code and Seller Center username.
5. **Map the SKUs** (Pemetaan SKU tab), then sync.

## How it works

- **Connecting (OAuth):** "Hubungkan" stores a random `state` (hashed, 15 minutes, single use, tied to the SUPERADMIN who clicked) and redirects to the platform. The platform sends the browser to the callback, which checks the state, exchanges the code for tokens, stores them encrypted, writes an activity-log row (D27) and lands back on the page with `?connected=` or `?connect_error=`.
- **Tokens:** an access token about to end (within 10 minutes) is refreshed before a sync. One the platform refuses is refreshed once and the step retried; if that fails, the connection shows **Kedaluwarsa** and the SUPERADMIN reconnects.
- **Disconnecting** deletes the stored tokens. Also revoke the app on the platform's side.
- **Errors:** timeouts, 5xx and rate limits are `MarketplaceUnavailableError`; a failing platform is recorded on its card without stopping the others.

## Per platform

| Platform | Auth | Signing | Orders | Stock update |
|---|---|---|---|---|
| Shopee | `/api/v2/shop/auth_partner`, state in the redirect URL; tokens 4 h / 30 days | HMAC-SHA256(partner key, `partner_id + path + timestamp [+ access_token + shop_id]`), hex | `get_order_list` by update time (15-day windows) + `get_order_detail` | `product/update_stock`, absolute |
| TikTok Shop / Tokopedia | `auth.tiktok-shops.com/oauth/authorize?app_key&state`; token by `/api/v2/token/get`; shop + cipher from `/authorization/202309/shops` | HMAC-SHA256(secret, `secret + path + sorted params + body + secret`), hex; token in `x-tts-access-token` | `order/202309/orders/search` by update time | `product/202309/products/{id}/inventory/update`, absolute, per warehouse |
| Lazada | `auth.lazada.com/oauth/authorize`; `/auth/token/create` | HMAC-SHA256(secret, `path + sorted key+value`), UPPERCASE hex | `/orders/get` by update time + `/orders/items/get` (one item per unit) | `/product/stock/sellable/update`, XML payload, absolute |
| Blibli | Seller's API Seller Key (no OAuth) + Basic auth with our client | Optional `Signature`: base64 HMAC-SHA256 of `METHOD\nmd5(body)\ncontent type\ndate\npath` | `order/orderList` (unverified) | `product/updateProductSummary` with a **difference** (unverified) |

## What is verified, and what isn't

- **Verified from published client code:** the signing of all four platforms (Shopee and TikTok from maintained third-party clients, Lazada from its SDK, Blibli from Blibli's own PHP client), the hosts, the OAuth and token endpoints, and Tokopedia's move to TikTok Shop's API (2025).
- **Written from the platforms' documented formats but not seen live:** most response field names (order items, stock fields), Lazada's sellable-stock endpoint, TikTok's line items being one per unit, and Shopee's `TO_RETURN` handling.
- **Not verified at all: Blibli's order list, product list and stock update paths and fields.** Blibli's API docs are behind a JavaScript page. They are in `PATHS` and the `_parse_*` functions in `blibli.py`, so the first sandbox call can correct them in one place.
- **Known limits:** an order's lines are fixed at first import, so an item cancelled later in a partly cancelled order keeps its stock until the whole order is cancelled. Platform webhooks aren't used yet; the 15-minute sync is the only path.
