"use client";
import Link from "next/link";
import {redirect,usePathname} from "next/navigation";
import {ChevronLeft, ClipboardList, MapPin, Pencil, Trash2, UserRound, Wallet} from "lucide-react";
import {useState} from "react";
import {apiSlice} from "@/redux/services/apiSlice";
import {useDispatch} from "react-redux";
import {useProfileQuery,useUpdateProfileMutation,useLogoutMutation,usePasswordMutation} from "./session";
import {type Address,useStoreAddressesQuery,useStoreAddressActionMutation,useStoreAddressSaveMutation,useStoreBalanceQuery,useStoreLedgerQuery,useStoreOrderQuery,useStoreOrdersQuery,useStoreTrackingQuery,useStoreInvoiceQuery,useStorePayMutation,useStoreProvidersQuery} from "./api";
import {digits,FormInput,mobile,passwordRules,useValidatedForm,type Rules} from "./forms";
import {ZibalButtons} from "./payment";
import {card,control,date,errorText,label,money,Pager,primary,secondary,SignIn,State} from "./ui";

function AccountLayout({children}:{children:React.ReactNode}) {
 const path = usePathname().replace(/\/$/, "");
 const links = [
  ["","پروفایل",UserRound],
  ["/addresses","آدرس‌ها",MapPin],
  ["/orders","سفارش‌ها",ClipboardList],
  ["/transactions","تراکنش‌ها",Wallet],
 ] as const;
 return <div className="store-account-layout">
  <nav className="store-account-nav" aria-label="حساب کاربری">
   <strong className="store-account-nav-title">حساب کاربری من</strong>
   {links.map(([suffix,title,Icon])=>{
    const href = "/account"+suffix;
    const active = path===href || (suffix!=="" && path.startsWith(href+"/"));
    return <Link key={href} href={href+"/"} aria-current={active?"location":undefined}><Icon size={19} aria-hidden/>{title}<ChevronLeft className="store-account-chevron" size={16} aria-hidden/></Link>;
   })}
  </nav>
  <div className="store-account-content">{children}</div>
 </div>;
}

const profileRules:Rules={first_name:{required:true,max:120},last_name:{required:true,max:120}};

function ProfileForm({firstName,lastName}:{firstName:string;lastName:string}){
 const [update,mutation]=useUpdateProfileMutation();
 const [status,setStatus]=useState("");
 const form=useValidatedForm();
 return <form className="mb-6 grid gap-3 border-b pb-5 sm:grid-cols-2" noValidate aria-busy={mutation.isLoading}
  onChange={form.onChange} onSubmit={event=>{
   setStatus("");
   void form.submit(event,profileRules,async values=>{
    await update({first_name:values.first_name,last_name:values.last_name}).unwrap();
    setStatus("اطلاعات پروفایل ذخیره شد.");
   },setStatus);
  }}>
  <FormInput label="نام" name="first_name" defaultValue={firstName} autoComplete="given-name" maxLength={120} error={form.errors.first_name} required/>
  <FormInput label="نام خانوادگی" name="last_name" defaultValue={lastName} autoComplete="family-name" maxLength={120} error={form.errors.last_name} required/>
  <button className={primary} disabled={mutation.isLoading}>{mutation.isLoading?"در حال ذخیره…":"ذخیرهٔ مشخصات"}</button>
  <p role="status" className="text-sm">{status}</p>
 </form>;
}

export function Account(){
 const profile=useProfileQuery();
 const [logout]=useLogoutMutation(),[password,changing]=usePasswordMutation();
 const [status,setStatus]=useState("");
 const dispatch=useDispatch();
 const form=useValidatedForm();
 const busy=changing.isLoading;
 if(profile.isLoading)return <State loading error={false}>{null}</State>;
 if(!profile.data){
  if(profile.error&&"status" in profile.error&&profile.error.status===401) redirect("/account/login/");
  return <State loading={false} error retry={profile.refetch}>{null}</State>;
 }
 return <AccountLayout><div className={card+" store-profile"}>
 <h1 className="store-page-title mb-5">حساب کاربری</h1>
 <div className="store-profile-identity"><UserRound size={25} aria-hidden/><strong>{profile.data.first_name} {profile.data.last_name}</strong><p dir="ltr" className="text-right">{profile.data.email}</p></div>
  <ProfileForm firstName={profile.data.first_name} lastName={profile.data.last_name}/>
  <form noValidate aria-busy={busy} className="grid gap-3" onChange={form.onChange} onSubmit={event=>{
   const element=event.currentTarget;
   setStatus("");
   void form.submit(event,passwordRules,async body=>{
    await password(body).unwrap();element.reset();setStatus("رمز عبور تغییر کرد.");
   },setStatus);
  }}>
   <h2 className="font-bold">تغییر رمز عبور</h2>
   {([["current_password","رمز فعلی"],["new_password","رمز جدید"],["confirm_password","تکرار رمز جدید"]] as const).map(([key,title])=>
    <FormInput key={key} label={title} name={key} error={form.errors[key]} autoComplete={key==="current_password"?"current-password":"new-password"} type="password" maxLength={128} required/>)}
   <button className={primary} disabled={busy}>{busy?"در حال ذخیره…":"ثبت رمز جدید"}</button>
  </form>
  <button className="mt-4 underline" onClick={async()=>{try{await logout().unwrap();dispatch(apiSlice.util.resetApiState());form.clear();setStatus("");}catch(error){setStatus(errorText(error));}}}>خروج از حساب</button>
 <p role="status" className="mt-3">{status}</p>
 </div></AccountLayout>;
}

