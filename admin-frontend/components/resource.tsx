"use client";
import Link from "next/link";
import {useState} from "react";
import {ExternalLink, Plus, Search} from "lucide-react";
import {api,type PageData,type RecordData} from "../lib/api";
import {display,fa,labels,sections,states} from "../lib/resources";
import {Alert,Loading,useData} from "./data";
import EntityField from "./EntityField";
import {Editor} from "./editor";

function rowKey(row:RecordData){return String(row.id??row.code)}
function Caption({column}:{column:string}){return <>{labels[column]??column}</>}

function Table({rows,columns,section}:{rows:RecordData[];columns:string[];section?:string}){
  if(!rows.length)return <p className="muted py-8 text-center">نتیجه‌ای پیدا نشد.</p>;
  return <div className="overflow-x-auto"><table>
    <thead><tr>{columns.map(column=><th key={column}><Caption column={column}/></th>)}{section&&<th>عملیات</th>}</tr></thead>
    <tbody>{rows.map((row,index)=><tr key={row.id!==undefined||row.code!==undefined?rowKey(row):index}>{columns.map(column=>
      <td key={column} className="max-w-56 truncate">{display(row[column],column)}</td>)}
      {section&&<td><Link className="action" href={`/${section}/${encodeURIComponent(rowKey(row))}`}>جزئیات<ExternalLink size={14}/></Link></td>}</tr>)}</tbody>
  </table></div>;
}

export function ResourceList({section,base="",filter={},notify}:{section:string;base?:string;filter?:Record<string,string>;notify:(text:string)=>void}){
  const config=sections[section];
  const [search,setSearch]=useState(filter.search??"");
  const [term,setTerm]=useState(filter.search??"");
  const [page,setPage]=useState(1);
  const [version,setVersion]=useState(0);
  const [create,setCreate]=useState(false);
  const [status,setStatus]=useState("");
  const [payment,setPayment]=useState("");
  const [after,setAfter]=useState("");
  const [before,setBefore]=useState("");
  const [ordering,setOrdering]=useState("");
  const [artist,setArtist]=useState(filter.artist??"");
  const [product,setProduct]=useState(filter.product??"");
  const params=new URLSearchParams({...filter,page:String(page),search:term});
  if(section==="orders"){
    if(artist)params.set("artist",artist);else params.delete("artist");
    if(product)params.set("product",product);else params.delete("product");
  }
  if(status)params.set("state",status);
  if(payment)params.set("payment",payment);
  if(after)params.set("after",after);
  if(before)params.set("before",before);
  if(ordering)params.set("ordering",ordering);
  const {data,error}=useData<PageData>(`${base||section}?${params}`,version);
  return <section className="panel min-w-0">
    <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
      <h2 className="text-lg font-bold">{config.title} {data&&<span className="muted text-sm">({fa.format(data.count)})</span>}</h2>
      {config.fields&&<button className="action primary" onClick={()=>setCreate(!create)} aria-expanded={create}><Plus size={16}/>{create?"بستن فرم":"افزودن"}</button>}
    </div>
    {create&&config.fields&&<div className="mb-5 border-b border-neutral-700 pb-5"><Editor path={section} fields={config.fields}
      prefill={{active:true,is_active:true,is_indexable:true,packaging_price:0,shipping_price:0,purchase_limit:10,position:0,...filter}}
      onSaved={()=>{setVersion(version+1);setCreate(false);notify("رکورد جدید ذخیره شد.")}}/></div>}
    <form className="mb-4 flex flex-wrap gap-2" onSubmit={event=>{event.preventDefault();setPage(1);setTerm(search.trim())}}>
      <input className="control max-w-xs" aria-label="جست‌وجوی فهرست" placeholder="جست‌وجو در فهرست" maxLength={120} value={search} onChange={event=>setSearch(event.target.value)}/>
      <button className="action" type="submit"><Search size={16}/>جست‌وجو</button>
      {["orders","products"].includes(section)&&<select aria-label="فیلتر وضعیت" className="control max-w-44" value={status} onChange={event=>{setStatus(event.target.value);setPage(1)}}>
        <option value="">همه وضعیت‌ها</option>
        {(section==="orders"?["RESERVED","PAID","FAILED","CANCELLED","REFUNDED"]:["DRAFT","APPROVED","REJECTED"]).map(state=><option key={state} value={state}>{states[state]}</option>)}
      </select>}
      {section==="orders"&&<>
        <EntityField kind="artists" label="هنرمند سفارش" value={artist} onChange={value=>{setArtist(value);setPage(1);}}/>
        <EntityField kind="products" label="محصول سفارش" value={product} onChange={value=>{setProduct(value);setPage(1);}}/>
        <select aria-label="فیلتر پرداخت" className="control max-w-40" value={payment} onChange={event=>{setPayment(event.target.value);setPage(1)}}>
          <option value="">همه پرداخت‌ها</option>{["PENDING","SUCCESS","FAILED","CANCELLED"].map(state=><option key={state} value={state}>{states[state]}</option>)}</select>
        <label className="text-sm">از تاریخ<input type="date" className="control" value={after} onChange={event=>{setAfter(event.target.value);setPage(1)}}/></label>
        <label className="text-sm">تا تاریخ<input type="date" className="control" value={before} onChange={event=>{setBefore(event.target.value);setPage(1)}}/></label>
        <select aria-label="مرتب‌سازی سفارش‌ها" className="control max-w-40" value={ordering} onChange={event=>{setOrdering(event.target.value);setPage(1)}}>
          <option value="">جدیدترین</option><option value="created_at">قدیمی‌ترین</option><option value="-total">مبلغ بیشتر</option><option value="total">مبلغ کمتر</option></select>
      </>}
    </form>
    {error?<Alert message={error} retry={()=>setVersion(version+1)}/>:!data?<Loading/>:<>
      <Table rows={data.results} columns={config.columns} section={section}/>
      <nav aria-label="صفحه‌بندی" className="mt-4 flex items-center justify-center gap-3">
        <button className="action" disabled={!data.previous} onClick={()=>setPage(page-1)}>قبلی</button>
        <span>صفحه {fa.format(page)}</span><button className="action" disabled={!data.next} onClick={()=>setPage(page+1)}>بعدی</button>
      </nav>
    </>}
  </section>;
}

