"use client";
import {CreditCard, MapPin, ReceiptText, ShoppingBag, Trash2} from "lucide-react";
import Link from "next/link";
import {useRouter} from "next/navigation";
import {useRef,useState} from "react";
import {useStoreAddressesQuery,useStoreCartQuery,useStoreCartRemoveMutation,useStoreCartSetMutation,useStoreCheckoutItemsQuery,useStoreCreateMutation,useStoreQuoteMutation,type Invoice} from "./api";
import {OutOfStockRefund, WhatsAppSupport} from "./support";
import {AddressForm,InvoiceView} from "./account";
import {card,errorText,money,Pager,Picture,primary,secondary,State} from "./ui";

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
 const artistGroups = new Map<string, typeof rows>();
 for (const row of rows) {
  const group = artistGroups.get(row.artist_name);
  if (group) group.push(row);
  else artistGroups.set(row.artist_name, [row]);
 }
 const basket=useStoreCheckoutItemsQuery();
 const items=basket.currentData??[];
 const serialized=JSON.stringify(items);
 const invalidRows=rows.some(row=>row.quantity>row.available);
 const selectedAddress=address??addresses.currentData?.results.find(a=>a.is_default)?.id;
 return <><ol className="store-steps" aria-label="مراحل سفارش">
  <li aria-current={checkout?undefined:"step"}><span><ShoppingBag size={19} aria-hidden/></span>سبد خرید</li>
  <li aria-current={checkout?"step":undefined}><span><MapPin size={19} aria-hidden/></span>نشانی ارسال</li>
  <li><span><CreditCard size={19} aria-hidden/></span>پرداخت</li>
 </ol><h1 className="store-page-title mb-5">{checkout?"تکمیل سفارش":"سبد خرید"}</h1>
 <State loading={list.isFetching} error={list.isError} retry={list.refetch} empty={!rows.length}>
 <div className="store-checkout">
 <section className="grid min-w-0 content-start gap-3">
 {checkout&&<><div className={card+" store-checkout-addresses"}>
  <h2 className="store-section-label mb-3"><MapPin size={20} aria-hidden/> نشانی ارسال</h2>
  <State loading={addresses.isFetching} error={addresses.isError} retry={addresses.refetch} empty={!addresses.currentData?.results.length}>
   <div className="grid gap-2">{addresses.currentData?.results.map(a=><label key={a.id} className="store-address-option">
    <input type="radio" name="shipping-address" checked={selectedAddress===a.id} onChange={()=>setAddress(a.id)}/>
    <span><strong>{a.details.recipient}</strong><br/>{a.details.city}، {a.details.street}، پلاک {a.details.number}</span>
   </label>)}</div>
   <Pager page={addressPage} next={!!addresses.currentData?.next} previous={!!addresses.currentData?.previous} set={setAddressPage}/>
  </State>
 </div>
 {addresses.currentData?.results.length
  ? <details className="store-artist-filters"><summary>افزودن نشانی جدید</summary><AddressForm onSaved={a=>setAddress(a.id)}/></details>
  : <AddressForm onSaved={a=>setAddress(a.id)}/>}
 </>}
 {[...artistGroups.entries()].map(([artist, group])=><section className="store-cart-group" key={artist}>
  <h2><ShoppingBag size={18} aria-hidden/> {artist||"محصولات فروشگاه"}</h2>
  {group.map(row=><article className="store-cart-item" key={row.variant}>
   <div className="flex min-w-0 items-center gap-3"><div className="store-cart-image"><Picture src={row.image} alt={row.title}/></div><div className="min-w-0"><Link className="break-words font-bold" href={`/product/${row.slug}-${row.product}/`}>{row.title}</Link><p className="text-sm text-neutral-600">{row.artist_name} · {row.sku}</p><strong className="store-price">{money(row.selling_price)}</strong></div></div>
   <div className="store-cart-controls"><label>تعداد <select className="store-quantity" value={row.quantity} disabled={changing.isLoading||creating.isLoading||row.available===0} onChange={e=>void change({variant:row.variant,quantity:Number(e.target.value)}).unwrap().catch(e=>setMessage(errorText(e)))}>
    {Array.from({length:Math.min(100,Math.max(row.quantity,row.available))},(_,i)=><option key={i} value={i+1} disabled={i+1>row.available}>{(i+1).toLocaleString("fa-IR")}</option>)}
   </select></label><button className={secondary+" text-red-700"} disabled={removing.isLoading} onClick={()=>void remove(row.variant).unwrap().then(()=>{if(rows.length===1&&page>1)setPage(page-1);}).catch(e=>setMessage(errorText(e)))}><Trash2 size={16} aria-hidden/> حذف</button></div>
   {row.quantity>row.available&&<p className="w-full text-sm text-red-800" role="status">{row.available?"تعداد را مطابق موجودی کم کنید.":"این محصول در حال حاضر قابل خرید نیست. آن را از سبد حذف کنید."}</p>}
 </article>)}
 </section>)}
 <Pager page={page} next={!!list.currentData?.next} previous={!!list.currentData?.previous} set={setPage}/>

 </section>
 <aside className={card+" store-summary store-checkout-summary"}>
  <h2 className="store-section-label"><ReceiptText size={20} aria-hidden/> خلاصهٔ سبد خرید</h2>
  <p className="text-sm text-neutral-600">فاکتور، مبلغ نهایی و هزینهٔ ارسال را پیش از پرداخت نشان می‌دهد.</p>
  <button className={secondary+" w-full"} disabled={quoting.isLoading||basket.isFetching||basket.isError||!items.length||invalidRows} onClick={async()=>{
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
  <div className="text-sm text-neutral-600"><OutOfStockRefund/></div>
  <WhatsAppSupport/>
  {checkout&&!selectedAddress&&<p className="text-sm text-neutral-600">برای ادامه، نشانی ارسال را انتخاب کنید.</p>}
 </aside></div>
 </State><p role="status" className="mt-3">{message}</p></>;
}
