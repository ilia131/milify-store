"use client";
import Link from "next/link";
import {useState,type FormEvent} from "react";
import {apiSlice} from "@/redux/services/apiSlice";
import {useDispatch} from "react-redux";
import {useProfileQuery,useLoginMutation,useLogoutMutation,useRegisterMutation,usePasswordMutation} from "./session";
import {type Address,useStoreAddressesQuery,useStoreAddressActionMutation,useStoreAddressSaveMutation,useStoreBalanceQuery,useStoreLedgerQuery,useStoreOrderQuery,useStoreOrdersQuery,useStoreTrackingQuery,useStoreInvoiceQuery,useStorePayMutation,useStoreProvidersQuery} from "./api";
import {card,control,date,errorText,label,money,Pager,primary,SignIn,State} from "./ui";

export function AccountNav() {
 return <nav className="mb-6 flex flex-wrap gap-4 rounded-xl border bg-white p-4">
 {([["","پروفایل"],["addresses","آدرس‌ها"],["orders","سفارش‌ها"],["transactions","تراکنش‌ها"]] as const).map(([path,title])=><Link key={path} href={path?"/account/"+path+"/":"/account/"} className="hover:underline">{title}</Link>)}
 </nav>;
}

export function Account(){
 const profile=useProfileQuery();
 const [login,logging]=useLoginMutation(),[register,registering]=useRegisterMutation(),[logout]=useLogoutMutation(),[password,changing]=usePasswordMutation();
 const [mode,setMode]=useState(false),[status,setStatus]=useState("");
 const dispatch=useDispatch();
 async function submit(e:FormEvent<HTMLFormElement>) {
  e.preventDefault(); const body=Object.fromEntries(new FormData(e.currentTarget)) as Record<string,string>;
  try {
    if(mode){await register(body).unwrap();setMode(false);setStatus("حساب ایجاد شد. اکنون وارد شوید.");}
    else{await login({email:body.email,password:body.password}).unwrap();setStatus("");}
  } catch(error){setStatus(errorText(error));}
 }
 if(profile.isLoading)return <State loading error={false}>{null}</State>;
 return <><AccountNav/><div className={card+" mx-auto max-w-xl"}>
 <h1 className="mb-4 text-2xl font-black">{profile.data?"حساب کاربری":mode?"ثبت‌نام":"ورود به حساب"}</h1>
 {profile.data?<><div className="mb-4 grid gap-2"><strong>{profile.data.first_name} {profile.data.last_name}</strong><p dir="ltr" className="text-right">{profile.data.email}</p></div>
  <form className="grid gap-3" onSubmit={async e=>{e.preventDefault();const form=e.currentTarget;
    try{await password(Object.fromEntries(new FormData(form)) as Record<string,string>).unwrap();form.reset();setStatus("رمز عبور تغییر کرد.");}catch(error){setStatus(errorText(error));}}}>
   <h2 className="font-bold">تغییر رمز عبور</h2>
   {([["current_password","رمز فعلی"],["new_password","رمز جدید"],["confirm_password","تکرار رمز جدید"]] as const).map(([key,title])=><label key={key}>{title}<input className={control} name={key} type="password" required/></label>)}
   <button className={primary} disabled={changing.isLoading}>ثبت رمز جدید</button>
  </form>
  <button className="mt-4 underline" onClick={async()=>{try{await logout().unwrap();dispatch(apiSlice.util.resetApiState());setStatus("");}catch(error){setStatus(errorText(error));}}}>خروج از حساب</button>
 </>:<><form className="grid gap-3" onSubmit={submit}>
   {mode&&([["first_name","نام"],["last_name","نام خانوادگی"],["username","نام کاربری"]] as const).map(([key,title])=><label key={key}>{title}<input name={key} className={control} required/></label>)}
   <label>ایمیل<input className={control} name="email" dir="ltr" type="email" autoComplete="email" required/></label>
   <label>رمز عبور<input className={control} name="password" type="password" autoComplete={mode?"new-password":"current-password"} required/></label>
   {mode&&<label>تکرار رمز<input className={control} name="re_password" type="password" autoComplete="new-password" required/></label>}
   <button className={primary} disabled={logging.isLoading||registering.isLoading}>{mode?"ایجاد حساب":"ورود"}</button>
 </form><button className="mt-4 underline" onClick={()=>{setMode(!mode);setStatus("");}}>{mode?"ورود به حساب موجود":"ساخت حساب جدید"}</button></>}
 <p role="status" className="mt-3">{status}</p>
 </div></>;
}

