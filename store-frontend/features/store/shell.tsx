"use client";
import { useState } from "react";
import {useDebounce} from "use-debounce";
import {useRouter} from "next/navigation";
import Link from "next/link";
import Image from "next/image";
import {Search,ShoppingBag,UserRound} from "lucide-react";
import {useAuthenticated} from "./session";
import {useStoreCartQuery,useStoreCategoriesQuery,useStoreProductsQuery} from "./api";
import {control,pathFor} from "./ui";

export function Header(){
 const [q,setQ]=useState("");
 const [suggest,setSuggest]=useState(false);
 const [debounced]=useDebounce(q.trim(),280);
 const results=useStoreProductsQuery({q:debounced},{skip:!suggest||debounced.length<2});
 const router=useRouter(),auth=useAuthenticated();
 const cart=useStoreCartQuery(1,{skip:!auth});
 return <header className="border-b border-neutral-200 bg-white">
  <div className="mx-auto grid max-w-7xl grid-cols-[1fr_auto] items-center gap-3 px-4 py-4 md:grid-cols-[auto_1fr_auto] md:px-8">
   <Link href="/" className="flex items-center gap-2 font-black"><Image src="/Icons/milify-192.png" width={36} height={36} alt=""/> میلی‌فای استور</Link>
   <form role="search" className="order-3 col-span-2 flex gap-2 md:order-none md:col-span-1 relative" onKeyDown={e=>{if(e.key==="Escape")setSuggest(false);}} onSubmit={e=>{e.preventDefault();setSuggest(false);if(q.trim())router.push("/search/?q="+encodeURIComponent(q.trim()));}}>
    <input aria-label="جست‌وجو در فروشگاه" className={control} value={q} onFocus={()=>setSuggest(true)} onChange={e=>{setQ(e.target.value);setSuggest(true);}} maxLength={100} placeholder="جست‌وجوی محصول، دسته یا هنرمند"/>
    <button disabled={!q.trim()} aria-label="جست‌وجو" className="rounded-lg bg-neutral-950 px-3 text-white"><Search size={18}/></button>
    {suggest&&debounced.length>=2&&<div className="absolute inset-x-0 top-full z-10 mt-2 rounded-lg border bg-white p-3 shadow-lg">
      <button type="button" onClick={()=>setSuggest(false)} className="mb-2 text-xs underline">بستن پیشنهادها</button>
      {results.currentData?.results.slice(0,4).map(p=><Link key={p.id} className="block break-words py-1 text-sm"
        onClick={()=>setSuggest(false)} href={pathFor(p)}>{p.title} · {p.artist_name}</Link>)}
      {results.currentData?.results.length===0&&<p className="text-sm">محصولی پیدا نشد.</p>}
      {results.isFetching&&<p className="text-sm" role="status">در حال جست‌وجو…</p>}
    </div>}
   </form>
   <nav className="flex gap-4">
    <Link href="/cart/" className="flex items-center gap-1" aria-label="سبد خرید"><ShoppingBag size={20}/>{cart.data&&<span>{cart.data.count.toLocaleString("fa-IR")}</span>}</Link>
    <Link href="/account/" className="flex items-center gap-1"><UserRound size={20}/><span className="text-sm">{auth?"حساب من":"ورود"}</span></Link>
   </nav>
  </div>
 </header>;
}
export function Footer() {
  const categories = useStoreCategoriesQuery();

  return (
    <footer className="mt-8 bg-neutral-950 text-neutral-100">
      <div className="mx-auto grid max-w-7xl gap-6 px-4 py-8 sm:grid-cols-2 md:grid-cols-4 md:px-8">
        <div>
          <strong>میلی‌فای استور</strong>
          <p className="mt-2 text-sm text-neutral-400">
            فروشگاه محصولات اختصاصی هنرمندان میلی‌فای
          </p>
        </div>

        <details>
          <summary>دسته‌بندی‌ها</summary>
          <div className="mt-3 grid gap-2 text-sm">
            {categories.data?.results.map(c => (
              <Link key={c.code} href={`/category/${c.code.toLowerCase()}/`}>
                {c.name}
              </Link>
            ))}
          </div>
        </details>

        <div className="grid h-fit gap-2 text-sm">
          <Link href="/account/orders/">پیگیری سفارش</Link>
          <Link href="/account/addresses/">آدرس‌های من</Link>
          <a href="https://milify.ir/">میلی‌فای موسیقی</a>
        </div>

        <div className="flex items-center justify-center md:justify-end">

<a
  referrerPolicy="origin"
  target="_blank"
  rel="noopener noreferrer"
  href="https://trustseal.enamad.ir/?id=8966597&Code=E7H077iA1pkIIjHZ8N1htMeKJDRTHnDu"
>
  <img
    referrerPolicy="origin"
    src="https://trustseal.enamad.ir/logo.aspx?id=8966597&Code=E7H077iA1pkIIjHZ8N1htMeKJDRTHnDu"
    alt="نماد اعتماد الکترونیکی میلی‌فای استور"
    style={{ cursor: "pointer" }}
  />
</a>

        </div>
      </div>
    </footer>
  );
}
