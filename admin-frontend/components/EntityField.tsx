"use client";
import {useCallback} from "react";
import {api} from "../lib/api";
import {useData} from "./data";
import {EntityCombobox,type Option} from "./EntityCombobox";

type Result = {next:string|null;results:(Option&{disabled?:boolean})[]};

export default function EntityField({kind,label,value,onChange,purpose}:{
  kind:string;label:string;value:unknown;onChange:(value:string)=>void;purpose?:string;
}) {
  const load=useCallback(async(q:string,page:number)=>{
    const result=await api<Result>("lookup/"+kind+"?"+new URLSearchParams({q,page:String(page),purpose:purpose??""}));
    return {options:result.results.filter(item=>!item.disabled),more:Boolean(result.next)};
  },[kind,purpose]);
  return <ResolvedEntity kind={kind} label={label} value={value} load={load} onChange={onChange}/>;
}

function ResolvedEntity({kind,label,value,onChange,load}:{
  kind:string;label:string;value:unknown;onChange:(value:string)=>void;
  load:(query:string,page:number)=>Promise<{options:Option[];more:boolean}>;
}) {
  return value ? <SelectedEntity key={kind+String(value)} kind={kind} label={label} value={String(value)} load={load} onChange={onChange}/>:
    <EntityCombobox label={label} selected={null} load={load} onChange={option=>onChange(option?.value??"")}/>;
}

function SelectedEntity({kind,label,value,onChange,load}:{
  kind:string;label:string;value:string;onChange:(value:string)=>void;
  load:(query:string,page:number)=>Promise<{options:Option[];more:boolean}>;
}) {
  const result=useData<Result>("lookup/"+kind+"?"+new URLSearchParams({selected:value}));
  const current=result.data?.results[0];
  return <div className="grid gap-1">
    <EntityCombobox label={label} selected={current??null} load={load} onChange={option=>onChange(option?.value??"")}/>
    {result.error?<p role="alert">{result.error}</p>:!result.data?<p role="status">در حال دریافت انتخاب فعلی…</p>:
      (!current||current.disabled)&&<p role="alert">انتخاب قبلی حذف یا غیرفعال شده است. گزینهٔ دیگری انتخاب کنید.</p>}
  </div>;
}
