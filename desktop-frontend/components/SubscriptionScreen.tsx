"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { api, currentSession, date, money, type Entitlement, type Plan, type Receipt, type Session } from "../lib/api";

export default function SubscriptionScreen({ result = false }: { result?: boolean }) {
  const [session, setSession] = useState<Session>();
  const [plans, setPlans] = useState<Plan[]>([]);
  const [entitlement, setEntitlement] = useState<Entitlement>();
  const [receipt, setReceipt] = useState<Receipt>();
  const [selected, select] = useState<Plan>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const action = useRef(false);
  const requestKey = useRef("");

  async function update(state: Session, signal?: AbortSignal) {
    if (signal?.aborted) return;
    setSession(state);
    if (!state.authenticated) return;
    const id = result ? new URLSearchParams(window.location.search).get("payment") : null;
    if (result && !id) {
      setError("شناسهٔ پرداخت در دسترس نیست.");
      return;
    }
    const [available, access, payment] = await Promise.all([
      api<Plan[]>("subscriptions/plans/"),
      api<Entitlement>("subscriptions/listening-entitlement/"),
      id ? api<Receipt>(`subscriptions/zibal/payments/${encodeURIComponent(id)}/`) : null,
    ]);
    if (signal?.aborted) return;
    setPlans(available.filter((plan) => plan.listening_checkout));
    setEntitlement(access);
    if (payment) setReceipt(payment);
  }

  useEffect(() => {
    const controller = new AbortController();
    void currentSession().then((state) => update(state, controller.signal)).catch((failure: Error) => {
      if (!controller.signal.aborted) setError(failure.message);
    });
    return () => controller.abort();
  }, [result]);

  async function perform(work: () => Promise<void>) {
    if (action.current) return;
    action.current = true;
    setBusy(true);
    setError("");
    try { await work(); }
    catch (failure) { setError((failure as Error).message); }
    finally { action.current = false; setBusy(false); }
  }

  const subscription = entitlement?.subscription;
  return <>
    <h1>{result ? "نتیجهٔ پرداخت" : "اشتراک میلیفای"}</h1>
    {error && <p role="alert">{error}</p>}
    {!session && !error && <p role="status">در حال بررسی نشست…</p>}
    {session && !session.authenticated && <form className="panel stack" onSubmit={(event) => {
      event.preventDefault();
      const details = Object.fromEntries(new FormData(event.currentTarget));
      void perform(async () => {
        await api("live/login/", details);
        await update(await currentSession());
      });
    }}>
      <h2>ورود به حساب میلیفای</h2>
      <label>ایمیل<input name="email" type="email" autoComplete="username" required /></label>
      <label>رمز عبور<input name="password" type="password" autoComplete="current-password" required /></label>
      <button disabled={busy}>ورود</button>
    </form>}
    {session?.authenticated && <>
      <div className="account"><span>{session.user?.username}</span><button disabled={busy} onClick={() =>
        void perform(async () => { await api("logout/", {}); window.location.reload(); })
      }>خروج</button></div>
      {!result && <section className="panel">
        <h2>وضعیت حساب</h2>
        {subscription ? <><p>{subscription.plan.name} · {subscription.is_active ? "فعال" : "منقضی"}</p>
          <p>شروع {date(subscription.started_at)} · پایان {date(subscription.expires_at)}</p>
          <p>{money(subscription.plan.price)} · ظرفیت {subscription.plan.listening_capacity} نفر</p>
          <p>حذف تبلیغات صوتی {entitlement.audio_ad_free ? "فعال" : "غیرفعال"}</p></> : <p>{entitlement ? "اشتراک Duo یا Family برای این حساب ثبت نشده است." : "در حال دریافت وضعیت اشتراک…"}</p>}
      </section>}
      {receipt && <section className="panel" role="status">
        <h2>{receipt.status === "SUCCESS" ? "پرداخت تأیید شد" : receipt.status === "PENDING" ? "در انتظار تأیید پرداخت" : receipt.status === "CANCELLED" ? "پرداخت لغو شد" : "پرداخت ناموفق بود"}</h2>
        <p>{receipt.subscription.plan.name} · {money(receipt.amount)}</p>
        {receipt.status === "SUCCESS" && <>
          <p>فعال‌سازی {date(receipt.subscription.started_at)} · پایان {date(receipt.subscription.expires_at)}</p>
          <Link href="/music">ورود به موسیقی</Link>
        </>}
        {receipt.status === "PENDING" && <>
          <button disabled={busy} onClick={() => void perform(async () => {
            setReceipt(await api<Receipt>(`subscriptions/zibal/payments/${receipt.id}/`, {}));
          })}>بررسی دوباره</button>
          {receipt.checkout_url && <a href={receipt.checkout_url}>ادامهٔ پرداخت</a>}
        </>}
        {(receipt.status === "FAILED" || receipt.status === "CANCELLED") && <Link href="/">بازگشت به اشتراک‌ها و تلاش مجدد</Link>}
      </section>}
      {!result && <div className="plans">{plans.map((plan) => <section className="panel" key={plan.id}>
        <h2>{plan.name}</h2>
        <p className="price">{money(plan.price)}</p>
        <p>{plan.duration_days} روز · ظرفیت {plan.listening_capacity} نفر</p>
        <button disabled={busy} onClick={() => { select(plan); requestKey.current = crypto.randomUUID(); }}>انتخاب پلن</button>
      </section>)}</div>}
      {selected && <section className="panel">
        <h2>تأیید خرید {selected.name}</h2>
        <p>{money(selected.price)} · {selected.duration_days} روز</p>
        <p>{selected.description || "اشتراک موسیقی با حذف تبلیغات صوتی بین آهنگ‌ها"}</p>
        <button disabled={busy} onClick={() => void perform(async () => {
          const payment = await api<Receipt>("subscriptions/zibal/checkout/", {
            plan_id: selected.id, request_key: requestKey.current, client: "desktop",
          });
          if (payment.checkout_url) window.location.assign(payment.checkout_url);
          else window.location.assign(`/payment?payment=${payment.id}`);
        })}>پرداخت با زیبال</button>
      </section>}
      {result && !receipt && !error && <p role="status">در حال دریافت نتیجهٔ پرداخت…</p>}
    </>}
  </>;
}
