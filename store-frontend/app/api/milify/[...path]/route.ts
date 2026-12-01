import { NextRequest,NextResponse } from "next/server";
import { apiOrigin, normalizePublicMediaUrls } from "@/lib/backend";
export const runtime="nodejs";

const read=/^(?:artist-merchandise(?:\/[0-9]+)?|merchandise-categories(?:\/[A-Za-z0-9_-]+)?|artist-stores(?:\/[0-9]+)?|cart(?:\/checkout-items)?|customer-addresses(?:\/[0-9]+)?|orders(?:\/history|\/[0-9a-f-]{36}(?:\/(?:invoice|tracking))?)?|wallet(?:\/transactions)?|merchandise-payments\/providers|permissions\/profile|artists\/[0-9a-f-]{36}\/(?:followers|is-following))\/$/;
const write=/^(?:users|jwt\/create|jwt\/refresh|logout|cart(?:\/quote|\/[0-9]+)?|customer-addresses(?:\/[0-9]+(?:\/set-default)?)?|orders(?:\/[0-9a-f-]{36}\/(?:pay|cancel|verify-payment))?|permissions\/(?:change-password|profile)|artists\/[0-9a-f-]{36}\/follow)\/$/;

async function relay(request:NextRequest,{params}:{params:Promise<{path:string[]}>}) {
  const {path:segments}=await params;
  const path=segments.join("/")+"/";
  const isRead=request.method==="GET";
  if (!(isRead?read:write).test(path)) return NextResponse.json({detail:"Not found"},{status:404});
  if (!isRead && request.headers.get("origin")!==(process.env.STORE_ORIGIN??request.nextUrl.origin))
    return NextResponse.json({detail:"Invalid origin"},{status:403});
  const secure=process.env.NODE_ENV==="production" && !process.env.STORE_ORIGIN?.startsWith("http://");
  const refresh=request.cookies.get("store_refresh")?.value;
  const access=request.cookies.get("store_access")?.value;
  const headers:Record<string,string>={};
  if(access) headers.Authorization="Bearer "+access;
  if(!isRead) headers["Content-Type"]=request.headers.get("content-type")??"application/json";
  const tokenRequest=path==="jwt/create/"||path==="jwt/refresh/";
  try {
    const body=path==="jwt/refresh/"||path==="logout/"?JSON.stringify({refresh}):isRead?undefined:await request.text();
    const result=await fetch(apiOrigin()+"/api/"+path+request.nextUrl.search,{method:request.method,headers,body:body||undefined,
      cache:"no-store",redirect:"error",signal:AbortSignal.timeout(18000)});
    if(tokenRequest && result.ok) {
      const data=await result.json();
      if(typeof data.access!=="string"||typeof data.refresh!=="string")
        return NextResponse.json({detail:"Invalid session response"},{status:502});
      const response=NextResponse.json({authenticated:true},{headers:{"Cache-Control":"no-store"}});
      const options={httpOnly:true,secure,sameSite:"lax" as const,path:"/"};
      response.cookies.set("store_access",data.access,{...options,maxAge:3600});
      response.cookies.set("store_refresh",data.refresh,{...options,maxAge:604800});
      return response;
    }
    const contentType = result.headers.get("content-type") ?? "application/json";
    let responseBody: string | null = null;

    if (result.status !== 204) {
      responseBody = await result.text();

      if (contentType.includes("application/json")) {
        responseBody = normalizePublicMediaUrls(responseBody);
      }
    }

    const response = new NextResponse(responseBody, {
      status: result.status,
      headers: {
        "Content-Type": contentType,
        "Cache-Control": "no-store",
      },
    });
    if(path==="logout/") {
      for(const name of ["store_access","store_refresh"]) response.cookies.set(name,"",{httpOnly:true,secure,sameSite:"lax",path:"/",maxAge:0});
    }
    return response;
  } catch {return NextResponse.json({detail:"سرویس فروشگاه در دسترس نیست."},{status:502});}
}
export {relay as GET,relay as POST,relay as PATCH,relay as DELETE};
