import { fileURLToPath } from "node:url";

const routes = [
  "live/session/", "live/login/", "live/refresh/", "logout/",
  "subscriptions/plans/", "subscriptions/listening-entitlement/",
  "subscriptions/zibal/checkout/", "subscriptions/zibal/payments/:id/",
  "fresh-tracks/", "player/:id/stream/",
  "ads/advertisements/", "ads/advertisements/:id/impression/",
  "ads/advertisements/:id/click/",
];

export default {
  turbopack: { root: fileURLToPath(new URL("..", import.meta.url)) },
  skipTrailingSlashRedirect: true,
  async rewrites() {
    if (!process.env.MILIFY_API_ORIGIN) return [];
    const origin = new URL(process.env.MILIFY_API_ORIGIN).origin;
    return routes.map((route) => ({
      source: "/api/" + route,
      destination: origin + "/api/" + route,
    }));
  },
};
