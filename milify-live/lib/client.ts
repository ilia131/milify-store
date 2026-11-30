let refresh: Promise<boolean> | null = null;
async function csrfToken() {
  const r = await fetch("/api/live/session/", {
    cache: "no-store",
    credentials: "same-origin",
  });
  if (!r.ok) throw Error("نشست در دسترس نیست");
  return ((await r.json()) as { csrf: string }).csrf;
}
export async function api<T>(
  path: string,
  method = "GET",
  body?: FormData | Record<string, unknown>,
): Promise<T> {
  const headers: Record<string, string> = {};
  if (method !== "GET") headers["X-CSRFToken"] = await csrfToken();
  if (body && !(body instanceof FormData))
    headers["Content-Type"] = "application/json";
  const send = () =>
    fetch("/api/" + path, {
      method,
      headers,
      credentials: "same-origin",
      body:
        body instanceof FormData
          ? body
          : body
            ? JSON.stringify(body)
            : undefined,
      cache: "no-store",
    });
  let r = await send();
  if (r.status === 401 && !path.startsWith("jwt/")) {
    refresh ??= csrfToken()
      .then((csrf) =>
        fetch("/api/jwt/refresh/", {
          method: "POST",
          headers: { "X-CSRFToken": csrf, "Content-Type": "application/json" },
          body: "{}",
        }),
      )
      .then((v) => v.ok)
      .finally(() => {
        refresh = null;
      });
    if (await refresh) r = await send();
  }
  if (!r.ok)
    throw Error(
      r.status === 401 || r.status === 403
        ? "ورود یا مجوز دسترسی لازم است."
        : r.status === 429
          ? "برای ارسال دوباره کمی صبر کنید."
          : "درخواست پذیرفته نشد. اطلاعات را بررسی کنید.",
    );
  return r.status === 204 ? (undefined as T) : r.json();
}
