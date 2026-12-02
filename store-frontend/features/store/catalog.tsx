"use client";
import Link from "next/link";
import { useRef, useState } from "react";
import { useDebounce } from "use-debounce";
import { useRouter } from "next/navigation";
import { ArrowLeft, LayoutGrid, Music2, SlidersHorizontal, UserRound } from "lucide-react";
import {PurchaseSupport, StoryLink} from "./support";
import {MarketplaceHome} from "./home";
import {FormInput} from "./forms";
import {useAuthenticated} from "./session";
import { useFollowArtistMutation,useGetArtistFollowersQuery,useIsFollowingQuery } from "@/redux/services/followApiSlice";
import { type Category,type Page,type Product,useStoreCartSetMutation,useStoreCategoriesQuery,useStoreProductQuery,useStoreProductsQuery,useStoreSellerQuery } from "./api";
import { card,control,errorText,money,Pager,pathFor,Picture,primary,secondary,SignIn,State } from "./ui";

export function ProductCard({p,base}:{p:Product;base:string}) {
  const v = p.variants.find(item=>item.available>0) ?? p.variants[0];
  return <article className="store-product">
    <Link className="store-product-image" href={base+pathFor(p)}><Picture src={p.images[0]?.image} alt={p.title}/></Link>
    <div className="store-product-info"><Link className="block break-words font-bold" href={base+pathFor(p)}>{p.title}</Link>
    <Link className="mt-1 block break-words text-sm text-neutral-600" href={base+`/artist/${p.store}/`}>{p.artist_name}</Link>
    {v&&<div className="mt-3 text-sm"><strong className="store-price">{money(v.selling_price)}</strong>{Number(v.original_price)>Number(v.selling_price)&&<del className="block text-neutral-500">{money(v.original_price)}</del>}</div>}
    <p className="store-status mt-2">{v?.available ? "موجود" : "ناموجود"}</p>
    <Link className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-green-800" href={base+pathFor(p)}>مشاهده محصول <ArrowLeft size={14}/></Link></div>
  </article>;
}

