"use client";
import Link from "next/link";
import {useRef,useState} from "react";
import {api} from "../lib/api";
import {display,fa,states} from "../lib/resources";
import {Alert,Loading,useData} from "./data";
import EntityField from "./EntityField";

type Row={
  reference:string;artist:string;image:string|null;amount:string;state:string;created_at:string;
  destination:{holder:string;last_four:string};iban?:string;note:string;bank_reference?:string;paid_at?:string;
  has_receipt:boolean;balance?:Record<string,string>;history:{event:string;date:string;note:string}[];
};
type Page={count:number;next:string|null;previous:string|null;results:Row[]};
type Stats={total:number;states:{state:string;count:number}[];awaiting_payment:string;paid:string};
const statusRoutes={pending:"PENDING",approved:"APPROVED",paid:"PAID",rejected:"REJECTED"};
const payoutPath="artist-payouts";

function Detail({reference}:{reference:string}) {
  const [version,setVersion]=useState(0);
  const [error,setError]=useState("");
  const [message,setMessage]=useState("");
  const [busy,setBusy]=useState(false);
  const lock=useRef(false);
  const path=payoutPath+"/"+reference;
  const {data,error:loadError}=useData<Row>(path,version);
  const [operation,setOperation]=useState("");
  if(!data)return loadError?<Alert message={loadError}/>:<Loading/>;
  const options = [...(data.state==="PENDING"?[["approve","تأیید برای پرداخت دستی"]]:[]),
    ...(["PENDING","APPROVED"].includes(data.state)?[["reject","رد درخواست"]]:[]),
    ...(data.state==="APPROVED"?[["pay","ثبت واریز انجام‌شده"]]:[]),["note","یادداشت داخلی"]];
  return <div className="grid gap-4">
    <section className="panel grid gap-3 md:grid-cols-2">
      <h1 className="text-xl font-bold md:col-span-2">{data.artist}</h1>
      <p className="break-all">کد پیگیری <bdi>{data.reference}</bdi></p>
      <p>مبلغ {display(data.amount,"amount")} · {states[data.state]}</p>
      <p>صاحب حساب {data.destination.holder}</p>
      <p className="break-all">شبا <bdi>{data.iban}</bdi></p>
      <p>ثبت {display(data.created_at)}</p>
      <p>توضیح هنرمند {data.note||"—"}</p>
      {data.bank_reference&&<p>شمارهٔ بانکی <bdi>{data.bank_reference}</bdi> · {display(data.paid_at)}</p>}
      {data.has_receipt&&<a className="action justify-self-start" href={"/api/admin/"+path+"/receipt"}>دریافت رسید</a>}
      {data.balance&&<p>ماندهٔ قابل برداشت {display(data.balance.available,"amount")} · رزروشده {display(data.balance.reserved,"amount")}</p>}
    </section>
    <form className="panel grid gap-3" onSubmit={async event=>{
      event.preventDefault();
      if(!operation||lock.current)return;
      const payload=new FormData(event.currentTarget);
      if(!((payload.get("receipt") as File|null)?.size))payload.delete("receipt");
      if(operation==="pay")payload.set("paid_at",new Date(String(payload.get("paid_at"))).toISOString());
      lock.current=true;setBusy(true);setError("");setMessage("");
      try {await api(path,"POST",payload);setOperation("");setVersion(version+1);setMessage("عملیات ثبت شد.");}
      catch(cause){setError((cause as Error).message);}finally{setBusy(false);lock.current=false;}
    }}>
      <label>اقدام<select name="operation" className="control" value={operation} onChange={event=>setOperation(event.target.value)} required>
        <option value="">انتخاب کنید</option>{options.map(([value,label])=><option key={value} value={value}>{label}</option>)}
      </select></label>
      {operation&&<label>توضیحات<textarea name="note" maxLength={500} required={["reject","note"].includes(operation)} className="control"/></label>}
      {operation==="pay"&&<>
        <p>پس از انتقال واقعی وجه، اطلاعات واریز را ثبت کنید. این فرم وجهی منتقل نمی‌کند.</p>
        <label>مبلغ واریزشده، تومان<input name="amount" type="number" step="1" min="1" required defaultValue={data.amount} className="control"/></label>
        <label>تاریخ و زمان واریز<input name="paid_at" type="datetime-local" required className="control"/></label>
        <label>شمارهٔ پیگیری بانکی<input name="bank_reference" required maxLength={100} className="control" dir="ltr"/></label>
        <label>تصویر رسید، اختیاری<input name="receipt" type="file" accept="image/png,image/jpeg,image/webp" className="control"/></label>
      </>}
      <button className="action primary justify-self-start" disabled={busy||!operation}>ثبت اقدام</button>
    </form>
    {error&&<Alert message={error}/>}{message&&<p role="status">{message}</p>}
    <section className="panel grid gap-2"><h2 className="font-bold">تاریخچهٔ اقدام‌ها</h2>
      {data.history.map(({event,date,note},index)=><p key={index}>{states[event]??(event==="INTERNAL"?"یادداشت داخلی":event)} · {display(date)} {note&&" · "+note}</p>)}
    </section>
  </div>;
}

