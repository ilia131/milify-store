"use client";

import Link from "next/link";
import {useRouter} from "next/navigation";
import {useEffect,useState,type FormEvent} from "react";
import {ArrowLeft, Bell, Box, ChartNoAxesColumnIncreasing, CreditCard, LayoutDashboard, LogOut, Menu,
  Mic2, Package, RotateCcw, Search, Settings, ShieldCheck, Store, Truck, UserRound, X} from "lucide-react";
import {z} from "zod";
import {AdminError,api,type Session} from "../lib/api";
import {sections} from "../lib/resources";
import {Alert,Loading,useData} from "./data";
import {Dashboard} from "./dashboard";
import Payouts from "./Payouts";
import {ResourceDetail,ResourceList} from "./resource";

const nav = [
  ["dashboard","داشبورد",LayoutDashboard],["orders","سفارش‌ها",Package],["products","محصولات",Box],
  ["artists","هنرمندان",Mic2],["stores","فروشگاه‌های هنرمندان",Store],["users","کاربران",UserRound],
  ["categories","دسته‌بندی‌ها",Box],["shipping","ارسال",Truck],["returns","مرجوعی‌ها",RotateCcw],
  ["artist-payouts","مدیریت تسویه هنرمندان",CreditCard],["payments","پرداخت‌ها",CreditCard],["finance","امور مالی",ChartNoAxesColumnIncreasing],["settings","تنظیمات",Settings],
] as const;

function Login({onLogin}:{onLogin:()=>void}){
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  return <main className="grid min-h-screen place-items-center px-4 py-8">
    <section className="panel w-full max-w-md p-7 sm:p-9">
      <ShieldCheck className="mb-5 text-green-400" size={35}/>
      <h1 className="mb-2 text-2xl font-black">ورود به مدیریت فروشگاه</h1>
      <p className="muted mb-6 text-sm">میلی‌فای استور</p>
      <form className="grid gap-4" onSubmit={async(event:FormEvent<HTMLFormElement>)=>{
        event.preventDefault();
        if(busy)return;
        const data=Object.fromEntries(new FormData(event.currentTarget));
        const validated=z.object({email:z.email().max(255),password:z.string().min(1).max(256)}).safeParse(data);
        if(!validated.success){setError("ایمیل و گذرواژه را بررسی کنید.");return;}
        setError("");setBusy(true);
        try{await api("login","POST",validated.data);onLogin()}catch(cause){setError((cause as Error).message)}finally{setBusy(false)}
      }}>
        <label>ایمیل<input className="control mt-1" type="email" dir="ltr" name="email" maxLength={255} required autoComplete="username"/></label>
        <label>گذرواژه<input className="control mt-1" type="password" dir="ltr" name="password" maxLength={256} required autoComplete="current-password"/></label>
        {error&&<Alert message={error}/>}
        <button className="action primary" disabled={busy}>{busy?"در حال بررسی…":"ورود"}</button>
        <Link href="/forgot-password" className="muted justify-self-start text-sm underline">بازیابی گذرواژه</Link>
      </form>
    </section>
  </main>;
}

function OperationalAlerts(){
  const {data,error}=useData<{cards:Record<string,number>}>("dashboard");
  const items = ([["drafts","محصولات برای بررسی","/products"],["reserved","سفارش‌های در انتظار","/orders"],
    ["open_returns","مرجوعی‌های باز","/returns"]] as const).filter(([key])=>Number(data?.cards[key])>0);
  return <details className="relative"><summary className="action relative cursor-pointer list-none" aria-label="اعلان‌های عملیاتی">
    <Bell size={17}/>{items.length>0&&<span className="absolute end-1 top-1 size-2 rounded-full bg-green-400"/>}</summary>
    <div className="panel absolute left-0 mt-2 grid w-56 gap-2 text-sm">
      {error?"دریافت اعلان‌های عملیاتی ممکن نشد.":!data?"در حال دریافت…":!items.length?"اقدام فوری در صف نیست.":
        items.map(([key,label,url])=><Link href={url} className="navlink justify-between" key={key}>{label}<bdi>{data.cards[key]}</bdi></Link>)}
    </div>
  </details>;
}

