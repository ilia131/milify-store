"use client";
import Link from "next/link";
import { useRef, useState } from "react";
import { useDebounce } from "use-debounce";
import { useRouter } from "next/navigation";
import { ArrowLeft, ShoppingBag } from "lucide-react";
import {FormInput} from "./forms";
import {useAuthenticated} from "./session";
import { useFollowArtistMutation,useGetArtistFollowersQuery,useIsFollowingQuery } from "@/redux/services/followApiSlice";
import { type Category,type Page,type Product,useStoreCartSetMutation,useStoreCategoriesQuery,useStoreProductQuery,useStoreProductsQuery,useStoreSellerQuery } from "./api";
import { card,control,errorText,money,Pager,pathFor,Picture,primary,SignIn,State } from "./ui";

export function ProductCard({p,base}:{p:Product;base:string}) {
  const v = p.variants.find(item=>item.available>0) ?? p.variants[0];
  return <article className="group min-w-0 rounded-2xl border border-neutral-200 bg-white p-3 transition-shadow hover:shadow-md focus-within:shadow-md">
    <Link href={base+pathFor(p)}><Picture src={p.images[0]?.image} alt={p.title}/></Link>
    <Link className="mt-3 block break-words font-bold" href={base+pathFor(p)}>{p.title}</Link>
    <Link className="mt-1 block break-words text-sm text-neutral-600" href={base+`/artist/${p.store}/`}>{p.artist_name}</Link>
    {v&&<div className="mt-3 text-sm"><strong>{money(v.selling_price)}</strong>{Number(v.original_price)>Number(v.selling_price)&&<del className="block text-neutral-500">{money(v.original_price)}</del>}</div>}
    <p className="mt-2 text-xs text-neutral-600">{v?.available ? "موجود" : "ناموجود"}</p>
    <Link className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-green-800" href={base+pathFor(p)}>مشاهده محصول <ArrowLeft size={14}/></Link>
  </article>;
}

export function Catalog({base,category,store,initialQuery="",home=false,initial,initialCategories}:{base:string;category?:string;store?:string;initialQuery?:string;home?:boolean;initial?:Page<Product>|null;initialCategories?:Page<Category>|null}) {
  const [query,setQuery]=useState(initialQuery);
  const [debounced]=useDebounce(query,280);
  const [filters,setFilters]=useState({min_price:"",max_price:"",sort:"new",in_stock:""});
  const [page,setPage]=useState(1);
  const categories=useStoreCategoriesQuery();
  const priceErrors: Record<string,string> = {};
  for (const key of ["min_price","max_price"] as const) {
    if (filters[key] && !/^[0-9]{1,10}$/.test(filters[key])) priceErrors[key]="قیمت باید عدد صحیح نامنفی و حداکثر ده‌رقمی باشد.";
  }
  if (filters.min_price && filters.max_price && Number(filters.min_price)>Number(filters.max_price) && !priceErrors.max_price) {
    priceErrors.max_price="حداکثر قیمت باید از حداقل کمتر نباشد.";
  }
  const invalidFilters=Object.keys(priceErrors).length>0;
  const products=useStoreProductsQuery(
    {page:String(page),q:debounced,...filters,...(category?{category:category.toUpperCase()}:{}),...(store?{store}:{})},
    {skip:invalidFilters},
  );
  const categoryRows=categories.data?.results??initialCategories?.results??[];
  const result=products.currentData??(!debounced&&page===1&&!filters.min_price&&!filters.max_price&&!filters.in_stock&&filters.sort==="new"?initial:null);
  const title=categoryRows.find(c=>c.code.toLowerCase()===category)?.name;
  return <div className="space-y-7">
    {home&&<section className="overflow-hidden rounded-3xl bg-[#151b17] p-7 text-white md:p-14">
      <p className="font-bold text-[#b4f340]">MILIFY STORE</p>
      <h1 className="mt-4 max-w-xl text-3xl font-black leading-relaxed md:text-5xl">فروشگاه محصولات اختصاصی هنرمندان</h1>
      <a className={primary+" mt-6"} href="#catalog"><ShoppingBag size={18} className="ml-2"/> مشاهده محصولات</a>
    </section>}
    {!store&&<nav className="flex flex-wrap gap-2" aria-label="دسته‌بندی‌ها">
      {categoryRows.map(c=><Link key={c.code} className="rounded-full border border-neutral-200 bg-white px-4 py-2 text-sm" href={base+`/category/${c.code.toLowerCase()}/`}>{c.name}</Link>)}
    </nav>}
    {home&&initial&&categoryRows.filter(c=>initial.results.some(p=>p.category===c.code)).map(c=><section key={c.code} className="space-y-3">
      <div className="flex items-center justify-between gap-3"><h2 className="text-xl font-black">{c.name}</h2><Link className="text-sm text-green-800 underline" href={`/category/${c.code.toLowerCase()}/`}>مشاهده همه</Link></div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">{initial.results.filter(p=>p.category===c.code).slice(0,4).map(p=><ProductCard p={p} key={p.id} base={base}/>)}</div>
    </section>)}
    <section id="catalog" className="grid gap-5 md:grid-cols-[13rem_minmax(0,1fr)]">
      <form className={card+" grid h-fit gap-3"} onSubmit={event=>event.preventDefault()}>
        <label>جست‌وجو<input className={control} value={query} onChange={e=>{setQuery(e.target.value);setPage(1);}} maxLength={100} placeholder="محصول یا هنرمند"/></label>
        {(["min_price","max_price"] as const).map((key,i)=><FormInput key={key} label={i?"حداکثر قیمت به تومان":"حداقل قیمت به تومان"}
          error={priceErrors[key]} type="number" min={0} max={9999999999} step={1} inputMode="numeric" value={filters[key]}
          onChange={e=>{setFilters({...filters,[key]:e.target.value});setPage(1);}}/>)}

        <label className="flex gap-2"><input type="checkbox" checked={filters.in_stock==="true"} onChange={e=>{setFilters({...filters,in_stock:e.target.checked?"true":""});setPage(1);}}/>فقط موجود</label>
        <label>مرتب‌سازی<select className={control} value={filters.sort} onChange={e=>{setFilters({...filters,sort:e.target.value});setPage(1);}}><option value="new">جدیدترین</option><option value="price">ارزان‌ترین</option><option value="-price">گران‌ترین</option></select></label>
      </form>
      <div className="min-w-0">
        <h2 className="mb-3 text-xl font-black">{title??(store?"محصولات هنرمند":"محصولات فروشگاه")}</h2>
        {invalidFilters?<p className={card}>بازهٔ قیمت را اصلاح کنید تا نتایج نمایش داده شوند.</p>:<State loading={!result&&products.isFetching} error={!result&&products.isError} empty={!result?.results.length} retry={products.refetch}>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 xl:grid-cols-4">{result?.results.map(p=><ProductCard key={p.id} p={p} base={base}/>)}</div>
          <Pager page={page} next={!!result?.next} previous={!!result?.previous} set={setPage}/>
        </State>}
      </div>
    </section>
  </div>;
}