export function Catalog({base,category,store,initialQuery="",home=false,artistProfile=false,initial,initialCategories}:{base:string;category?:string;store?:string;initialQuery?:string;home?:boolean;artistProfile?:boolean;initial?:Page<Product>|null;initialCategories?:Page<Category>|null}) {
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
  const homeProducts = initial?.results ?? products.data?.results ?? [];
  const filterForm = (
      <form className={card+" store-filters"} onSubmit={event=>event.preventDefault()}>
        <h3 className="store-section-label"><SlidersHorizontal size={17} aria-hidden/> فیلتر محصولات</h3>
        <label>جست‌وجو<input className={control} value={query} onChange={e=>{setQuery(e.target.value);setPage(1);}} maxLength={100} placeholder="محصول یا هنرمند"/></label>
        {(["min_price","max_price"] as const).map((key,i)=><FormInput key={key} label={i?"حداکثر قیمت به تومان":"حداقل قیمت به تومان"}
          error={priceErrors[key]} type="number" min={0} max={9999999999} step={1} inputMode="numeric" value={filters[key]}
          onChange={e=>{setFilters({...filters,[key]:e.target.value});setPage(1);}}/>)}

        <label className="flex gap-2"><input type="checkbox" checked={filters.in_stock==="true"} onChange={e=>{setFilters({...filters,in_stock:e.target.checked?"true":""});setPage(1);}}/>فقط موجود</label>
        <label>مرتب‌سازی<select className={control} value={filters.sort} onChange={e=>{setFilters({...filters,sort:e.target.value});setPage(1);}}><option value="new">جدیدترین</option><option value="price">ارزان‌ترین</option><option value="-price">گران‌ترین</option></select></label>
      </form>
  );
  return <div className="store-catalog">
    {home&&<MarketplaceHome base={base} categories={categoryRows} products={homeProducts}/>}
    {!store&&!home&&<nav className="store-categories" aria-label="دسته‌بندی‌ها">
      {categoryRows.map(c=><Link key={c.code} className="store-category" aria-current={c.code.toLowerCase()===category?"page":undefined} href={base+`/category/${c.code.toLowerCase()}/`}>{c.name}</Link>)}
    </nav>}
    <section id="catalog" className={home?"store-listing store-listing-home":store?"store-listing store-listing-artist":"store-listing"}>
      {(artistProfile||home)
        ? <details className="store-artist-filters"><summary><SlidersHorizontal size={17} aria-hidden/> فیلتر محصولات</summary>{filterForm}</details>
        : filterForm}

      <div className="min-w-0">
        <h2 className={artistProfile?"store-artist-grid-title":"store-section-label mb-4 text-xl"}><LayoutGrid size={21} aria-hidden/>{title??(store?"محصولات هنرمند":home?"محصولات و مرچ هنرمندان":"محصولات فروشگاه")}</h2>
        {invalidFilters?<p className={card}>بازهٔ قیمت را اصلاح کنید تا نتایج نمایش داده شوند.</p>:<State loading={!result&&products.isFetching} error={!result&&products.isError} empty={!result?.results.length} retry={products.refetch}>
          <div className={artistProfile?"store-artist-gallery":"store-product-grid"}>
            {result?.results.map(p=><ProductCard key={p.id} p={p} base={base}/>)}
          </div>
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
    <div className="store-detail">
      <section className="store-gallery" aria-label="تصاویر محصول">
        <Picture src={p.images[photo]?.image} alt={p.title} sizes="(max-width:767px) 100vw, 600px"/>
        <div className="store-thumbnails">{p.images.map((item,i)=><button key={item.id} aria-label={`تصویر ${i+1}`} aria-pressed={photo===i} onClick={()=>setPhoto(i)}><Picture src={item.image} alt=""/></button>)}</div>
      </section>
      <section className={card+" store-product-details"}>
        <Link className="store-product-seller" href={base+`/artist/${p.store}/`}>
          {store.data?.artist_image&&<span><Picture src={store.data.artist_image} alt="" sizes="42px"/></span>}
          <strong>{p.artist_name}</strong><span>مشاهدهٔ فروشگاه <ArrowLeft size={15} aria-hidden/></span>
        </Link>
        <h1 className="store-page-title break-words">{p.title}</h1>
        {p.description&&<p className="whitespace-pre-wrap break-words text-neutral-700">{p.description}</p>}
        {Object.keys(p.specifications).length>0&&<a className="store-product-spec-link" href="#product-specifications">مشخصات و جزئیات محصول</a>}
        <label>انتخاب مدل<select className={control} value={id} onChange={e=>{setId(Number(e.target.value));setCount(1);}}>
          {p.variants.map(v=><option value={v.id} key={v.id}>{Object.values(v.attributes).join(" · ")||v.sku}{v.available?"":" — ناموجود"}</option>)}
        </select></label>
        {selected&&<><div className="store-product-price-panel"><strong className="store-price text-2xl">{money(selected.selling_price)}</strong>
          {Number(selected.original_price)>Number(selected.selling_price)&&<del className="mr-2 text-neutral-500">{money(selected.original_price)}</del>}</div>
          <FormInput label="تعداد" type="number" min={1} max={Math.max(1,max)} step={1} inputMode="numeric"
           error={max&&(!Number.isInteger(count)||count<1||count>max)?"تعداد باید عدد صحیح و در محدودهٔ موجودی باشد.":undefined}
           value={count||""} disabled={!max} onChange={e=>setCount(e.target.valueAsNumber||0)}/>
          <p className="text-sm">{max?"موجود برای خرید":"ناموجود"}</p></>}
        {authed?<div className="flex flex-wrap gap-2"><button className={primary} disabled={!max||(!Number.isInteger(count)||count<1||count>max)||mutation.isLoading} onClick={()=>void submit(false)}>افزودن به سبد</button>
          <button className={secondary} disabled={!max||(!Number.isInteger(count)||count<1||count>max)||mutation.isLoading} onClick={()=>void submit(true)}>ادامه خرید</button></div>:<SignIn base={base}/>}
        <PurchaseSupport base={base} productTitle={p.title} shipping={store.data}/>
        <StoryLink path={base+pathFor(p)}/>
        {status&&<p role="alert" className="text-sm text-red-800">{status}</p>}
        {added&&<aside role="status" className="store-cart-notice fixed inset-x-4 z-30 mx-auto flex max-w-md flex-wrap items-center justify-between gap-3 rounded-xl border border-green-300 bg-green-50 p-4 text-green-950 shadow-lg">
          <span>سبد خرید به‌روزرسانی شد.</span>
          <Link className="font-bold underline" href={base+"/cart/"}>مشاهده سبد</Link>
          <button type="button" aria-label="بستن پیام سبد خرید" onClick={()=>setAdded(false)}>بستن</button>
        </aside>}
      </section>
    </div>
    {!!Object.keys(p.specifications).length&&<section id="product-specifications" className={card}><h2 className="mb-3 font-black">مشخصات محصول</h2><dl>{Object.entries(p.specifications).map(([key,value])=><div key={key} className="flex justify-between gap-3 border-t py-2"><dt>{key}</dt><dd>{typeof value==="object"?JSON.stringify(value):String(value)}</dd></div>)}</dl></section>}
    <Catalog base={base} store={String(p.store)}/>
  </div>;
}

export function ArtistStore({base,id,initial}:{base:string;id:string;initial?:import("./api").Store|null}) {
  const store=useStoreSellerQuery(id);
  const data=store.data??initial;
  return <State loading={!data&&store.isLoading} error={!data&&store.isError} retry={store.refetch}>
    {data&&<><SellerHeader base={base} store={data}/><Catalog base={base} store={id} artistProfile/></>}
  </State>;
}
function SellerHeader({base,store}:{base:string;store:import("./api").Store}) {
  const authed=useAuthenticated();
  const uuid=store.artist_uuid;
  const followers=useGetArtistFollowersQuery(uuid);
  const following=useIsFollowingQuery(uuid,{skip:!authed});
  const [toggle,mutation]=useFollowArtistMutation();
  const [error,setError]=useState("");
  return <section className="store-artist">
    <div className="store-artist-cover">
      {store.banner&&<Picture src={store.banner} alt="" sizes="100vw"/>}
    </div>
    <div className="store-artist-body">
      <div className="store-artist-avatar">{store.artist_image?<Picture src={store.artist_image} alt={store.artist_name} sizes="140px"/>:<UserRound size={44} aria-hidden/>}</div>
      <div className="store-artist-identity">
        <h1 className="store-page-title">{store.name}</h1>
        {store.artist_name&&store.artist_name!==store.name&&<p className="store-artist-name">{store.artist_name}</p>}
        {followers.data&&<p className="store-artist-stat"><strong>{Number(followers.data.followers_count).toLocaleString("fa-IR")}</strong> دنبال‌کننده</p>}
        <div className="store-artist-actions">
          {authed?<button className={following.data?.is_following?secondary:primary} disabled={mutation.isLoading||following.isFetching||following.isError} onClick={async()=>{
            try {await toggle(uuid).unwrap();await Promise.all([following.refetch(),followers.refetch()]);}catch(e){setError(errorText(e));}
          }}>{following.data?.is_following?"لغو دنبال‌کردن":"دنبال‌کردن"}</button>:<Link className={primary} href={base+"/account/login/"}>ورود برای دنبال‌کردن</Link>}
          {store.artist_name&&<a className={secondary} href={`https://milify.ir/artist/${encodeURIComponent(store.artist_name)}`}><Music2 size={17} aria-hidden/> صفحه موسیقی</a>}
        </div>
        {error&&<p role="alert">{error}</p>}
        {(store.description||store.artist_bio)&&<p className="store-artist-bio">{store.description||store.artist_bio}</p>}
      </div>
    </div>
  </section>;
}