function Properties({data}:{data:RecordData}){
  return <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{Object.entries(data).map(([key,value])=><div key={key} className="min-w-0 rounded-lg bg-[#141414] px-3 py-2">
    <dt className="muted text-xs"><Caption column={key}/></dt><dd className="mt-1 break-words text-sm" dir="auto">{display(value,key)}</dd>
  </div>)}</dl>;
}
const shipmentNext:Record<string,string[]> = {PAID:["PROCESSING"],PROCESSING:["PACKING","PACKED"],PACKING:["READY_TO_SHIP"],
  PACKED:["READY_TO_SHIP","SHIPPED"],READY_TO_SHIP:["SHIPPED"],SHIPPED:["IN_TRANSIT","DELIVERED","DELIVERY_FAILED"],
  IN_TRANSIT:["OUT_FOR_DELIVERY","DELIVERED","DELIVERY_FAILED"],OUT_FOR_DELIVERY:["DELIVERED","DELIVERY_FAILED"],DELIVERY_FAILED:["OUT_FOR_DELIVERY"],RETURN_REQUESTED:["RETURNED"]};
const returnNext:Record<string,string[]> = {REQUESTED:["UNDER_REVIEW"],UNDER_REVIEW:["APPROVED","REJECTED"],RETURN_IN_TRANSIT:["RECEIVED"],RECEIVED:["REFUNDED"]};