const addressFields = [["recipient","نام گیرنده",true],["phone","شماره موبایل",true],["alternate_phone","شماره جایگزین",false],["province","استان",true],["city","شهر",true],["district","منطقه",false],["neighborhood","محله",false],["postal_code","کد پستی ۱۰ رقمی",true],["street","خیابان",true],["alley","کوچه",false],["number","پلاک",true],["unit","واحد",false],["floor","طبقه",false],["address","نشانی تکمیلی",false],["landmark","نشانه",false],["delivery_notes","توضیحات تحویل",false]] as const;
export function AddressForm({existing,onSaved}:{existing?:Address;onSaved?:(value:Address)=>void}){
 const [save,mutation]=useStoreAddressSaveMutation();
 const [status,setStatus]=useState("");
 return <form className={card+" grid gap-3 sm:grid-cols-2"} onSubmit={async e=>{
  e.preventDefault(); const form=e.currentTarget;
  try{const details=Object.fromEntries(new FormData(form)) as Record<string,string>;
   const result=await save({id:existing?.id,details}).unwrap();setStatus("آدرس ذخیره شد.");
   if(!existing)form.reset();onSaved?.(result);
  }catch(error){setStatus(errorText(error));}
 }}>
 <h2 className="font-black sm:col-span-2">{existing?"ویرایش آدرس":"آدرس جدید"}</h2>
 <label>کشور<select name="country" className={control}><option value="IR">ایران</option></select></label>
 {addressFields.map(([name,title,required])=><label key={name}>{title}<input name={name} className={control} required={required} defaultValue={existing?.details[name]}/></label>)}
 <button className={primary} disabled={mutation.isLoading}>ذخیرهٔ آدرس</button><p role="status">{status}</p>
 </form>;
}
export function Addresses(){
 const [page,setPage]=useState(1),[edit,setEdit]=useState<Address>(),[message,setMessage]=useState("");
 const list=useStoreAddressesQuery(page);
 const [action,mutation]=useStoreAddressActionMutation();
 return <><AccountNav/><h1 className="mb-4 text-2xl font-black">آدرس‌های من</h1>
 <State loading={list.isLoading} error={list.isError} retry={list.refetch} empty={!list.data?.results.length}>
 <div className="mb-5 grid gap-3 md:grid-cols-2">{list.data?.results.map(a=><article className={card} key={a.id}>
  <strong>{a.details.recipient} {a.is_default?"· پیش‌فرض":""}</strong><p>{a.details.city}، {a.details.street}، پلاک {a.details.number}</p>
  <div className="mt-3 flex flex-wrap gap-3"><button className="underline" onClick={()=>setEdit(a)}>ویرایش</button>
  {!a.is_default&&<button className="underline" disabled={mutation.isLoading} onClick={()=>void action({id:a.id}).unwrap().catch(e=>setMessage(errorText(e)))}>پیش‌فرض شود</button>}
  <button className="text-red-700" disabled={mutation.isLoading} onClick={()=>{if(window.confirm("این آدرس حذف شود؟"))void action({id:a.id,remove:true}).unwrap().then(()=>setEdit(undefined)).catch(e=>setMessage(errorText(e)));}}>حذف</button></div>
 </article>)}</div>
 <Pager page={page} previous={!!list.data?.previous} next={!!list.data?.next} set={setPage}/>
 </State>
 <p role="status">{message}</p>
 <AddressForm key={edit?.id??"new"} existing={edit} onSaved={()=>setEdit(undefined)}/>
 {edit&&<button className="mt-3 underline" onClick={()=>setEdit(undefined)}>لغو ویرایش</button>}
 </>;
}

export function Orders(){
 const [page,setPage]=useState(1),orders=useStoreOrdersQuery(page);
 return <><AccountNav/><h1 className="mb-4 text-2xl font-black">سفارش‌های من</h1><State loading={orders.isLoading} error={orders.isError} retry={orders.refetch} empty={!orders.data?.results.length}>
 <div className="grid gap-3">{orders.data?.results.map(order=><article key={order.id} className={card}>
 <div className="flex flex-wrap justify-between gap-2"><strong>{label[order.state]??order.state}</strong><span>{date(order.created_at)}</span></div>
 <p className="break-all font-mono text-xs">{order.id}</p><p>{order.shipments.flatMap(s=>s.lines).map(l=>l.product_title).join("، ")}</p>
 <p>{money(order.total)}</p><Link className="underline" href={`/account/orders/${order.id}/`}>جزئیات و پیگیری</Link>
 </article>)}</div><Pager page={page} previous={!!orders.data?.previous} next={!!orders.data?.next} set={setPage}/>
 </State></>;
}

