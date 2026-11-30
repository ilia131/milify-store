"use client";
import {useEffect,useState} from "react";
import {api} from "../lib/api";

export function useData<T>(path:string,version=0):{data?:T;error?:string} {
  const [state,setState] = useState<{path:string;version:number;data?:T;error?:string}>();
  useEffect(()=>{
    let current = true;
    api<T>(path).then(data=>{if(current)setState({path,version,data})})
      .catch((error:Error)=>{if(current)setState({path,version,error:error.message})});
    return ()=>{current=false};
  },[path,version]);
  return state?.path===path&&state.version===version ? state : {};
}

export function Loading() {
  return <div role="status" aria-label="در حال بارگیری" className="grid gap-2">{[0,1,2].map(i=><div className="skeleton" key={i}/>)}</div>;
}

export function Alert({message,retry}:{message:string;retry?:()=>void}) {
  return <div role="alert" className="panel danger flex flex-wrap items-center justify-between gap-3">{message}
    {retry&&<button className="action" onClick={retry}>تلاش دوباره</button>}</div>;
}