function Transition({path,states:options,shipping=false,onSaved}:{path:string;states:string[];shipping?:boolean;onSaved:()=>void}){
  const [next,setNext]=useState("");
  const [tracking,setTracking]=useState("");
  const [restock,setRestock]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  if(!options.length)return null;
  return <form className="panel grid gap-3" onSubmit={async event=>{
    event.preventDefault();
    if(!next||busy||!window.confirm("این تغییر ثبت شود؟"))return;
    setBusy(true);setError("");
    try {await api(path,"POST",shipping?{state:next,tracking}:{state:next,restock});onSaved()}
    catch(cause){setError((cause as Error).message)}finally{setBusy(false)}
  }}>
    <label>وضعیت جدید<select className="control mt-1" value={next} onChange={event=>setNext(event.target.value)}>
      <option value="">انتخاب کنید</option>{options.map(value=><option value={value} key={value}>{states[value]}</option>)}
    </select></label>
    {shipping&&next==="SHIPPED"&&<label>کد رهگیری<input required maxLength={120} className="control" value={tracking} onChange={event=>setTracking(event.target.value)}/></label>}
    {!shipping&&next==="RECEIVED"&&<label><input type="checkbox" checked={restock} onChange={event=>setRestock(event.target.checked)}/> بازگرداندن کالا به موجودی</label>}
    {error&&<Alert message={error}/>}
    <button type="submit" disabled={busy||!next} className="action primary w-fit">ثبت وضعیت</button>
  </form>;
}

function Timeline({path,version}:{path:string;version:number}){
  const [page,setPage]=useState(1);
  const {data,error}=useData<PageData>(path+`/timeline?page=${page}`,version);
  return <section className="panel"><h2 className="mb-3 font-bold">تاریخچه سفارش</h2>
    {error?<Alert message={error}/>:!data?<Loading/>:<>
      <Table rows={data.results} columns={["previous","current","tracking","note","created_at"]}/>
      <nav className="mt-4 flex justify-center gap-2" aria-label="صفحه‌بندی تاریخچه">
        <button className="action" disabled={!data.previous} onClick={()=>setPage(page-1)}>قبلی</button>
        <button className="action" disabled={!data.next} onClick={()=>setPage(page+1)}>بعدی</button>
      </nav>
    </>}
  </section>;
}

function RelatedTable({title,path,columns}:{title:string;path:string;columns:string[]}){
  const [page,setPage]=useState(1);
  const {data,error}=useData<PageData>(path+`?page=${page}`);
  return <section className="panel min-w-0"><h2 className="mb-3 font-bold">{title}</h2>
    {error?<Alert message={error}/>:!data?<Loading/>:<>
      <Table rows={data.results} columns={columns}/>
      <nav className="mt-4 flex justify-center gap-2" aria-label="صفحه‌بندی">
        <button className="action" disabled={!data.previous} onClick={()=>setPage(page-1)}>قبلی</button>
        <button className="action" disabled={!data.next} onClick={()=>setPage(page+1)}>بعدی</button>
      </nav>
    </>}
  </section>;
}

