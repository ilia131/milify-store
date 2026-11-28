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
