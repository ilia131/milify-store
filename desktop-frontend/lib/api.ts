export type Plan = {
  id: string;
  name: string;
  price: string;
  description: string;
  duration_days: number;
  listening_capacity: number | null;
  listening_checkout: boolean;
};
export type Subscription = { plan: Plan; is_active: boolean; started_at: string; expires_at: string };
export type Entitlement = { audio_ad_free: boolean; subscription: Subscription | null };
export type Receipt = {
  id: string;
  amount: string;
  status: "PENDING" | "SUCCESS" | "FAILED" | "CANCELLED";
  subscription: Subscription;
  checkout_url: string | null;
};
export type Session = { authenticated: boolean; csrf: string; user: { username: string } | null };

async function session(): Promise<Session> {
  const response = await fetch("/api/live/session/", { cache: "no-store" });
  if (!response.ok) throw Error("بررسی نشست ممکن نشد.");
  return response.json();
}

let refreshing: Promise<boolean> | undefined;
function refresh() {
  refreshing ??= session().then(async ({ csrf }) => {
    const response = await fetch("/api/live/refresh/", {
      method: "POST", headers: { "X-CSRFToken": csrf, "Content-Type": "application/json" }, body: "{}",
    });
    return response.ok;
  }).finally(() => { refreshing = undefined; });
  return refreshing;
}

export async function currentSession() {
  const state = await session();
  return !state.authenticated && await refresh() ? session() : state;
}

export async function api<T>(path: string, body?: object): Promise<T> {
  const send = async () => fetch("/api/" + path, {
    cache: "no-store",
    ...(body && {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": (await session()).csrf },
      body: JSON.stringify(body),
    }),
  });
  let response = await send();
  if (response.status === 401 && !["live/login/", "logout/"].includes(path) && await refresh()) {
    response = await send();
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw Error(typeof data?.detail === "string" ? data.detail : "درخواست انجام نشد. دوباره تلاش کنید.");
  }
  return response.status === 204 ? undefined as T : response.json();
}

export const money = (value: string) => Number(value).toLocaleString("fa-IR") + " تومان";
export const date = (value: string) => new Date(value).toLocaleDateString("fa-IR");
