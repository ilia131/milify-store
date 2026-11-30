export type RecordData = Record<string, unknown>;
export type PageData = {count:number;next:string|null;previous:string|null;results:RecordData[]};
export type Session = {username:string;capabilities:string[]};
let renewing: Promise<boolean> | null = null;

async function send(path:string, options:RequestInit) {
  return fetch("/api/admin/"+path,{...options,cache:"no-store"});
}

export async function api<T>(path:string, method="GET", body?:unknown):Promise<T> {
  const options:RequestInit = {method};
  if(body instanceof FormData) options.body = body;
  else if(body !== undefined) {
    options.headers = {"Content-Type":"application/json"};
    options.body = JSON.stringify(body);
  }
  let result = await send(path,options);
  if(result.status===401 && path!=="login" && !(path==="session"&&method==="POST")) {
    renewing ??= send("refresh",{method:"POST"}).then(r=>r.ok).finally(()=>{renewing=null});
    if(await renewing) result = await send(path,options);
  }
  if(result.status===204) return undefined as T;
  const payload = await result.json();
  if(!result.ok) throw new AdminError(result.status,payload);
  return payload;
}

export class AdminError extends Error {
  constructor(public status:number, public fields:RecordData) {
    super(status===403?"دسترسی لازم را ندارید.":status===401?"نشست معتبر نیست.":status===404?"موردی پیدا نشد.":status===429?"درخواست‌های زیادی ارسال شد. کمی صبر کنید.":"عملیات انجام نشد. اطلاعات فرم را بررسی کنید.");
  }
}
