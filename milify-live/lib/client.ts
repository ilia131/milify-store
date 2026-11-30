export type LiveUser = { id: number; username: string; can_broadcast: boolean };
type Session = { csrf: string; authenticated: boolean; user: LiveUser | null };

async function session(signal?: AbortSignal): Promise<Session> {
  const response = await fetch("/api/live/session/", {
    cache: "no-store", credentials: "same-origin", signal,
  });
  if (!response.ok) throw Error("نشست در دسترس نیست.");
  return response.json();
}

let refreshing: Promise<boolean> | null = null;
function refresh() {
  refreshing ??= session().then(async ({csrf}) => {
    const response = await fetch("/api/live/refresh/", {
      method: "POST", cache: "no-store", credentials: "same-origin",
      headers: {"X-CSRFToken": csrf, "Content-Type": "application/json"},
      body: "{}",
    });
    if (response.status === 401 || response.status === 403 || response.status === 400) return false;
    if (!response.ok) throw Error("بازیابی نشست ممکن نشد.");
    return true;
  }).finally(() => { refreshing = null; });
  return refreshing;
}

export async function currentUser(restore = true) {
  const state = await session();
  return state.authenticated ? state.user : restore && await refresh() ? (await session()).user : null;
}

export async function api<T>(
  path: string, method = "GET", body?: FormData | Record<string, unknown>, signal?: AbortSignal,
): Promise<T> {
  const send = async () => {
    const headers: Record<string, string> = {};
    if (method !== "GET") headers["X-CSRFToken"] = (await session(signal)).csrf;
    if (body && !(body instanceof FormData)) headers["Content-Type"] = "application/json";
    return fetch("/api/" + path, {
      method, headers, credentials: "same-origin", cache: "no-store", signal,
      body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined,
    });
  };
  if(path === "logout/" && refreshing) await refreshing.catch(()=>false);
  let response = await send();
  if (response.status === 401 && !["live/login/", "logout/"].includes(path)) {
    if (await refresh()) response = await send();
    if (response.status === 401) window.dispatchEvent(new Event("milify:expired"));
  }
  if (!response.ok) {
    throw Error(response.status === 401 || response.status === 403
      ? path === "live/login/" ? "ورود ممکن نشد. اطلاعات حساب را بررسی کنید." : "ورود یا مجوز دسترسی لازم است."
      : response.status === 429 ? "برای ارسال دوباره کمی صبر کنید." : "درخواست پذیرفته نشد.");
  }
  return response.status === 204 ? undefined as T : response.json();
}
