export default {
  async rewrites() {
    const url = process.env.LIVE_API_ORIGIN;
    if (!url) return [];
    return [
      "broadcasts/:path*",
      "live/session/",
      "live/preferences/",
      "live/reminders/:id/",
      "jwt/create/",
      "jwt/refresh/",
      "logout/",
      "users/",
      "users/reset_password/",
      "artists/:id/follow/",
      "artists/:id/is-following/",
    ].map((p) => ({
      source: "/api/" + p,
      destination: new URL("/api/" + p, url).href.replaceAll("%3A", ":"),
    }));
  },
  skipTrailingSlashRedirect: true,
};
