"use client";
import {Activity, ChartNoAxesColumnIncreasing, PackageCheck} from "lucide-react";
import {useState} from "react";
import {display,labels,states} from "../lib/resources";
import {Alert,Loading,useData} from "./data";

type Point={name:string;value:number};
type DashboardData={cards:Record<string,unknown>; sales?:{day:string;total:string}[];
  top_products?:{line__product_title:string;total:number}[];top_artists?:{line__shipment__store__artist__artistname:string;total:string}[]};

function Bars({title,points,money=false}:{title:string;points:Point[];money?:boolean}){
  const maximum=Math.max(1,...points.map(point=>Math.abs(point.value)));
  return <section className="panel min-w-0">
    <h2 className="mb-4 flex items-center gap-2 font-bold"><ChartNoAxesColumnIncreasing size={18} className="text-green-400"/>{title}</h2>
    {!points.length?<p className="muted">داده‌ای برای این بازه ثبت نشده است.</p>:
      <ul className="grid gap-3">{points.map(point=><li key={point.name} className="grid gap-1">
        <div className="flex flex-wrap justify-between gap-2 text-sm"><span>{point.name}</span><bdi>{display(point.value,money?"gross":"")}</bdi></div>
        <div aria-hidden className="h-1.5 overflow-hidden rounded bg-neutral-800"><div className={point.value<0?"h-full bg-red-400":"h-full bg-green-500"} style={{width:Math.abs(point.value)/maximum*100+"%"}}/></div>
      </li>)}</ul>}
  </section>;
}

export function Dashboard(){
  const [retry,setRetry]=useState(0);
  const [period,setPeriod]=useState(7);
  const {data,error}=useData<DashboardData>("dashboard",retry);
  if(error)return <Alert message={error} retry={()=>setRetry(retry+1)}/>;
  if(!data)return <Loading/>;
  const sales=(data.sales??[]).filter(point=>Date.parse(point.day)>=Date.now()-period*86400000);
  return <div className="grid gap-5">
    <section className="rounded-2xl border border-green-900 bg-linear-to-l from-[#1c2d16] to-[#181818] p-6">
      <Activity className="mb-3 text-green-400" size={22}/><h1 className="text-xl font-extrabold sm:text-2xl">خلاصهٔ عملکرد فروشگاه</h1>
      <p className="mt-2 text-sm text-neutral-300">آمار عملیاتی سفارش‌ها و فروش</p>
    </section>
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{Object.entries(data.cards).map(([key,value])=><section key={key} className="panel min-w-0">
      <PackageCheck aria-hidden size={16} className="mb-2 text-green-400"/><p className="muted text-xs">{labels[key]??states[key.replace("shipment_","").toUpperCase()]??key}</p>
      <p className="mt-2 break-words text-lg font-bold tabular-nums">{display(value??0,key)}</p>
    </section>)}</div>
    {data.sales&&<>
      <div className="flex flex-wrap gap-2" aria-label="بازه فروش">{[[1,"روزانه"],[7,"هفتگی"],[30,"ماهانه"]].map(([days,title])=>
        <button className={`action ${period===days?"primary":""}`} aria-pressed={period===days} key={days} onClick={()=>setPeriod(Number(days))}>{title}</button>)}</div>
      <Bars title="فروش خالص کالا به تفکیک روز" points={sales.map(point=>({name:display(point.day),value:Number(point.total)}))} money/>
      <div className="grid gap-4 lg:grid-cols-2">
        <Bars title="محصولات پرفروش" points={(data.top_products??[]).map(row=>({name:row.line__product_title,value:Number(row.total)}))}/>
        <Bars title="فروش هنرمندان" points={(data.top_artists??[]).map(row=>({name:row.line__shipment__store__artist__artistname??"—",value:Number(row.total)}))} money/>
      </div>
    </>}
  </div>;
}
