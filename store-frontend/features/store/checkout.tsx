"use client";
import Link from "next/link";
import {useRouter} from "next/navigation";
import {useRef,useState} from "react";
import {useStoreAddressesQuery,useStoreCartQuery,useStoreCartRemoveMutation,useStoreCartSetMutation,useStoreCheckoutItemsQuery,useStoreCreateMutation,useStoreQuoteMutation,type Invoice} from "./api";
import {AddressForm,InvoiceView} from "./account";
import {card,control,errorText,money,Pager,Picture,primary,State} from "./ui";

export function Cart({checkout=false}:{checkout?:boolean}){
 const [page,setPage]=useState(1),[message,setMessage]=useState(""),[address,setAddress]=useState<number>();
 const [addressPage,setAddressPage]=useState(1);
 const [estimate,setEstimate]=useState<{key:string;invoice:Invoice}>();
 const request=useRef<{key:string;id:string}|null>(null),router=useRouter();
 const list=useStoreCartQuery(page);
 const addresses=useStoreAddressesQuery(addressPage,{skip:!checkout});
 const [change,changing]=useStoreCartSetMutation(),[remove,removing]=useStoreCartRemoveMutation();
 const [quote,quoting]=useStoreQuoteMutation(),[create,creating]=useStoreCreateMutation();
 const rows=list.currentData?.results??[];
 const basket=useStoreCheckoutItemsQuery();
 const items=basket.currentData??[];
 const serialized=JSON.stringify(items);
 const selectedAddress=address??addresses.currentData?.results.find(a=>a.is_default)?.id;
 return <><h1 className="mb-4 text-2xl font-black">{checkout?"تکمیل سفارش":"سبد خرید"}</h1>
 <State loading={list.isFetching} error={list.isError} retry={list.refetch} empty={!rows.length}>
 <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_21rem]">
 <section className="grid content-start gap-3">
 {rows.map(row=><article className={card+" flex flex-wrap items-center justify-between gap-3"} key={row.variant}>
   <div className="flex min-w-0 items-center gap-3"><div className="w-16 shrink-0"><Picture src={row.image} alt={row.title}/></div><div className="min-w-0"><Link className="break-words font-bold" href={`/product/${row.slug}-${row.product}/`}>{row.title}</Link><p className="text-sm text-neutral-600">{row.artist_name} · {row.sku} · {money(row.selling_price)}</p></div></div>
   <div className="flex items-center gap-3"><label>تعداد <select className="rounded border px-2" value={row.quantity} disabled={changing.isLoading} onChange={e=>void change({variant:row.variant,quantity:Number(e.target.value)}).unwrap().catch(e=>setMessage(errorText(e)))}>
    {Array.from({length:Math.min(100,Math.max(row.quantity,row.available))},(_,i)=><option key={i} value={i+1} disabled={i+1>row.available}>{i+1}</option>)}
   </select></label><button className="text-red-700" disabled={removing.isLoading} onClick={()=>void remove(row.variant).unwrap().then(()=>{if(rows.length===1&&page>1)setPage(page-1);}).catch(e=>setMessage(errorText(e)))}>حذف</button></div>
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
 <aside className={card+" h-fit space-y-4"}>
  <h2 className="font-black">خلاصهٔ سبد خرید</h2>
  <button className="w-full rounded-lg border px-3 py-2" disabled={quoting.isLoading||basket.isFetching||!items.length} onClick={async()=>{try{const result=await quote(items).unwrap();setEstimate({key:serialized,invoice:result.invoice});setMessage("");}catch(e){setMessage(errorText(e));}}}>محاسبهٔ فاکتور</button>
  {basket.isError&&<p role="alert">{errorText(basket.error)}</p>}
  {estimate?.key===serialized&&<InvoiceView invoice={estimate.invoice}/>}
  {checkout?<button className={primary+" w-full"} disabled={!selectedAddress||estimate?.key!==serialized||creating.isLoading||basket.isFetching||basket.isError} onClick={async()=>{
   if(!selectedAddress)return;
   const key=serialized+":"+selectedAddress;
   if(request.current?.key!==key)request.current={key,id:crypto.randomUUID()};
   try{const result=await create({request_key:request.current.id,items,address_id:selectedAddress}).unwrap();router.push(`/account/orders/${result.id}/`);}catch(e){setMessage(errorText(e));}
  }}>ثبت سفارش و انتخاب پرداخت</button>:<Link className={primary+" w-full"} href="/checkout/">ادامه خرید</Link>}
 </aside></div>
 </State><p role="status" className="mt-3">{message}</p></>;
}
