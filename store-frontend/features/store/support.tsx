"use client";

import Link from "next/link";
import {ClipboardCheck, PackageCheck, Share2, ShieldCheck, Truck} from "lucide-react";
import {useState} from "react";
import {money, secondary} from "./ui";

const rawNumber = (process.env.NEXT_PUBLIC_STORE_WHATSAPP_NUMBER ?? "989910497942").trim();
const whatsappNumber = /^\+?[1-9]\d{7,14}$/.test(rawNumber) ? rawNumber.replace(/^\+/, "") : "";
const supportHours = process.env.NEXT_PUBLIC_STORE_SUPPORT_HOURS?.trim();
const preparation = process.env.NEXT_PUBLIC_STORE_PREPARATION?.trim();
const exchangePolicy = process.env.NEXT_PUBLIC_STORE_EXCHANGE_POLICY?.trim();
const trustSealHost = "https://trustseal.enamad.ir";
const trustSealQuery = "?id=8966597&Code=E7H077iA1pkIIjHZ8N1htMeKJDRTHnDu";

export function WhatsAppSupport({productTitle}: {productTitle?: string}) {
  if (!whatsappNumber) return null;
  const message = productTitle ? `سلام، دربارهٔ «${productTitle}» در میلی‌فای سؤال دارم.` : "سلام، برای خرید از فروشگاه میلی‌فای سؤال دارم.";
  return <div className="store-whatsapp">
    <a className="store-whatsapp-link" href={`https://wa.me/${whatsappNumber}?text=${encodeURIComponent(message)}`} target="_blank" rel="noopener noreferrer">
      <svg viewBox="0 0 24 24" width="21" height="21" fill="currentColor" aria-hidden="true">
        <path d="M17.47 14.38c-.3-.15-1.77-.87-2.04-.97-.28-.1-.48-.15-.68.15-.2.3-.77.97-.95 1.17-.17.2-.35.23-.65.08-.3-.15-1.27-.47-2.41-1.49-.9-.8-1.5-1.79-1.67-2.09-.18-.3-.02-.46.13-.61.13-.13.3-.35.45-.53.15-.17.2-.3.3-.5.1-.2.04-.38-.03-.53-.08-.15-.68-1.63-.93-2.23-.24-.59-.49-.51-.68-.52h-.58c-.2 0-.53.07-.8.37-.27.3-1.05 1.03-1.05 2.51s1.08 2.91 1.23 3.11c.15.2 2.12 3.23 5.13 4.53.72.31 1.28.5 1.72.64.72.23 1.38.19 1.9.12.58-.09 1.77-.73 2.02-1.43.25-.7.25-1.3.18-1.43-.08-.13-.28-.2-.58-.35M12.04 21.8h-.004a9.97 9.97 0 0 1-5.08-1.39l-.37-.22-3.78.99 1.01-3.68-.24-.38a9.94 9.94 0 0 1-1.52-5.29c0-5.51 4.48-9.99 9.99-9.99 2.67 0 5.18 1.04 7.07 2.93a9.93 9.93 0 0 1 2.92 7.07c0 5.51-4.48 9.99-9.99 9.99m8.5-18.47A11.94 11.94 0 0 0 12.04 0C5.4 0 0 5.4 0 12.04c0 2.12.55 4.19 1.6 6.01L0 24l6.09-1.6a12.02 12.02 0 0 0 5.95 1.51h.01c6.64 0 12.04-5.4 12.04-12.04a11.97 11.97 0 0 0-3.55-8.52"/>
      </svg>
      <span>پشتیبانی واتس‌اپ</span>
      <bdi dir="ltr">+{whatsappNumber}</bdi>
    </a>
    {supportHours && <p className="store-support-hours">{supportHours}</p>}
  </div>;
}

function TrustSealLink() {
  return <a href={trustSealHost + "/" + trustSealQuery} target="_blank" rel="noopener noreferrer" referrerPolicy="origin">
    <ShieldCheck size={19} aria-hidden/> استعلام نماد اعتماد الکترونیکی
  </a>;
}

export function OutOfStockRefund() {
  return <p>اگر بعد از پرداخت مشخص شود کالا موجود نیست، مبلغ پرداختی به شما بازگردانده می‌شود.</p>;
}

export function PurchaseSupport({base, productTitle, shipping}: {
  base: string;
  productTitle: string;
  shipping?: {shipping_method: string; shipping_price: number};
}) {
  return <section className="store-purchase-support" aria-label="راهنمای خرید">
    <div><Truck size={20} aria-hidden/><div>
      <strong>ارسال و مبلغ نهایی</strong>
      {shipping?.shipping_method && <p>روش ارسال فروشنده: {shipping.shipping_method} · {money(shipping.shipping_price)}</p>}
      {preparation && <p>{preparation}</p>}
      <p>مبلغ نهایی و هزینهٔ ارسال را در فاکتور، پیش از پرداخت ببینید.</p>
    </div></div>
    <div><ShieldCheck size={20} aria-hidden/><div><strong>بازگشت وجه در صورت ناموجود بودن کالا</strong><OutOfStockRefund/></div></div>
    {exchangePolicy && <details>
      <summary>شرایط تعویض و مرجوعی</summary>
      <p>{exchangePolicy}</p>
    </details>}
    <div><PackageCheck size={20} aria-hidden/><div><strong>پیگیری از حساب کاربری</strong><p><Link href={base+"/account/orders/"}>مشاهدهٔ وضعیت و پیگیری سفارش</Link></p></div></div>
    <WhatsAppSupport productTitle={productTitle}/>
    <TrustSealLink/>
  </section>;
}

export function StoryLink({path}: {path: string}) {
  const [copied, setCopied] = useState(false);
  const [manualUrl, setManualUrl] = useState("");
  async function copyStoryLink() {
    const url = new URL(path, window.location.origin);
    url.searchParams.set("utm_source", "instagram");
    url.searchParams.set("utm_medium", "story");
    setCopied(false);
    setManualUrl("");
    try {
      await navigator.clipboard.writeText(url.href);
      setCopied(true);
    } catch {
      setManualUrl(url.href);
    }
  }
  return <div className="store-story-share">
    <button className={secondary} type="button" onClick={()=>void copyStoryLink()}>
      {copied ? <ClipboardCheck size={17} aria-hidden/> : <Share2 size={17} aria-hidden/>}
      کپی لینک برای استوری
    </button>
    {copied && <span role="status">لینک مستقیم محصول کپی شد.</span>}
    {manualUrl && <label>لینک مستقیم محصول برای کپی
      <input type="url" readOnly dir="ltr" value={manualUrl} onFocus={event=>event.currentTarget.select()}/>
    </label>}
  </div>;
}