export function ResourceDetail({section,id,rights,notify}:{section:string;id:string;rights:string[];notify:(text:string)=>void}){
  const config=sections[section];
  const path=section+"/"+encodeURIComponent(id);
  const [version,setVersion]=useState(0);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [note,setNote]=useState("");
  const {data,error:loadError}=useData<RecordData>(path,version);
  if(loadError)return <Alert message={loadError} retry={()=>setVersion(version+1)}/>;
  if(!data)return <Loading/>;
  const onSaved=()=>{setVersion(version+1);setNote("");notify("تغییر ثبت شد.")};
  const mutate=async(action:string,body?:RecordData,confirm=true)=>{
    if(busy||(confirm&&!window.confirm("عملیات تأیید شود؟")))return;
    setError("");setBusy(true);
    try{await api(path+"/"+action,"POST",body);onSaved()}catch(cause){setError((cause as Error).message)}finally{setBusy(false)}
  };
  const {shipments,address,invoice,...basic}=data;
  return <div className="grid gap-4">
    {error&&<Alert message={error}/>}
    <section className="panel"><h2 className="mb-4 font-bold">{config.title} · جزئیات</h2><Properties data={basic}/></section>
    {config.fields&&!config.createOnly&&<section className="panel"><h2 className="mb-4 font-bold">ویرایش اطلاعات</h2>
      <Editor key={version} path={path} row={data} fields={config.fields} onSaved={onSaved}/>
    </section>}
    {section==="products"&&<>
      <section className="panel flex flex-wrap gap-2">{["APPROVED","REJECTED","DRAFT"].map(state=><button className="action" disabled={busy} key={state} onClick={()=>void mutate("publication",{state})}>{states[state]}</button>)}</section>
      <RelatedTable title="تاریخچه تغییر موجودی و قیمت" path={path+"/changes"} columns={["variant_id","before","after","created_at"]}/>
      <ResourceList section="variants" filter={{product:id}} notify={notify}/><ResourceList section="images" filter={{product:id}} notify={notify}/>
    </>}
    {section==="artists"&&<>{data.store_id?<Link className="action justify-self-start" href={`/stores/${data.store_id}`}>فروشگاه هنرمند</Link>:
      <ResourceList section="stores" filter={{artist:id}} notify={notify}/>}</>}
    {section==="stores"&&<><ResourceList section="products" filter={{store:id}} notify={notify}/>{rights.includes("orders")&&<ResourceList section="orders" filter={{store:id}} notify={notify}/>}</>}
    {section==="users"&&rights.includes("private")&&<RelatedTable title="نشانی‌های ذخیره‌شده" path={path+"/addresses"} columns={["id","details","is_default"]}/>}
    {section==="users"&&rights.includes("orders")&&<ResourceList section="orders" filter={{user:id}} notify={notify}/>}
    {section==="orders"&&<>
      {address&&typeof address==="object"?<section className="panel"><h2 className="mb-3 font-bold">نشانی ثبت‌شده هنگام سفارش</h2><Properties data={address as RecordData}/></section>:null}
      {invoice&&typeof invoice==="object"?<section className="panel"><h2 className="mb-3 font-bold">صورتحساب</h2><Properties data={invoice as RecordData}/></section>:null}
      {Array.isArray(shipments)&&shipments.map((shipment:RecordData)=>{
        const {lines,...summary}=shipment;
        return <section className="panel" key={String(shipment.id)}><h2 className="mb-3 font-bold">مرسوله {display(shipment.id)}</h2>
          <Properties data={summary}/>{Array.isArray(lines)&&<Table rows={lines} columns={["product_title","sku","quantity","selling_price","original_price"]}/>}
          {rights.includes("shipping")&&<Link className="action mt-3" href={`/shipping/${shipment.id}`}>مدیریت ارسال</Link>}
        </section>;
      })}
      <Timeline path={path} version={version}/>
      {rights.includes("shipping")&&<form className="panel grid gap-3" onSubmit={event=>{event.preventDefault();void mutate("note",{note},false)}}>
        <label>یادداشت داخلی<textarea className="control mt-1" required maxLength={300} value={note} onChange={event=>setNote(event.target.value)}/></label>
        <button className="action w-fit" disabled={busy||!note.trim()}>ثبت یادداشت</button>
      </form>}
      {rights.includes("refund")&&<div className="flex flex-wrap gap-2">
        {data.state==="RESERVED"&&<button className="action danger" disabled={busy} onClick={()=>void mutate("cancel")}>لغو سفارش</button>}
        {data.state==="PAID"&&data.payment_method==="MERCH_WALLET"&&<button className="action danger" disabled={busy} onClick={()=>void mutate("refund")}>بازپرداخت کیف پول</button>}
      </div>}
    </>}
    {section==="shipping"&&<Transition key={version} path={path+"/transition"} shipping states={shipmentNext[String(data.state)]??[]} onSaved={onSaved}/>}
    {section==="returns"&&(rights.includes("private")||rights.includes("delivery"))&&<a className="action justify-self-start" href={`/api/admin/${path}/evidence`}>دریافت مستند مرجوعی در صورت وجود</a>}
    {section==="returns"&&<Transition key={version} path={path+"/transition"} states={(returnNext[String(data.state)]??[]).filter(state=>state!=="REFUNDED"||rights.includes("refund"))} onSaved={onSaved}/>}
    {typeof data.order==="string"&&rights.includes("orders")&&<Link className="action justify-self-start" href={`/orders/${data.order}`}>مشاهده سفارش</Link>}
  </div>;
}
