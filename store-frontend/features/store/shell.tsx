"use client";
import { useState } from "react";
import {useDebounce} from "use-debounce";
import {usePathname,useRouter} from "next/navigation";
import Link from "next/link";
import Image from "next/image";
import {ArrowUp,Grid2X2,House,MapPin,Music2,Package,Search,ShoppingBag,UserRound,Wallet} from "lucide-react";
import {useAuthenticated} from "./session";
import {useStoreCartQuery,useStoreCategoriesQuery,useStoreProductsQuery} from "./api";
import {WhatsAppSupport} from "./support";
import {control,pathFor} from "./ui";

export function Header(){
 const [q,setQ]=useState("");
 const [suggest,setSuggest]=useState(false);
 const [debounced]=useDebounce(q.trim(),280);
 const results=useStoreProductsQuery({q:debounced},{skip:!suggest||debounced.length<2});
 const router=useRouter(),auth=useAuthenticated();
 const cart=useStoreCartQuery(1,{skip:!auth});
 const categories=useStoreCategoriesQuery();
 return <header id="store-top" className="store-header">
  <div className="store-header-inner">
   <Link href="/" className="store-brand"><Image src="/Icons/milify-192.png" width={36} height={36} alt=""/> میلی‌فای استور</Link>
   <form role="search" className="store-search" onKeyDown={e=>{if(e.key==="Escape")setSuggest(false);}} onSubmit={e=>{e.preventDefault();setSuggest(false);if(q.trim())router.push("/search/?q="+encodeURIComponent(q.trim()));}}>
    <input aria-label="جست‌وجو در فروشگاه" className={control} value={q} onFocus={()=>setSuggest(true)} onChange={e=>{setQ(e.target.value);setSuggest(true);}} maxLength={100} placeholder="جست‌وجوی محصول، دسته یا هنرمند"/>
    <button disabled={!q.trim()} aria-label="جست‌وجو" className="store-search-submit"><Search size={18}/></button>
    {suggest&&debounced.length>=2&&<div className="absolute inset-x-0 top-full z-10 mt-2 rounded-lg border bg-white p-3 shadow-lg">
      <button type="button" onClick={()=>setSuggest(false)} className="mb-2 text-xs underline">بستن پیشنهادها</button>
      {results.currentData?.results.slice(0,4).map(p=><Link key={p.id} className="block break-words py-1 text-sm"
        onClick={()=>setSuggest(false)} href={pathFor(p)}>{p.title} · {p.artist_name}</Link>)}
      {results.currentData?.results.length===0&&<p className="text-sm">محصولی پیدا نشد.</p>}
      {results.isFetching&&<p className="text-sm" role="status">در حال جست‌وجو…</p>}
    </div>}
   </form>
   <nav className="store-header-actions" aria-label="حساب و سبد خرید">
    <Link href="/cart/" className="flex items-center gap-1" aria-label="سبد خرید"><ShoppingBag size={20}/>{cart.data&&<span>{cart.data.count.toLocaleString("fa-IR")}</span>}</Link>
    <Link href={auth?"/account/":"/account/login/"} className="flex items-center gap-1"><UserRound size={20}/><span className="text-sm">{auth?"حساب من":"ورود"}</span></Link>
   </nav>
  </div>
  <nav className="store-desktop-nav" aria-label="ناوبری فروشگاه">
   <div>
    <Link href="/#store-home-categories"><Grid2X2 size={18} aria-hidden/> دسته‌بندی کالاها</Link>
    {categories.data?.results.slice(0,5).map(category=><Link key={category.code} href={`/category/${category.code.toLowerCase()}/`}>{category.name}</Link>)}
    <Link className="store-desktop-orders" href="/account/orders/"><Package size={18} aria-hidden/> پیگیری سفارش</Link>
   </div>
  </nav>
 </header>;
}
export function MobileNav() {
  const path = usePathname();
  const links = [
    {href:"/", title:"خانه", Icon:House},
    {href:"/search/", title:"جست‌وجو", Icon:Search},
    {href:"/cart/", title:"سبد خرید", Icon:ShoppingBag},
    {href:"/account/", title:"حساب من", Icon:UserRound},
  ];
  return <nav className="store-mobile-nav" aria-label="ناوبری فروشگاه">
    {links.map(({href,title,Icon})=>{
      const current = href === "/" ? path === href : (path + "/").startsWith(href);
      return <Link key={href} href={href} aria-current={current?"page":undefined}><Icon size={20} aria-hidden/><span>{title}</span></Link>;
    })}
  </nav>;
}

export function Footer() {
  const categories = useStoreCategoriesQuery();

  return (
    <footer className="store-footer">
      <div className="store-footer-inner">
        <div className="store-footer-heading">
          <div>
            <Link href="/" className="store-brand"><Image src="/Icons/milify-192.png" width={44} height={44} alt=""/> میلی‌فای استور</Link>
            <p>فروشگاه محصولات اختصاصی هنرمندان میلی‌فای</p>
          </div>
          <a className="store-footer-back" href="#store-top"><ArrowUp size={18} aria-hidden/> بازگشت به بالا</a>
        </div>

        <div className="store-footer-grid">
          <section aria-labelledby="footer-shopping">
            <h2 id="footer-shopping">خرید و حساب کاربری</h2>
            <Link href="/account/orders/"><Package size={18} aria-hidden/> پیگیری سفارش</Link>
            <Link href="/account/addresses/"><MapPin size={18} aria-hidden/> آدرس‌های من</Link>
            <Link href="/cart/"><ShoppingBag size={18} aria-hidden/> سبد خرید</Link>
            <Link href="/account/transactions/"><Wallet size={18} aria-hidden/> تراکنش‌ها</Link>
          </section>
          {categories.data?.results.length ? <section aria-labelledby="footer-categories">
            <h2 id="footer-categories">دسته‌بندی‌ها</h2>
            <div className="store-footer-categories">
              {categories.data.results.map(c=><Link key={c.code} href={`/category/${c.code.toLowerCase()}/`}>{c.name}</Link>)}
            </div>
          </section> : null}
          <section aria-labelledby="footer-milify">
            <h2 id="footer-milify">میلی‌فای</h2>
            <a href="https://milify.ir/"><Music2 size={18} aria-hidden/> میلی‌فای موسیقی</a>
            <address className="store-footer-address">
              <MapPin size={18} aria-hidden/>
              <span>آدرس: اقدسیه، خیابان موحد دانش، پلاک ۱۲۸، واحد ۳</span>
            </address>
            <WhatsAppSupport/>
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
    code="E7H077iA1pkIIjHZ8N1htMeKJDRTHnDu"
  />
</a>

        </div>
          </section>
        </div>
        <div className="store-footer-bottom">
          <span>فروشگاه میلی‌فای</span>
          <div><Link href="/account/login/">ورود</Link><Link href="/account/register/">ثبت‌نام</Link><Link href="/search/">جست‌وجوی محصولات</Link></div>
        </div>
      </div>
    </footer>
  );
}
