"use client";

import { useEffect, useRef, useState } from "react";
import {
  useGetListeningEntitlementQuery,
  useGetListeningReceiptQuery,
  useGetSubscriptionPlansQuery,
  useStartListeningCheckoutMutation,
  useVerifyListeningReceiptMutation,
  type ListeningReceipt,
  type SubscriptionPlan,
} from "@/redux/services/subscriptionApiSlice";

export default function ListeningCheckout() {
  const { data: plans } = useGetSubscriptionPlansQuery();
  const { data: entitlement } = useGetListeningEntitlementQuery(undefined, { refetchOnMountOrArgChange: true });
  const [plan, select] = useState<SubscriptionPlan>();
  const [payment, setPayment] = useState("");
  const [updated, setUpdated] = useState<ListeningReceipt>();
  const [message, setMessage] = useState("");
  const key = useRef("");
  const submitting = useRef(false);
  const [start, checkout] = useStartListeningCheckoutMutation();
  const [verify, verifying] = useVerifyListeningReceiptMutation();
  const { data, isError } = useGetListeningReceiptQuery(payment, { skip: !payment, refetchOnMountOrArgChange: true });
  const receipt = updated ?? data;

  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("payment");
    if (id) setPayment(id);
  }, []);

  async function purchase() {
    if (!plan || submitting.current) return;
    submitting.current = true;
    setMessage("");
    try {
      const result = await start({ plan_id: plan.id, request_key: key.current }).unwrap();
      if (result.checkout_url) window.location.assign(result.checkout_url);
      else setUpdated(result);
    } catch {
      setMessage("ایجاد پرداخت ممکن نشد. دوباره تلاش کنید.");
    } finally {
      submitting.current = false;
    }
  }

  const subscription = entitlement?.subscription;
  return (
    <section dir="rtl" className="mx-auto max-w-xl space-y-4 px-6 pt-20 text-white">
      <h1 className="text-2xl font-bold">اشتراک Duo و Family</h1>
      {subscription && <p>{subscription.plan.name} · {subscription.is_active ? "فعال" : "منقضی"} · شروع {new Date(subscription.started_at).toLocaleDateString("fa-IR")} · پایان {new Date(subscription.expires_at).toLocaleDateString("fa-IR")} · {Number(subscription.plan.price).toLocaleString("fa-IR")} تومان · ظرفیت {subscription.plan.listening_capacity} نفر · حذف تبلیغ صوتی {entitlement.audio_ad_free ? "فعال" : "غیرفعال"}</p>}
      {receipt && <div role="status" className="space-y-2 rounded-xl bg-white/10 p-4">
        <p>{receipt.status === "SUCCESS" ? "پرداخت تأیید شد" : receipt.status === "PENDING" ? "پرداخت در انتظار تأیید است" : receipt.status === "CANCELLED" ? "پرداخت لغو شد" : "پرداخت ناموفق بود"}</p>
        <p>{receipt.subscription.plan.name} · {Number(receipt.amount).toLocaleString("fa-IR")} تومان</p>
        {receipt.status === "SUCCESS" && <p>شروع {new Date(receipt.subscription.started_at).toLocaleDateString("fa-IR")} · پایان {new Date(receipt.subscription.expires_at).toLocaleDateString("fa-IR")}</p>}
        {receipt.status === "PENDING" && <button disabled={verifying.isLoading} onClick={async () => {
          try { setUpdated(await verify(receipt.id).unwrap()); }
          catch { setMessage("بررسی پرداخت ممکن نشد."); }
        }}>بررسی دوباره</button>}
        {receipt.status === "PENDING" && receipt.checkout_url && <p><a href={receipt.checkout_url}>ادامهٔ پرداخت</a></p>}
      </div>}
      {isError && <p role="alert">اطلاعات پرداخت در دسترس نیست.</p>}
      {plans?.filter((item) => item.listening_checkout).map((item) => (
        <button className="ml-2 rounded-lg bg-white/10 px-4 py-2" key={item.id}
          onClick={() => { select(item); key.current = crypto.randomUUID(); }}>{item.name}</button>
      ))}
      {plan && <div className="space-y-2">
        <p>{plan.name} · {Number(plan.price).toLocaleString("fa-IR")} تومان · {plan.duration_days} روز</p>
        <p>{plan.description || "اشتراک شنیدن موسیقی بدون تبلیغ صوتی"}</p>
        <button className="rounded-lg bg-green-400 px-4 py-2 text-black" disabled={checkout.isLoading} onClick={purchase}>پرداخت با زیبال</button>
      </div>}
      {message && <p role="alert">{message}</p>}
    </section>
  );
}