const addressFields = [
 ["recipient","نام گیرنده",true,150],["phone","شماره موبایل",true,40],["alternate_phone","شماره جایگزین",false,40],
 ["province","استان",true,80],["city","شهر",true,80],["district","منطقه",false,80],["neighborhood","محله",false,80],
 ["postal_code","کد پستی ۱۰ رقمی",true,10],["street","خیابان",true,160],["alley","کوچه",false,120],
 ["number","پلاک",true,20],["unit","واحد",false,20],["floor","طبقه",false,20],["address","نشانی تکمیلی",false,500],
 ["landmark","نشانه",false,200],["delivery_notes","توضیحات تحویل",false,300],
] as const;
const addressRules:Rules=Object.fromEntries(addressFields.map(([name,,required,max])=>[name,{required,max}]));
addressRules.phone={...addressRules.phone,test:value=>/^(?:0|\+98|0098)9[0-9]{9}$/.test(mobile(value)),invalid:"شماره موبایل ایران را وارد کنید."};
addressRules.alternate_phone={...addressRules.alternate_phone,test:value=>/^(?:0|\+98)[0-9]{10}$/.test(mobile(value)),invalid:"شماره تماس ایران را وارد کنید."};
addressRules.postal_code={...addressRules.postal_code,test:value=>/^\d{10}$/.test(digits(value)),invalid:"کد پستی باید ۱۰ رقم باشد."};

export function AddressForm({existing,onSaved}:{existing?:Address;onSaved?:(value:Address)=>void}){
 const [save,mutation]=useStoreAddressSaveMutation();
 const [status,setStatus]=useState("");
 const form=useValidatedForm();
 return <form className={card+" store-address-form"} noValidate aria-busy={mutation.isLoading} onChange={form.onChange} onSubmit={event=>{
  const element=event.currentTarget;
  setStatus("");
  void form.submit(event,addressRules,async details=>{
   details.phone=mobile(details.phone);details.alternate_phone=mobile(details.alternate_phone);
   details.postal_code=digits(details.postal_code);
   const result=await save({id:existing?.id,details}).unwrap();
   setStatus("آدرس ذخیره شد.");
   if(!existing) element.reset();
   onSaved?.(result);
  },setStatus);
 }}>
 <h2 className="store-section-label sm:col-span-2"><MapPin size={20} aria-hidden/>{existing?"ویرایش آدرس":"آدرس جدید"}</h2>
 <label>کشور<select name="country" className={control}><option value="IR">ایران</option></select></label>
 {addressFields.map(([name,title,required,max])=><FormInput key={name} label={title} name={name} error={form.errors[name]}
  required={required} maxLength={max} defaultValue={existing?.details[name]}
  inputMode={name.includes("phone")?"tel":name==="postal_code"?"numeric":undefined}
  dir={name.includes("phone")||name==="postal_code"?"ltr":undefined}/>)}
 <button className={primary} disabled={mutation.isLoading}>{mutation.isLoading?"در حال ذخیره…":"ذخیرهٔ آدرس"}</button>
 <p role="status" className="text-sm sm:col-span-2">{status}</p>
 </form>;
}
export function Addresses(){
 const [page,setPage]=useState(1),[edit,setEdit]=useState<Address>(),[message,setMessage]=useState("");
 const list=useStoreAddressesQuery(page);
 const [action,mutation]=useStoreAddressActionMutation();
 return <AccountLayout><div className="store-account-page-heading"><h1 className="store-page-title">آدرس‌های من</h1><a className={primary} href="#address-form" onClick={()=>setEdit(undefined)}>افزودن آدرس</a></div>
 <State loading={list.isLoading} error={list.isError} retry={list.refetch} empty={!list.data?.results.length}>
 <div className="store-address-grid">{list.data?.results.map(a=><article className={card+" store-address-card"} key={a.id}>
  <div className="store-section-label"><MapPin size={20} aria-hidden/><strong>{a.details.recipient}</strong>{a.is_default&&<span className="store-status">پیش‌فرض</span>}</div>
  <p>{a.details.city}، {a.details.street}، پلاک {a.details.number}</p>
  <div className="mt-3 flex flex-wrap gap-3"><button className={secondary} onClick={()=>{setEdit(a);document.getElementById("address-form")?.scrollIntoView();}}><Pencil size={15} aria-hidden/>ویرایش</button>
  {!a.is_default&&<button className={secondary} disabled={mutation.isLoading} onClick={()=>void action({id:a.id}).unwrap().catch(e=>setMessage(errorText(e)))}>پیش‌فرض شود</button>}
  <button className={secondary+" text-red-700"} disabled={mutation.isLoading} onClick={()=>{if(window.confirm("این آدرس حذف شود؟"))void action({id:a.id,remove:true}).unwrap().then(()=>setEdit(undefined)).catch(e=>setMessage(errorText(e)));}}><Trash2 size={15} aria-hidden/>حذف</button></div>
 </article>)}</div>
 <Pager page={page} previous={!!list.data?.previous} next={!!list.data?.next} set={setPage}/>
 </State>
 <p role="status">{message}</p>
 <section id="address-form"><AddressForm key={edit?.id??"new"} existing={edit} onSaved={()=>setEdit(undefined)}/></section>
 {edit&&<button className="mt-3 underline" onClick={()=>setEdit(undefined)}>لغو ویرایش</button>}
 </AccountLayout>;
}

