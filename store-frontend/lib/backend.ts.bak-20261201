export function apiOrigin() {
  const origin=process.env.MILIFY_API_ORIGIN;
  if (!origin) throw new Error("MILIFY_API_ORIGIN is required");
  return new URL(origin).origin;
}
export async function publicLookup<T>(path:string):Promise<{data:T|null;missing:boolean}> {
  if (!process.env.MILIFY_API_ORIGIN) return {data:null,missing:false};
  try {
    const response=await fetch(apiOrigin()+"/api/"+path,{next:{revalidate:60},signal:AbortSignal.timeout(5000)});
    return {data:response.ok?await response.json() as T:null,missing:response.status===404};
  } catch {return {data:null,missing:false};}
}
export async function publicApi<T>(path:string):Promise<T|null> {
  return (await publicLookup<T>(path)).data;
}