export function AdminShell({section,id,query={}}:{section:string;id?:string;query?:Record<string,string>}){
  const router=useRouter();
  const [session,setSession]=useState<Session>();
  const [checking,setChecking]=useState(true);
  const [error,setError]=useState("");
  const [retry,setRetry]=useState(0);
  const [menu,setMenu]=useState(false);
  const [quick,setQuick]=useState("");
  const [toast,setToast]=useState("");
  useEffect(()=>{
    let active=true;
    api<Session>("session").then(value=>{if(active){setSession(value);setChecking(false)}}).catch(cause=>{
      if(!active)return;
      setChecking(false);
      if(cause instanceof AdminError&&(cause.status===401||cause.status===403)){
        setSession(undefined);
        if(section!=="login")router.replace("/login");
      } else setError(cause.message);
    });
    return ()=>{active=false};
  },[router,section,retry]);
  useEffect(()=>{
    if(!toast)return;
    const timeout=setTimeout(()=>setToast(""),3500);
    return ()=>clearTimeout(timeout);
  },[toast]);
  if(section==="login")return <Login onLogin={()=>router.replace("/dashboard")}/>;
  if(!session)return <main className="mx-auto max-w-md p-8">{error?<Alert message={error} retry={()=>{setError("");setRetry(retry+1)}}/>:checking?<Loading/>:<Link className="action" href="/login">ورود به مدیریت</Link>}</main>;
  const rights=session.capabilities;
  const allowed=(key:string)=>key==="dashboard"||rights.includes(key==="settings"?"settings":sections[key]?.capability);
  const title=nav.find(([key])=>key===section)?.[1]??sections[section]?.title;
  const slugs=nav.filter(([key])=>allowed(key));
  return <div className="min-h-screen lg:pr-60">
    {menu&&<button type="button" aria-label="بستن منو" className="fixed inset-0 z-30 bg-black/65 lg:hidden" onClick={()=>setMenu(false)}/>}
    <aside className={`fixed inset-y-0 right-0 z-40 flex w-60 flex-col border-l border-[#292929] bg-[#131313] p-4 transition-transform lg:translate-x-0 ${menu?"visible translate-x-0":"invisible translate-x-full lg:visible"}`}>
      <Link href="/dashboard" className="mb-7 flex items-center gap-3 p-2">
        <span className="rounded-lg bg-[#50c736] p-2 text-black"><Store size={21}/></span>
        <span className="font-black">میلی‌فای استور<span className="muted mt-1 block text-xs font-normal">پنل مدیریت</span></span>
      </Link>
      <nav className="grid flex-1 content-start gap-1 overflow-y-auto" aria-label="منوی مدیریت">{slugs.map(([key,label,Icon])=>
        <Link href={`/${key}`} key={key} className="navlink" aria-current={section===key?"page":undefined} onClick={()=>setMenu(false)}><Icon size={17}/>{label}</Link>)}
      </nav>
      <button className="navlink mt-4" onClick={async()=>{
        try{await api("session","POST");router.replace("/login")}catch(cause){setToast((cause as Error).message)}
      }}><LogOut size={17}/> خروج</button>
    </aside>
    <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-[#292929] bg-[#131313] p-3 sm:px-6">
      <div className="flex items-center gap-3"><button className="action lg:hidden" aria-label={menu?"بستن منو":"بازکردن منو"} aria-expanded={menu} onClick={()=>setMenu(!menu)}>{menu?<X size={18}/>:<Menu size={18}/>}</button>
        <p className="font-bold">{title}</p></div>
      <form role="search" className="order-3 flex w-full gap-2 sm:order-0 sm:w-auto" onSubmit={event=>{
        event.preventDefault();
        const target=rights.includes("orders")?"orders":rights.includes("catalog")?"products":"users";
        if(quick.trim()&&allowed(target))router.push(`/${target}?search=${encodeURIComponent(quick.trim())}`);
      }}>
        <input className="control" aria-label="جست‌وجوی سریع" value={quick} maxLength={120} onChange={event=>setQuick(event.target.value)} placeholder="جست‌وجوی سریع"/>
        <button className="action" aria-label="جست‌وجو" disabled={!quick.trim()}><Search size={17}/></button>
      </form>
      <div className="flex items-center gap-3">
        <OperationalAlerts/>
        <span className="flex gap-2 text-sm"><UserRound size={17}/><bdi>{session.username}</bdi></span>
      </div>
    </header>
    <main className="mx-auto max-w-screen-2xl p-3 sm:p-6">
      <nav className="muted mb-4 flex flex-wrap items-center gap-2 text-sm" aria-label="مسیر صفحه"><Link href="/dashboard">داشبورد</Link>
        {section!=="dashboard"&&<><ArrowLeft size={13}/><Link href={`/${section}`}>{title}</Link></>}{id&&<><ArrowLeft size={13}/><span>جزئیات</span></>}</nav>
      {!allowed(section)?<Alert message="برای دسترسی به این بخش مجوز لازم است."/>:section==="dashboard"?<Dashboard/>:section==="settings"?
        <div className="grid gap-4"><ResourceList section="commissions" notify={setToast}/><ResourceList section="taxes" notify={setToast}/><ResourceList section="seo" notify={setToast}/></div>:
        section==="artist-payouts"?<Payouts id={id}/>:id?<ResourceDetail section={section} id={id} rights={rights} notify={setToast}/>:<ResourceList key={JSON.stringify(query)} section={section} filter={query} notify={setToast}/>}
    </main>
    {toast&&<div role="status" className="panel fixed bottom-4 left-4 z-50 max-w-[calc(100vw-2rem)] border-green-800 shadow-xl">{toast}</div>}
  </div>;
}
