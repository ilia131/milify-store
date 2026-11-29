"use client";
import Link from "next/link";
import { CheckCircle2, CircleAlert, Clock3 } from "lucide-react";
import { useState } from "react";
import { useStoreOrderQuery, useStoreZibalStartMutation, useStoreZibalVerifyMutation } from "./api";
import { card, errorText, money, primary, State } from "./ui";

const outcomes: Record<string, [string, string]> = {
  PAID: ["پرداخت تأیید شد", "سفارش شما برای آماده‌سازی ثبت شد."],
  FAILED: ["پرداخت ناموفق بود", "از جزئیات سفارش می‌توانید وضعیت آن را مشاهده کنید."],
  CANCELLED: ["پرداخت لغو شد", "در صورت نیاز می‌توانید سفارش تازه‌ای ثبت کنید."],
  EXPIRED: ["مهلت پرداخت تمام شد", "برای خرید، موجودی و قیمت فعلی را بررسی کنید."],
  PENDING: ["در انتظار پرداخت", "وضعیت سفارش را در حساب کاربری بررسی کنید."],
  PROCESSING: ["پرداخت در حال بررسی است", "تا مشخص شدن نتیجه، برای همین سفارش دوباره پرداخت نکنید."],
};

export function ZibalButtons({ id, canStart, processing, expired, onVerified }: {
  id: string; canStart: boolean; processing: boolean; expired?: boolean; onVerified?: () => void;
}) {
  const [start, starting] = useStoreZibalStartMutation();
  const [verify, verifying] = useStoreZibalVerifyMutation();
  const [message, setMessage] = useState("");
  const busy = starting.isLoading || verifying.isLoading;
  return <div className="mt-3 grid gap-2">
    {canStart && <button className={primary} disabled={busy} onClick={async () => {
      setMessage("");
      try {
        const { checkout } = await start(id).unwrap();
        const url = new URL(checkout);
        if (url.origin !== "https://gateway.zibal.ir" || !/^\/start\/[1-9][0-9]{0,19}$/.test(url.pathname)
          || url.username || url.password || url.search || url.hash) throw new Error("Unexpected checkout URL");
        window.location.assign(url.href);
      } catch (error) { setMessage(errorText(error)); }
    }}>{starting.isLoading ? "در حال دریافت لینک پرداخت…" : processing ? "بازگشت به درگاه زیبال" : "پرداخت آنلاین با زیبال"}</button>}
    {processing && <button className="rounded-lg border px-4 py-2 hover:bg-neutral-50" disabled={busy} onClick={async () => {
      setMessage("");
      try {
        const order = await verify(id).unwrap();
        setMessage(order.payment_status === "PROCESSING" ? (expired ? "مهلت خرید سپری شده و نتیجهٔ درگاه هنوز قطعی نیست." : "درگاه هنوز نتیجهٔ قطعی اعلام نکرده است.") : "");
        onVerified?.();
      } catch (error) { setMessage(errorText(error)); }
    }}>{verifying.isLoading ? "در حال بررسی…" : "بررسی وضعیت پرداخت"}</button>}
    {message && <p role="status" className="text-sm text-neutral-700">{message}</p>}
  </div>;
}

export function PaymentResult({ id }: { id?: string }) {
  const order = useStoreOrderQuery(id ?? "", { skip: !id });
  const data = order.data;
  const status = data?.payment_status ?? "";
  const [title, description] = outcomes[status] ?? ["نتیجهٔ پرداخت در دسترس نیست", "سفارش را از فهرست سفارش‌ها بررسی کنید."];
  const Icon = status === "PAID" ? CheckCircle2 : status === "PROCESSING" || status === "PENDING" ? Clock3 : CircleAlert;
  return <section className={card + " mx-auto grid max-w-lg gap-5 p-6 sm:p-8"}>
    <State loading={order.isLoading} error={order.isError} retry={order.refetch}>
      <div><Icon aria-hidden className="mb-3 size-9 text-green-700"/><h1 className="text-2xl font-black">{title}</h1><p className="mt-2 text-neutral-600">{description}</p></div>
      {data && <dl className="grid gap-2 rounded-xl bg-neutral-50 p-4">
        <dt>شماره سفارش</dt><dd className="break-all font-mono text-sm"><bdi>{data.id}</bdi></dd>
        <dt>مبلغ سفارش</dt><dd className="font-bold">{money(data.total)}</dd>
        {data.payment_reference && <><dt>شماره پیگیری پرداخت</dt><dd><bdi>{data.payment_reference}</bdi></dd></>}
      </dl>}
      {data && <ZibalButtons id={data.id} processing={status === "PROCESSING"} canStart={false} expired={Date.parse(data.expires_at) <= Date.now()}/>}
    </State>
    <nav className="flex flex-wrap gap-3"><Link href="/" className={primary}>بازگشت به فروشگاه</Link>
      <Link className="self-center underline" href={data ? `/account/orders/${data.id}/` : "/account/orders/"}>{data ? "جزئیات سفارش" : "سفارش‌های من"}</Link></nav>
  </section>;
}