export function ProductDetail({base,id,initial}:{base:string;id:string;initial?:Product|null}) {
  const p=useStoreProductQuery(id);
  const data=p.data??initial;
  return <State loading={!data&&p.isLoading} error={!data&&p.isError} retry={p.refetch}>{data&&<ProductSelection key={data.id} p={data} base={base}/>}</State>;
}
function ProductSelection({p,base}:{p:Product;base:string}) {
  const [photo,setPhoto]=useState(0);
  const [id,setId]=useState(p.variants.find(v=>v.available)?.id??p.variants[0]?.id);
  const [count,setCount]=useState(1);
  const [status,setStatus]=useState("");
  const [added,setAdded]=useState(false);
  const addInFlight=useRef(false);
  const [add,mutation]=useStoreCartSetMutation();
  const authed=useAuthenticated();
  const router=useRouter();
  const store=useStoreSellerQuery(String(p.store));
  const selected=p.variants.find(v=>v.id===id);
  const max=selected?Math.min(selected.available,selected.purchase_limit,100):0;
  async function submit(buy:boolean) {
    if (!selected||!Number.isInteger(count)||count<1||count>max||addInFlight.current) return;
    addInFlight.current=true;
    setStatus("");setAdded(false);
    try {
      await add({variant:selected.id,quantity:count}).unwrap();
      if(buy) router.push(base+"/checkout/"); else setAdded(true);
    } catch(e) {setStatus(errorText(e));}
    finally {addInFlight.current=false;}
  }
  return <div className="space-y-7">
    <div className="grid gap-6 md:grid-cols-2">
      <section className={card}>
        <Picture src={p.images[photo]?.image} alt={p.title}/>
        <div className="mt-3 grid grid-cols-5 gap-2">{p.images.map((item,i)=><button key={item.id} aria-label={`تصویر ${i+1}`} aria-pressed={photo===i} onClick={()=>setPhoto(i)}><Picture src={item.image} alt=""/></button>)}</div>
      </section>
      <section className={card+" grid content-start gap-4"}>
        <Link className="text-sm text-green-800 underline" href={base+`/artist/${p.store}/`}>{p.artist_name}</Link>
        <h1 className="break-words text-3xl font-black">{p.title}</h1>
        <p className="whitespace-pre-wrap break-words text-neutral-700">{p.description}</p>
        <label>انتخاب مدل<select className={control} value={id} onChange={e=>{setId(Number(e.target.value));setCount(1);}}>
          {p.variants.map(v=><option value={v.id} key={v.id}>{Object.values(v.attributes).join(" · ")||v.sku}{v.available?"":" — ناموجود"}</option>)}
        </select></label>
        {selected&&<><div><strong className="text-xl">{money(selected.selling_price)}</strong>
          {Number(selected.original_price)>Number(selected.selling_price)&&<del className="mr-2 text-neutral-500">{money(selected.original_price)}</del>}</div>
          <FormInput label="تعداد" type="number" min={1} max={Math.max(1,max)} step={1} inputMode="numeric"
           error={max&&(!Number.isInteger(count)||count<1||count>max)?"تعداد باید عدد صحیح و در محدودهٔ موجودی باشد.":undefined}
           value={count||""} disabled={!max} onChange={e=>setCount(e.target.valueAsNumber||0)}/>
          <p className="text-sm">{max?"موجود برای خرید":"ناموجود"}</p></>}
        {store.data&&<p className="text-sm">ارسال با {store.data.shipping_method} · {money(store.data.shipping_price)}</p>}
        {authed?<div className="flex flex-wrap gap-2"><button className={primary} disabled={!max||(!Number.isInteger(count)||count<1||count>max)||mutation.isLoading} onClick={()=>void submit(false)}>افزودن به سبد</button>
          <button className="rounded-lg border px-4 disabled:opacity-50" disabled={!max||(!Number.isInteger(count)||count<1||count>max)||mutation.isLoading} onClick={()=>void submit(true)}>ادامه خرید</button></div>:<SignIn base={base}/>}
        {status&&<p role="alert" className="text-sm text-red-800">{status}</p>}
        {added&&<aside role="status" className="fixed inset-x-4 bottom-4 z-30 mx-auto flex max-w-md flex-wrap items-center justify-between gap-3 rounded-xl border border-green-300 bg-green-50 p-4 text-green-950 shadow-lg">
          <span>سبد خرید به‌روزرسانی شد.</span>
          <Link className="font-bold underline" href={base+"/cart/"}>مشاهده سبد</Link>
          <button type="button" aria-label="بستن پیام سبد خرید" onClick={()=>setAdded(false)}>بستن</button>
        </aside>}
      </section>
    </div>
    {!!Object.keys(p.specifications).length&&<section className={card}><h2 className="mb-3 font-black">مشخصات محصول</h2><dl>{Object.entries(p.specifications).map(([key,value])=><div key={key} className="flex justify-between gap-3 border-t py-2"><dt>{key}</dt><dd>{typeof value==="object"?JSON.stringify(value):String(value)}</dd></div>)}</dl></section>}
    <Catalog base={base} store={String(p.store)}/>
  </div>;
}

