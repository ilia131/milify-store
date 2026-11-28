import { createApi,fetchBaseQuery,type BaseQueryFn,type FetchArgs,type FetchBaseQueryError } from "@reduxjs/toolkit/query/react";
const raw=fetchBaseQuery({baseUrl:"/api/milify/"});
let refreshing:Promise<unknown>|undefined;
const reauth:BaseQueryFn<string|FetchArgs,unknown,FetchBaseQueryError>=async(args,api,extra)=>{
 const result=await raw(args,api,extra);
 const url=typeof args==="string"?args:args.url;
 if(result.error?.status!==401||url.startsWith("jwt/")||url==="users/")return result;
 refreshing??=Promise.resolve(raw({url:"jwt/refresh/",method:"POST"},api,extra)).then(r=>!r.error).finally(()=>{refreshing=undefined;});
 return await refreshing ? raw(args,api,extra) : result;
};
export const apiSlice=createApi({baseQuery:reauth,endpoints:()=>({})});
