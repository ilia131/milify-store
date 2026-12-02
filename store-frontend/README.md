# Milify Store

Independent Next.js storefront for `store.milify.ir`. It uses the central Milify Django API.

```sh
npm ci
cp .env.example .env.local
npm run dev
npm run typecheck
npm run build
```

For production, set `STORE_ORIGIN=https://store.milify.ir` and `MILIFY_API_ORIGIN=https://api.milify.ir` (or the trusted internal Django origin). Neither is a public browser variable. The browser calls the Store BFF on its own origin. No direct CORS configuration is needed for these requests. The BFF checks the configured frontend Origin on mutations and uses host-only, HttpOnly session cookies. HTTPS enables Secure cookies. The Store uses central identities and has an independent browser session.

The Dockerfile runs the standalone Next.js output on port 3001. Build it with this directory as context. `/healthz` verifies the Store process. Check the Django endpoint separately. Configure DNS and TLS on the infrastructure host and use `../deploy/nginx-store.conf.example` for routing.

Set `STORE_TEST_ORIGIN` to a running Store pointed at a migrated **test** Django database, then run `npm test`. It exercises public catalog, SEO and BFF boundaries. No production test credentials are included.

WhatsApp support is shown in the footer, product pages, and checkout. To override the public number, set `NEXT_PUBLIC_STORE_WHATSAPP_NUMBER` before building. Use the approved number in international format with its country code, without spaces. An explicitly empty value hides WhatsApp support. Set `NEXT_PUBLIC_STORE_SUPPORT_HOURS`, `NEXT_PUBLIC_STORE_PREPARATION`, and `NEXT_PUBLIC_STORE_EXCHANGE_POLICY` only for confirmed information applicable across the storefront. Unset items are omitted.