function Listing({initialState}:{initialState:string}) {
  const [filter,setFilter]=useState({state:initialState,q:"",artist:"",after:"",before:"",minimum:"",maximum:"",sort:""});
  const [page,setPage]=useState(1);
  const stats=useData<Stats>(payoutPath+"/stats");
  const query=new URLSearchParams({page:String(page)});
  for(const [key,value] of Object.entries(filter))if(value)query.set(key,value);
  const rows=useData<Page>(payoutPath+"?"+query);
  function change(name:keyof typeof filter,value:string){setFilter(current=>({...current,[name]:value}));setPage(1);}
  return <div className="grid gap-4">
    {stats.data?<div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
      {[["کل درخواست‌ها",fa.format(stats.data.total)],...["PENDING","APPROVED","PAID","REJECTED"].map(s=>[states[s],fa.format(stats.data!.states.find(item=>item.state===s)?.count??0)]),
        ["مبلغ تأییدشده و پرداخت‌نشده",display(stats.data.awaiting_payment,"amount")],["مجموع پرداخت",display(stats.data.paid,"amount")]]
        .map(([label,value])=><article className="panel" key={label}><p>{label}</p><strong>{value}</strong></article>)}
    </div>:stats.error?<Alert message={stats.error}/>:<Loading/>}
    <nav className="flex flex-wrap gap-3"><Link href="/artist-payouts">همه</Link>
      {Object.entries(statusRoutes).map(([route,status])=><Link key={route} href={"/artist-payouts/"+route}>{states[status]}</Link>)}</nav>
    <section className="panel grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
      <label>نام هنرمند یا کد پیگیری<input className="control" value={filter.q} onChange={event=>change("q",event.target.value)}/></label>
      <EntityField kind="artists" label="هنرمند" value={filter.artist} onChange={value=>change("artist",value)}/>
      <label>وضعیت<select className="control" value={filter.state} onChange={event=>change("state",event.target.value)}>
        <option value="">همه</option>{[...Object.values(statusRoutes),"CANCELLED"].map(value=><option key={value} value={value}>{states[value]}</option>)}
      </select></label>
      <label>از تاریخ<input className="control" type="date" value={filter.after} onChange={event=>change("after",event.target.value)}/></label>
      <label>تا تاریخ<input className="control" type="date" value={filter.before} onChange={event=>change("before",event.target.value)}/></label>
      {[["minimum","حداقل مبلغ"],["maximum","حداکثر مبلغ"]].map(([key,label])=><label key={key}>{label}<input className="control" type="number" min="1" step="1"
        value={filter[key as "minimum"|"maximum"]} onChange={event=>change(key as "minimum"|"maximum",event.target.value)}/></label>)}
      <label>ترتیب<select className="control" value={filter.sort} onChange={event=>change("sort",event.target.value)}>
        <option value="">جدیدترین</option><option value="old">قدیمی‌ترین</option><option value="highest">بیشترین مبلغ</option><option value="lowest">کمترین مبلغ</option>
      </select></label>
    </section>
    {rows.error?<Alert message={rows.error}/>:!rows.data?<Loading/>:!rows.data.results.length?<p>درخواستی پیدا نشد.</p>:<>
      <div className="overflow-x-auto panel"><table className="w-full min-w-[56rem] text-right text-sm">
        <thead><tr>{["کد پیگیری","هنرمند","مبلغ","چهار رقم آخر شبا","صاحب حساب","تاریخ","وضعیت","عملیات"].map(value=><th key={value} className="p-2">{value}</th>)}</tr></thead>
        <tbody>{rows.data.results.map(row=><tr key={row.reference} className="border-t border-white/10">
          <td className="p-2"><bdi title={row.reference}>{row.reference.slice(0,8)}</bdi></td>
          <td className="p-2"><span className="flex items-center gap-2">{row.image&&<img src={row.image} alt="" className="size-8 rounded-full object-cover"/>}{row.artist}</span></td>
          <td className="p-2">{display(row.amount,"amount")}</td><td className="p-2" dir="ltr">{row.destination.last_four}</td>
          <td className="p-2">{row.destination.holder}</td><td className="p-2">{display(row.created_at)}</td><td className="p-2">{states[row.state]}</td>
          <td className="p-2"><Link href={"/artist-payouts/"+row.reference}>جزئیات</Link></td>
        </tr>)}</tbody>
      </table></div>
      <div className="flex gap-2"><button className="action" disabled={!rows.data.previous} onClick={()=>setPage(page-1)}>قبلی</button>
        <button className="action" disabled={!rows.data.next} onClick={()=>setPage(page+1)}>بعدی</button></div>
    </>}
  </div>;
}

export default function Payouts({id}:{id?:string}){
  return id&&!(id in statusRoutes)?<Detail reference={id}/>:<Listing initialState={statusRoutes[id as keyof typeof statusRoutes]??""}/>;
}
