import { NextRequest, NextResponse } from "next/server";

const resources = new Set(["artist-payouts","lookup","users","artists","stores","categories","products","variants","images","orders","shipping","returns","payments","finance","commissions","taxes","seo"]);
const actions = new Set(["receipt","addresses","publication","timeline","note","cancel","refund","transition","evidence","changes"]);
const authPaths = new Set(["login","refresh","session","dashboard"]);
const ACCESS = "milify_admin_access";
const REFRESH = "milify_admin_refresh";

function json(data: unknown, status: number) {
  return NextResponse.json(data,{status,headers:{"Cache-Control":"no-store"}});
}

async function relay(request: NextRequest,{params}:{params:Promise<{path:string[]}>}) {
  const path = (await params).path;
  if (!((authPaths.has(path[0]) && path.length === 1) ||
    (resources.has(path[0]) && path.length <= 3 &&
      (!path[1] || /^[a-zA-Z0-9_-]{1,80}$/.test(path[1])) &&
      (!path[2] || actions.has(path[2]))))) return json({detail:"مسیر یافت نشد."},404);

  const writing = request.method !== "GET";
  const origin = process.env.ADMIN_ORIGIN ?? (process.env.NODE_ENV === "production" ? "https://admin.milify.ir" : request.nextUrl.origin);
  if (writing && request.headers.get("origin") !== origin) return json({detail:"مبدأ درخواست معتبر نیست."},403);

  const endpoint = path.join("/");
  const login = endpoint === "login";
  const refresh = endpoint === "refresh";
  const logout = endpoint === "session" && writing;
  const access = request.cookies.get(ACCESS)?.value;
  const refreshToken = request.cookies.get(REFRESH)?.value;
  const headers = new Headers();
  if (access && !login && !refresh) headers.set("Authorization",`Bearer ${access}`);
  if (writing) headers.set("Content-Type",request.headers.get("content-type") ?? "application/json");

  try {
    const api = new URL(process.env.MILIFY_API_ORIGIN ?? "http://127.0.0.1:8000");
    api.pathname = "/api/store-admin/" + endpoint + "/";
    api.search = request.nextUrl.search;
    const limit = 9 * 1024 * 1024;
    if (writing && Number(request.headers.get("content-length")) > limit) return json({detail:"فایل بیش از حد بزرگ است."},413);
    const body = refresh || logout ? JSON.stringify({refresh:refreshToken}) : writing ? await request.arrayBuffer() : undefined;
    if (body instanceof ArrayBuffer && body.byteLength > limit) return json({detail:"فایل بیش از حد بزرگ است."},413);
    if (refresh || logout) headers.set("Content-Type","application/json");
    const response = await fetch(api,{method:request.method,headers,body,cache:"no-store",redirect:"error",
      signal:AbortSignal.timeout(12000)});
    const cookie = {httpOnly:true,secure:new URL(origin).protocol === "https:",sameSite:"strict" as const,path:"/"};
    if (logout) {
      const output = new NextResponse(null,{status:204,headers:{"Cache-Control":"no-store"}});
      for (const name of [ACCESS,REFRESH]) output.cookies.set(name,"",{...cookie,maxAge:0});
      return output;
    }
    if ((login || refresh) && response.ok) {
      const data = await response.json();
      if (typeof data.access !== "string" || (login && typeof data.refresh !== "string")) return json({detail:"پاسخ نشست معتبر نیست."},502);
      const output = json({ok:true},200);
      output.cookies.set(ACCESS,data.access,{...cookie,maxAge:3600});
      if (typeof data.refresh === "string") output.cookies.set(REFRESH,data.refresh,{...cookie,maxAge:86400});
      return output;
    }
    return new NextResponse(response.body,{status:response.status,headers:{
      "Content-Type":response.headers.get("Content-Type") ?? "application/json","Cache-Control":"no-store",
      "X-Content-Type-Options":"nosniff",
      ...(response.headers.has("content-disposition")?{"Content-Disposition":response.headers.get("content-disposition")!}:{}),
    }});
  } catch {
    return json({detail:"ارتباط با سرور مدیریت برقرار نشد."},502);
  }
}

export {relay as GET,relay as POST,relay as PATCH};
