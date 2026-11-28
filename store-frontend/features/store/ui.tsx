"use client";
import Image from "next/image";
import Link from "next/link";
import type { ReactNode } from "react";
import { ImageOff } from "lucide-react";

export const card = "rounded-2xl border border-neutral-200 bg-white p-4";
export const control = "w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-950";
export const primary = "inline-flex min-h-10 items-center justify-center rounded-lg bg-[#b4f340] px-4 py-2 font-bold text-neutral-950 hover:bg-lime-300 disabled:opacity-50";
export const money = (amount: string | number) => `${Number(amount).toLocaleString("fa-IR")} تومان`;
export const date = (value: string) => new Date(value).toLocaleString("fa-IR");
export const label: Record<string,string> = { RESERVED:"در انتظار پرداخت", PAID:"پرداخت‌شده", PROCESSING:"آماده‌سازی", PACKED:"بسته‌بندی‌شده",
  PACKING:"بسته‌بندی", READY_TO_SHIP:"آماده ارسال", SHIPPED:"تحویل به شرکت ارسال", IN_TRANSIT:"در مسیر", OUT_FOR_DELIVERY:"آماده تحویل",
  DELIVERED:"تحویل شد", CANCELLED:"لغوشده", REFUNDED:"بازپرداخت‌شده", EXPIRED:"منقضی", DELIVERY_FAILED:"عدم تحویل",
  RETURN_REQUESTED:"درخواست مرجوعی", RETURNED:"مرجوع‌شده" };
export function pathFor(product:{slug:string;id:number}) { return `/product/${product.slug}-${product.id}/`; }
export function Picture({src,alt}:{src?:string|null;alt:string}) {
  return <div className="relative grid aspect-square w-full place-items-center overflow-hidden rounded-xl bg-neutral-100 text-neutral-400">
    {src?<Image src={src} alt={alt} fill sizes="(max-width:640px) 50vw, 360px" className="object-cover" unoptimized />:<ImageOff aria-label="تصویر موجود نیست" />}
  </div>;
}
export function State({loading,error,retry,empty,children}:{loading:boolean;error:boolean;retry?:()=>void;empty?:boolean;children:ReactNode}) {
  if (loading) return <div role="status" className="grid grid-cols-2 gap-3 md:grid-cols-4">{[0,1,2,3].map(i=><div key={i} className="h-36 animate-pulse rounded-xl bg-neutral-200" />)}<span className="sr-only">در حال بارگیری</span></div>;
  if (error) return <div role="alert" className={card}>دریافت اطلاعات ناموفق بود. {retry&&<button className="underline" onClick={retry}>تلاش دوباره</button>}</div>;
  return empty?<p className={card}>موردی برای نمایش وجود ندارد.</p>:children;
}
export function Pager({page,next,previous,set}:{page:number;next:boolean;previous:boolean;set:(page:number)=>void}) {
  return <nav className="mt-5 flex items-center justify-center gap-4" aria-label="صفحه‌بندی">
    <button disabled={!previous} className="disabled:opacity-40" onClick={()=>set(page-1)}>قبلی</button><span>{page.toLocaleString("fa-IR")}</span>
    <button disabled={!next} className="disabled:opacity-40" onClick={()=>set(page+1)}>بعدی</button>
  </nav>;
}
export function SignIn({base}:{base:string}) {
  return <p className={card}>برای ادامه <Link className="font-bold underline" href={base+"/account/"}>وارد حساب شوید</Link>.</p>;
}
export function errorText(error:unknown):string {
  const data = (error as {data?:unknown})?.data;
  if (typeof data === "string" && !data.includes("<")) return data;
  if (data && typeof data === "object") {
    const messages = Object.values(data).flatMap(value=>typeof value==="string"?[value]:Array.isArray(value)?value.filter(x=>typeof x==="string"):[]);
    if(messages.length) return messages.join(" · ");
  }
  return "عملیات انجام نشد. دوباره تلاش کنید.";
}