export function Orders(){
 const [page,setPage]=useState(1),orders=useStoreOrdersQuery(page);
 return <AccountLayout><h1 className="store-page-title mb-5">سفارش‌های من</h1><State loading={orders.isLoading} error={orders.isError} retry={orders.refetch} empty={!orders.data?.results.length}>
 <div className="grid gap-3">{orders.data?.results.map(order=><article key={order.id} className={card+" store-order-card"}>
 <div className="flex flex-wrap justify-between gap-2"><strong className="store-status">{label[order.state]??order.state}</strong><span>{date(order.created_at)}</span></div>
 <p className="break-all font-mono text-xs">{order.id}</p><p>{order.shipments.flatMap(s=>s.lines).map(l=>l.product_title).join("، ")}</p>
 <div className="store-order-bottom"><strong className="store-price">{money(order.total)}</strong><Link className={secondary} href={`/account/orders/${order.id}/`}>جزئیات و پیگیری <ChevronLeft size={16} aria-hidden/></Link></div>
 </article>)}</div><Pager page={page} previous={!!orders.data?.previous} next={!!orders.data?.next} set={setPage}/>
 </State></AccountLayout>;
}

export function InvoiceView({invoice}:{invoice:Record<string,string>}){
 const fields=[["original_subtotal","مجموع قیمت اصلی"],["product_discount","تخفیف محصول"],["product_subtotal","قیمت پس از تخفیف"],["tax","مالیات"],["shipping","ارسال"],["packaging","بسته‌بندی"],["service_fee","کارمزد"],["refund_total","بازپرداخت"],["total","مبلغ نهایی"]];
 return <dl className="store-invoice">{fields.filter(([key])=>invoice[key]!==undefined).map(([key,title])=><div className={"flex justify-between gap-2 py-1 "+(key==="total"?"store-invoice-total border-t font-black":"")} key={key}><dt>{title}{key==="tax"&&invoice.tax_rate?` (${Number(invoice.tax_rate).toLocaleString("fa-IR")}٪)`:""}</dt><dd>{money(invoice[key])}</dd></div>)}</dl>;
}
export function OrderDetail({id}:{id:string}){
 const [page,setPage]=useState(1),[status,setStatus]=useState("");
 const order=useStoreOrderQuery(id),invoice=useStoreInvoiceQuery(id),tracking=useStoreTrackingQuery({id,page});
 const methods=useStoreProvidersQuery();
 const [pay,mutation]=useStorePayMutation();
 return <AccountLayout><State loading={order.isLoading} error={order.isError} retry={order.refetch}>
 {order.data&&<div className="store-order-detail">
  <div className="grid gap-4"><section className={card}><h1 className="text-xl font-black">سفارش {label[order.data.state]??order.data.state}</h1><p className="break-all text-xs">{order.data.id}</p>
  <p>{Object.values(order.data.address).filter(Boolean).join("، ")}</p>
  {order.data.payment_reference&&<p>شماره پیگیری پرداخت: <bdi>{order.data.payment_reference}</bdi></p>}</section>
  {order.data.shipments.map(s=><section key={s.id} className={card}><h2 className="font-bold">{label[s.state]??s.state}</h2><p>{s.method}</p>
  {s.tracking&&<p>کد رهگیری: <bdi>{s.tracking}</bdi></p>}{s.shipping_details.estimated_delivery&&<p>تحویل تخمینی: {date(s.shipping_details.estimated_delivery)}</p>}
  <ul>{s.lines.map(l=><li key={l.id}>{l.product_title} × {l.quantity}</li>)}</ul></section>)}
  <section className={card}><h2 className="mb-3 font-black">روند سفارش</h2><State loading={tracking.isLoading} error={tracking.isError} retry={tracking.refetch} empty={!tracking.data?.results.length}>
  <ol className="grid gap-4 border-s-2 border-green-600 ps-4">{tracking.data?.results.map((s,index)=><li key={s.created_at+index}><strong>{label[s.current]??s.current}</strong><p className="text-sm text-neutral-600">{date(s.created_at)} {s.tracking&&<bdi>{s.tracking}</bdi>}</p></li>)}</ol>
  <Pager page={page} previous={!!tracking.data?.previous} next={!!tracking.data?.next} set={setPage}/></State></section></div>
  <aside className={card+" store-summary"}><h2 className="mb-3 font-black">فاکتور</h2><State loading={invoice.isLoading} error={invoice.isError} retry={invoice.refetch}>{invoice.data&&<InvoiceView invoice={invoice.data}/>}</State>
  {order.data.state==="RESERVED"&&!order.data.payment&&methods.data?.WALLET==="ACTIVE"&&<button className={primary+" mt-4 w-full"} disabled={mutation.isLoading} onClick={async()=>{try{await pay(id).unwrap();void tracking.refetch();setStatus("پرداخت کیف پول ثبت شد.");}catch(e){setStatus(errorText(e));}}}>پرداخت از کیف پول</button>}
  <ZibalButtons id={id} canStart={!mutation.isLoading&&methods.data?.DIRECT_BANK_GATEWAY==="ACTIVE"
   &&((order.data.state==="FAILED"&&order.data.payment_status==="FAILED")
   ||(order.data.state==="RESERVED"&&(
     ((!order.data.payment)&&Date.parse(order.data.expires_at)>Date.now())
     ||(order.data.payment_status==="PROCESSING"&&Date.parse(order.data.expires_at)>Date.now())
     ||order.data.payment_status==="FAILED")))}
   processing={order.data.payment_status==="PROCESSING"} onVerified={()=>void tracking.refetch()}/>
  {methods.isError&&<p role="alert">روش‌های پرداخت بارگیری نشد. <button className="underline" onClick={methods.refetch}>تلاش دوباره</button></p>}
  <p role="status">{status}</p></aside>
 </div>}</State></AccountLayout>;
}

