import {AuthPage} from "@/features/store/auth";
import {PaymentResult} from "@/features/store/payment";
import type { Metadata } from "next";
import { notFound,redirect } from "next/navigation";
import Link from "next/link";
import {publicApi,publicLookup} from "@/lib/backend";
import type {Category,Page,Product,Store} from "@/features/store/api";
import {Account,Addresses,OrderDetail,Orders,Protected,Transactions} from "@/features/store/account";
import {ArtistStore,Catalog,ProductDetail} from "@/features/store/catalog";
import {Cart} from "@/features/store/checkout";

type Props={params:Promise<{segments?:string[]}>;searchParams:Promise<{q?:string|string[];order?:string|string[];registered?:string|string[]}>};
type Seo={title:string;description:string;canonical:string;image:string|null;indexable:boolean;keywords:string;og_title:string;og_description:string;og_image:string|null;twitter_title:string;twitter_description:string;twitter_image:string|null};
const productId=(slug:string)=>slug.match(/-(\d+)$/)?.[1]??"";
const numeric=(value:string)=>/^\d+$/.test(value);

export async function generateMetadata({params}:Props):Promise<Metadata>{
 const [kind,key]= (await params).segments??[];
 if (!kind) return {alternates:{canonical:"/"}};
 if (["account","checkout","cart","search","payment"].includes(kind))return {robots:{index:false,follow:false}};
 const id=kind==="product"?productId(key??""):key;
 if(!id||!["product","category","artist"].includes(kind))return {};
 const seo=await publicApi<Seo>(`seo/store/${kind}/${encodeURIComponent(id)}/`);
 return seo?{title:seo.title,description:seo.description,keywords:seo.keywords||undefined,robots:{index:seo.indexable,follow:true},alternates:{canonical:seo.canonical},
   openGraph:{title:seo.og_title,description:seo.og_description,url:seo.canonical,images:seo.og_image?[seo.og_image]:[]},
   twitter:{card:seo.twitter_image?"summary_large_image":"summary",title:seo.twitter_title,description:seo.twitter_description,images:seo.twitter_image?[seo.twitter_image]:[]}}:{robots:{index:false,follow:true}};
}

function Structured({data}:{data:object}){
 return <script type="application/ld+json" dangerouslySetInnerHTML={{__html:JSON.stringify(data).replace(/</g,"\\u003c")}}/>;
}
export default async function PageView({params,searchParams}:Props){
 const parts=(await params).segments??[];
 const [section,key,id]=parts;
 if(!parts.length){
  const [initial,initialCategories]=await Promise.all([publicApi<Page<Product>>("artist-merchandise/"),publicApi<Page<Category>>("merchandise-categories/")]);
  return <><Structured data={{"@context":"https://schema.org","@type":"Organization",name:"Milify Store",url:"https://store.milify.ir"}}/><Catalog base="" home initial={initial} initialCategories={initialCategories}/></>;
 }
 if(section==="search"&&parts.length===1){
  const q=(await searchParams).q;
  const query=typeof q==="string"?q:"";
  return <Catalog key={query} base="" initialQuery={query}/>;
 }
 const trail=<nav className="mb-4 text-sm text-neutral-600"><Link href="/">فروشگاه</Link> / {section==="product"?"محصول":section==="artist"?"هنرمند":"دسته‌بندی"}</nav>;
 if(section==="category"&&key&&parts.length===2){
  const categories=await publicApi<Page<Category>>("merchandise-categories/");
  if(categories&&!categories.results.some(c=>c.code.toLowerCase()===key))notFound();
  const initial=await publicApi<Page<Product>>("artist-merchandise/?category="+encodeURIComponent(key.toUpperCase()));
  return <>{trail}<Catalog base="" category={key} initial={initial} initialCategories={categories}/></>;
 }
 if(section==="artist"&&key&&numeric(key)&&parts.length===2){
  const artist=await publicLookup<Store>(`artist-stores/${key}/`);
  if(artist.missing)notFound();
  return <>{trail}{artist.data&&<Structured data={{"@context":"https://schema.org","@type":"Organization",
     name:artist.data.name,description:artist.data.description,url:`https://store.milify.ir/artist/${key}/`}}/>}
    <ArtistStore base="" id={key} initial={artist.data}/></>;
 }
 if(section==="product"&&key&&parts.length===2){
  const id=productId(key);
  if(!id)notFound();
  const {data:p,missing}=await publicLookup<Product>(`artist-merchandise/${id}/`);
  if(missing)notFound();
  if(p&&key!==p.slug+"-"+p.id)redirect(`/product/${p.slug}-${p.id}/`);
  return <>{trail}{p&&<Structured data={{"@context":"https://schema.org","@type":"Product",name:p.title,description:p.description,image:p.images.map(i=>i.image),
   offers:p.variants.map(v=>({"@type":"Offer",price:String(Number(v.selling_price)*10),priceCurrency:"IRR",
    availability:`https://schema.org/${v.available?"InStock":"OutOfStock"}`,seller:{"@type":"Organization",name:p.artist_name}}))}}/>}
   <ProductDetail base="" id={id} initial={p}/></>;
 }
 if(parts.length===1&&section==="cart")return <Protected><Cart/></Protected>;
 if(parts.length===1&&section==="checkout")return <Protected><Cart checkout/></Protected>;
 if(section==="payment"&&key==="result"&&parts.length===2){
  const order=(await searchParams).order;
  return typeof order==="string"&&/^[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}$/i.test(order)
   ? <Protected><PaymentResult id={order}/></Protected> : <PaymentResult/>;
 }
 if(section==="account"){
  if(parts.length===2&&key==="login")return <AuthPage key="login" registered={(await searchParams).registered==="1"}/>;
  if(parts.length===2&&key==="register")return <AuthPage key="register" registerMode/>;
  if(parts.length===1)return <Account/>;
  if(parts.length===2&&key==="addresses")return <Protected><Addresses/></Protected>;
  if(parts.length===2&&key==="orders")return <Protected><Orders/></Protected>;
  if(parts.length===2&&key==="transactions")return <Protected><Transactions/></Protected>;
  if(parts.length===3&&key==="orders"&&/^[\da-f-]{36}$/i.test(id??""))return <Protected><OrderDetail id={id}/></Protected>;
 }
 notFound();
}