export function InvoiceView({invoice}:{invoice:Record<string,string>}){
 const fields=[["original_subtotal","مجموع قیمت اصلی"],["product_discount","تخفیف محصول"],["product_subtotal","قیمت پس از تخفیف"],["tax","مالیات"],["shipping","ارسال"],["packaging","بسته‌بندی"],["service_fee","کارمزد"],["refund_total","بازپرداخت"],["total","مبلغ نهایی"]];
 return <dl className="grid gap-2">{fields.filter(([key])=>invoice[key]!==undefined).map(([key,title])=><div className={"flex justify-between gap-2 py-1 "+(key==="total"?"border-t font-black":"")} key={key}><dt>{title}{key==="tax"&&invoice.tax_rate?` (${Number(invoice.tax_rate).toLocaleString("fa-IR")}٪)`:""}</dt><dd>{money(invoice[key])}</dd></div>)}</dl>;
}
export function OrderDetail({id}:{id:string}){
 const [page,setPage]=useState(1),[status,setStatus]=useState("");
 const order=useStoreOrderQuery(id),invoice=useStoreInvoiceQuery(id),tracking=useStoreTrackingQuery({id,page});
 const methods=useStoreProvidersQuery();
 const [pay,mutation]=useStorePayMutation();
 return <><AccountNav/><State loading={order.isLoading} error={order.isError} retry={order.refetch}>
 {order.data&&<div className="grid gap-5 md:grid-cols-[minmax(0,1fr)_20rem]">
  <div className="grid gap-4"><section className={card}><h1 className="text-xl font-black">سفارش {label[order.data.state]??order.data.state}</h1><p className="break-all text-xs">{order.data.id}</p>
  <p>{Object.values(order.data.address).filter(Boolean).join("، ")}</p>
  {order.data.payment&&<p className="break-all">شناسه پرداخت: {order.data.payment}</p>}</section>
  {order.data.shipments.map(s=><section key={s.id} className={card}><h2 className="font-bold">{label[s.state]??s.state}</h2><p>{s.method}</p>
  {s.tracking&&<p>کد رهگیری: <bdi>{s.tracking}</bdi></p>}{s.shipping_details.estimated_delivery&&<p>تحویل تخمینی: {date(s.shipping_details.estimated_delivery)}</p>}
  <ul>{s.lines.map(l=><li key={l.id}>{l.product_title} × {l.quantity}</li>)}</ul></section>)}
  <section className={card}><h2 className="mb-3 font-black">روند سفارش</h2><State loading={tracking.isLoading} error={tracking.isError} retry={tracking.refetch} empty={!tracking.data?.results.length}>
  <ol className="grid gap-4 border-s-2 border-green-600 ps-4">{tracking.data?.results.map((s,index)=><li key={s.created_at+index}><strong>{label[s.current]??s.current}</strong><p className="text-sm text-neutral-600">{date(s.created_at)} {s.tracking&&<bdi>{s.tracking}</bdi>}</p></li>)}</ol>
  <Pager page={page} previous={!!tracking.data?.previous} next={!!tracking.data?.next} set={setPage}/></State></section></div>
  <aside className={card+" h-fit"}><h2 className="mb-3 font-black">فاکتور</h2><State loading={invoice.isLoading} error={invoice.isError} retry={invoice.refetch}>{invoice.data&&<InvoiceView invoice={invoice.data}/>}</State>
  {order.data.state==="RESERVED"&&methods.data?.WALLET==="ACTIVE"&&<button className={primary+" mt-4 w-full"} disabled={mutation.isLoading} onClick={async()=>{try{await pay(id).unwrap();void tracking.refetch();setStatus("پرداخت کیف پول ثبت شد.");}catch(e){setStatus(errorText(e));}}}>پرداخت از کیف پول</button>}
  <p role="status">{status}</p></aside>
 </div>}</State></>;
}

export function Transactions(){
 const [page,setPage]=useState(1),balance=useStoreBalanceQuery(),ledger=useStoreLedgerQuery(page);
 return <><AccountNav/><h1 className="mb-4 text-2xl font-black">تراکنش‌های کیف پول</h1>
 {balance.data&&<p className={card+" mb-4 font-bold"}>موجودی: {money(balance.data.balance)}</p>}
 <State loading={ledger.isLoading} error={ledger.isError} retry={ledger.refetch} empty={!ledger.data?.results.length}>
 <div className="grid gap-3">{ledger.data?.results.map(row=><article key={row.id} className={card}><p>{row.transaction_type} · {money(row.amount)}</p><p>{date(row.created_at)}</p><p className="break-all text-xs">{row.id}</p>
 {row.merchandise_order&&<Link className="underline" href={`/account/orders/${row.merchandise_order}/`}>سفارش مرتبط</Link>}</article>)}</div>
 <Pager page={page} previous={!!ledger.data?.previous} next={!!ledger.data?.next} set={setPage}/></State></>;
}

export function Protected({children}:{children:React.ReactNode}){
 const session=useProfileQuery();
 return session.isLoading?<State loading error={false}>{null}</State>:session.data?children:
 session.error&&"status" in session.error&&session.error.status===401?<SignIn base=""/>:
 <State loading={false} error retry={session.refetch}>{null}</State>;
}