export function Transactions(){
 const [page,setPage]=useState(1),balance=useStoreBalanceQuery(),ledger=useStoreLedgerQuery(page);
 return <AccountLayout><h1 className="store-page-title mb-5">تراکنش‌های کیف پول</h1>
 {balance.data&&<p className={card+" mb-4 font-bold"}>موجودی: {money(balance.data.balance)}</p>}
 <State loading={ledger.isLoading} error={ledger.isError} retry={ledger.refetch} empty={!ledger.data?.results.length}>
 <div className="grid gap-3">{ledger.data?.results.map(row=><article key={row.id} className={card}><p>{row.transaction_type} · {money(row.amount)}</p><p>{date(row.created_at)}</p><p className="break-all text-xs">{row.id}</p>
 {row.merchandise_order&&<Link className="underline" href={`/account/orders/${row.merchandise_order}/`}>سفارش مرتبط</Link>}</article>)}</div>
 <Pager page={page} previous={!!ledger.data?.previous} next={!!ledger.data?.next} set={setPage}/></State></AccountLayout>;
}

export function Protected({children}:{children:React.ReactNode}){
 const session=useProfileQuery();
 return session.isLoading?<State loading error={false}>{null}</State>:session.data?children:
 session.error&&"status" in session.error&&session.error.status===401?<SignIn base=""/>:
 <State loading={false} error retry={session.refetch}>{null}</State>;
}
