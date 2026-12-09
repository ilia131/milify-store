# Milify Desktop

Next.js client for listening subscriptions, payment results, and the music player. It uses the existing Milify account and Django API.

## Running

1. Set the backend origin in `MILIFY_API_ORIGIN` before both the Next.js build and startup.
2. Run `npm ci`, `npm run build`, and `npm start` from this directory. The default port is 3006.
3. Build from a checkout containing the top-level `frontend` directory. The music player imports the shared ad schedule from that directory.
4. Run `python manage.py migrate` against the intended Django database. Set these Django environment variables through the deployment secret manager or host configuration.

| Variable | Expected value |
| --- | --- |
| `ZIBAL_MERCHANT` | Merchant provisioned for the intended environment |
| `ZIBAL_SUBSCRIPTION_CALLBACK_URL` | Public HTTPS Django URL ending in `/api/subscriptions/zibal/callback/` |
| `DJANGO_FRONTEND_URL` | HTTPS origin of the PWA |
| `MILIFY_DESKTOP_ORIGIN` | HTTPS origin of Desktop |
| `CSRF_TRUSTED_ORIGINS` | Exact authorized frontend origins, including Desktop |

The subscription flow shares the existing merchant HTTP client. The merchandise callback continues to use `ZIBAL_CALLBACK_URL`. Both browser clients receive an account-owned receipt from Django. Only server verification can activate a subscription. A gateway request whose outcome is unknown stays pending and is held for operator reconciliation before retrying. Investigate it in the provider dashboard using the Milify payment UUID sent as `orderId`.

The Desktop link opens the existing PWA at `https://milify.ir`. Browser installation runs on that origin. Desktop uses its own host-scoped authentication cookies.

## Verification

Run `python manage.py test subscriptions.test_zibal ads.tests listening_rooms.tests artist_merchandise.tests` with a disposable PostgreSQL database. The tests cover both checkout clients, callback status, amount matching, receipt ownership, duplicate attempts, and ad entitlement. They mock provider replies. A deployment test requires an approved Zibal sandbox merchant and a public HTTPS callback. Keep any production funds and production credentials out of that test.