export function ArtistStore({base,id,initial}:{base:string;id:string;initial?:import("./api").Store|null}) {
  const store=useStoreSellerQuery(id);
  const data=store.data??initial;
  return <State loading={!data&&store.isLoading} error={!data&&store.isError} retry={store.refetch}>
    {data&&<><SellerHeader base={base} store={data}/><Catalog base={base} store={id}/></>}
  </State>;
}
function SellerHeader({base,store}:{base:string;store:import("./api").Store}) {
  const authed=useAuthenticated();
  const uuid=store.artist_uuid;
  const followers=useGetArtistFollowersQuery(uuid);
  const following=useIsFollowingQuery(uuid,{skip:!authed});
  const [toggle,mutation]=useFollowArtistMutation();
  const [error,setError]=useState("");
  return <section className={card+" mb-6 grid gap-4"}>
    {store.banner&&<div className="max-h-64 overflow-hidden"><Picture src={store.banner} alt={store.name}/></div>}
    <div className="w-24"><Picture src={store.artist_image} alt={store.artist_name}/></div>
    <h1 className="text-3xl font-black">{store.name}</h1>
    <p className="break-words">{store.description||store.artist_bio}</p>
    {followers.data&&<p>{Number(followers.data.followers_count).toLocaleString("fa-IR")} دنبال‌کننده</p>}
    {authed?<button className={primary+" w-fit"} disabled={mutation.isLoading||following.isFetching||following.isError} onClick={async()=>{
      try {await toggle(uuid).unwrap();await Promise.all([following.refetch(),followers.refetch()]);}catch(e){setError(errorText(e));}
    }}>{following.data?.is_following?"لغو دنبال‌کردن":"دنبال‌کردن"}</button>:<Link className="underline" href={base+"/account/"}>ورود برای دنبال‌کردن</Link>}
    {error&&<p role="alert">{error}</p>}
    {store.artist_name&&<div><h2 className="font-bold">دیگر زمینه‌های فعالیت این آرتیست</h2><a className="underline" href={`https://milify.ir/artist/${encodeURIComponent(store.artist_name)}`}>صفحه هنرمند در موسیقی میلی‌فای</a></div>}
  </section>;
}
