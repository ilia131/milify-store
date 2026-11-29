import test from "node:test";
import assert from "node:assert/strict";

const base=process.env.STORE_TEST_ORIGIN??"http://localhost:3001";
const request=(path,options)=>fetch(base+path,options);

test("Store HTML, public SEO, and private robots", async()=>{
 const home=await request("/");
 assert.equal(home.status,200);
 assert.match(await home.text(),/فروشگاه محصولات اختصاصی هنرمندان/);
 const robots=await request("/robots.txt");
 assert.match(await robots.text(),/Disallow: \/account\//);
 const sitemap=await request("/sitemap.xml");
 assert.equal(sitemap.status,200);
 assert.match(await sitemap.text(),/https:\/\/store\.milify\.ir\//);
 assert.equal((await request("/unknown-store-page")).status,404);
});

test("BFF rejects other APIs and cross-origin writes",async()=>{
 assert.equal((await request("/api/milify/admin/users/")).status,404);
 const cross=await request("/api/milify/jwt/create/",{method:"POST",headers:{Origin:"https://example.test"},body:"{}"});
 assert.equal(cross.status,403);
});

test("real Django catalog, categories and guest cart",async()=>{
 const categories=await request("/api/milify/merchandise-categories/");
 assert.equal(categories.status,200);
 assert.ok((await categories.json()).results.some(category=>category.code==="CLOTHING"));
 const products=await request("/api/milify/artist-merchandise/?in_stock=true&sort=price");
 assert.equal(products.status,200);
 assert.ok(Array.isArray((await products.json()).results));
 assert.equal((await request("/api/milify/cart/")).status,401);
});

test("untrusted callback fields never mark a payment successful",async()=>{
 let response=await request("/api/payments/zibal/callback/?trackId=invalid&success=1&orderId=evil",{redirect:"manual"});
 if(response.status===308) {
  const canonical=new URL(response.headers.get("location"),base);
  assert.equal(canonical.origin,base);
  response=await request(canonical.pathname+canonical.search,{redirect:"manual"});
 }
 assert.equal(response.status,303);
 assert.equal(new URL(response.headers.get("location")).pathname,"/payment/result/");
 assert.equal(new URL(response.headers.get("location")).search,"");
 const result=await request("/payment/result/?status=PAID");
 assert.equal(result.status,200);
 assert.match(await result.text(),/نتیجهٔ پرداخت در دسترس نیست/);
});

test("catalog rejects invalid price ranges",async()=>{
 const response=await request("/api/milify/artist-merchandise/?min_price=200&max_price=100");
 assert.equal(response.status,400);
 assert.ok((await response.json()).max_price);
});

test("order verification requires same-origin authentication",async()=>{
 const path="/api/milify/orders/11111111-1111-1111-1111-111111111111/verify-payment/";
 const cross=await request(path,{method:"POST",headers:{Origin:"https://example.test"}});
 assert.equal(cross.status,403);
 const guest=await request(path,{method:"POST",headers:{Origin:base}});
 assert.equal(guest.status,401);
});
