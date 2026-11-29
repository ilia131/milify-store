"use client";
import Link from "next/link";
import {useRouter} from "next/navigation";
import {useRef,useState} from "react";
import {useStoreAddressesQuery,useStoreCartQuery,useStoreCartRemoveMutation,useStoreCartSetMutation,useStoreCheckoutItemsQuery,useStoreCreateMutation,useStoreQuoteMutation,type Invoice} from "./api";
import {AddressForm,InvoiceView} from "./account";
import {card,errorText,money,Pager,Picture,primary,State} from "./ui";

export function Cart({checkout=false}:{checkout?:boolean}){
 const [page,setPage]=useState(1),[message,setMessage]=useState(""),[address,setAddress]=useState<number>();
 const [addressPage,setAddressPage]=useState(1);
 const [estimate,setEstimate]=useState<{key:string;invoice:Invoice}>();
 const request=useRef<{key:string;id:string}|null>(null),router=useRouter();
 const submitting=useRef(false),estimating=useRef(false);
 const list=useStoreCartQuery(page);
 const addresses=useStoreAddressesQuery(addressPage,{skip:!checkout});
 const [change,changing]=useStoreCartSetMutation(),[remove,removing]=useStoreCartRemoveMutation();
 const [quote,quoting]=useStoreQuoteMutation(),[create,creating]=useStoreCreateMutation();
 const rows=list.currentData?.results??[];
 const basket=useStoreCheckoutItemsQuery();
 const items=basket.currentData??[];
 const serialized=JSON.stringify(items);
 const invalidRows=rows.some(row=>row.quantity>row.available);
 const selectedAddress=address??addresses.currentData?.results.find(a=>a.is_default)?.id;
 return <><h1 className="mb-4 text-2xl font-black">{checkout?"تکمیل سفارش":"سبد خرید"}</h1>
 <State loading={list.isFetching} error={list.isError} retry={list.refetch} empty={!rows.length}>
 <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_21rem]">
 <section className="grid min-w-0 content-start gap-3">
 {rows.map(row=><article className={card+" flex flex-wrap items-center justify-between gap-3"} key={row.variant}>
   <div className="flex min-w-0 items-center gap-3"><div className="w-16 shrink-0"><Picture src={row.image} alt={row.title}/></div><div className="min-w-0"><Link className="break-words font-bold" href={`/product/${row.slug}-${row.product}/`}>{row.title}</Link><p className="text-sm text-neutral-600">{row.artist_name} · {row.sku} · {money(row.selling_price)}</p></div></div>
   <div className="flex items-center gap-3"><label>تعداد <select className="rounded border px-2" value={row.quantity} disabled={changing.isLoading||creating.isLoading||row.available===0} onChange={e=>void change({variant:row.variant,quantity:Number(e.target.value)}).unwrap().catch(e=>setMessage(errorText(e)))}>
    {Array.from({length:Math.min(100,Math.max(row.quantity,row.available))},(_,i)=><option key={i} value={i+1} disabled={i+1>row.available}>{i+1}</option>)}
   </select></label><button className="text-red-700" disabled={removing.isLoading} onClick={()=>void remove(row.variant).unwrap().then(()=>{if(rows.length===1&&page>1)setPage(page-1);}).catch(e=>setMessage(errorText(e)))}>حذف</button></div>
   {row.quantity>row.available&&<p className="w-full text-sm text-red-800" role="status">{row.available?"تعداد را مطابق موجودی کم کنید.":"این محصول در حال حاضر قابل خرید نیست. آن را از سبد حذف کنید."}</p>}
 </article>)}
 <Pager page={page} next={!!list.currentData?.next} previous={!!list.currentData?.previous} set={setPage}/>
 {checkout&&<><div className={card}>
  <h2 className="mb-3 font-bold">نشانی ارسال</h2>
  <State loading={addresses.isFetching} error={addresses.isError} retry={addresses.refetch} empty={!addresses.currentData?.results.length}>
   <div className="grid gap-2">{addresses.currentData?.results.map(a=><label key={a.id} className="flex gap-2">
    <input type="radio" name="shipping-address" checked={selectedAddress===a.id} onChange={()=>setAddress(a.id)}/>
    {a.details.recipient} · {a.details.city}، {a.details.street}، پلاک {a.details.number}
   </label>)}</div>
   <Pager page={addressPage} next={!!addresses.currentData?.next} previous={!!addresses.currentData?.previous} set={setAddressPage}/>
  </State>
 </div><AddressForm onSaved={a=>setAddress(a.id)}/></>}
 </section>
 <aside className={card+" h-fit space-y-4 md:sticky md:top-4"}>
  <h2 className="font-black">خلاصهٔ سبد خرید</h2>
  <button className="w-full rounded-lg border px-3 py-2 hover:bg-neutral-50" disabled={quoting.isLoading||basket.isFetching||basket.isError||!items.length||invalidRows} onClick={async()=>{
   if(estimating.current)return;
   estimating.current=true;
   setEstimate(undefined);setMessage("");
   try{const result=await quote(items).unwrap();setEstimate({key:serialized,invoice:result.invoice});}
   catch(e){setMessage(errorText(e));}
   finally{estimating.current=false;}
  }}>{quoting.isLoading?"در حال محاسبه…":"محاسبهٔ فاکتور"}</button>
  {basket.isError&&<p role="alert">{errorText(basket.error)}</p>}
  {estimate?.key===serialized&&<InvoiceView invoice={estimate.invoice}/>}
  {checkout?<button className={primary+" w-full"} disabled={!selectedAddress||estimate?.key!==serialized||creating.isLoading||basket.isFetching||basket.isError||invalidRows} onClick={async()=>{
   if(!selectedAddress||submitting.current)return;
   submitting.current=true;
   setMessage("");
   const key=serialized+":"+selectedAddress;
   if(request.current?.key!==key) {
    let id=crypto.randomUUID();
    try {
     const saved=JSON.parse(sessionStorage.getItem("milify-store-checkout")??"null");
     if(saved?.key===key&&Date.now()-saved.createdAt<15*60*1000&&typeof saved.id==="string") id=saved.id;
     else sessionStorage.setItem("milify-store-checkout",JSON.stringify({key,id,createdAt:Date.now()}));
    } catch {/* The in-memory request key still protects this attempt. */}
    request.current={key,id};
   }
   try {
    const result=await create({request_key:request.current.id,items,address_id:selectedAddress}).unwrap();
    router.push(`/account/orders/${result.id}/`);
   } catch(e) {
    setMessage(errorText(e));
   } finally {submitting.current=false;}
  }}>{creating.isLoading?"در حال ثبت…":"ثبت سفارش و انتخاب پرداخت"}</button>:<Link className={primary+" w-full"} href="/checkout/">ادامه خرید</Link>}
  {checkout&&!selectedAddress&&<p className="text-sm text-neutral-600">برای ادامه، نشانی ارسال را انتخاب کنید.</p>}
 </aside></div>
 </State><p role="status" className="mt-3">{message}</p></>;
}
