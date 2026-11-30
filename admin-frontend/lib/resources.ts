export type Field = {key:string; label:string; kind?:"email"|"password"|"number"|"textarea"|"checkbox"|"file"|"json"|"datetime-local"|"entity"|"choice"; entity?:string; purpose?:string; options?:Record<string,string>; required?:boolean; createOnly?:boolean};
export type Resource = { title:string; capability:string; columns:string[]; fields?:Field[]; createOnly?:boolean };
const field = (key:string,label:string,kind?:Field["kind"],required=false,createOnly=false):Field=>({key,label,kind,required,createOnly});
const text = (key:string,label:string,required=true)=>field(key,label,undefined,required);
const number = (key:string,label:string,required=true,createOnly=false)=>field(key,label,"number",required,createOnly);
const entity = (key:string,label:string,target:string,createOnly=false,purpose?:string):Field =>
  ({key,label,kind:"entity",entity:target,required:true,createOnly,purpose});
const checkbox = (key:string,label:string)=>field(key,label,"checkbox");
const file = (key:string,label:string, required=false)=>field(key,label,"file",required);

export const sections:Record<string,Resource> = {
  "artist-payouts":{title:"مدیریت تسویه هنرمندان", capability:"artist_payouts", columns:[]},
  orders:{title:"سفارش‌ها",capability:"orders",columns:["id","customer","item_count","total","payment_status","state","created_at"]},
  products:{title:"محصولات",capability:"catalog",columns:["title","artist","category","state","active","updated_at"],fields:[
    entity("store","فروشگاه","stores",true),entity("category","دسته‌بندی","categories"),text("title","نام محصول"),
    text("slug","نشانی کوتاه"),field("description","توضیحات","textarea"),number("weight_grams","وزن (گرم)",false),
    field("specifications","مشخصات (JSON)","json"),field("dimensions_cm","ابعاد (JSON)","json"),
  ]},
  artists:{title:"هنرمندان",capability:"catalog",columns:["artistname","user","store_id","created_at"],fields:[
    entity("user","حساب کاربر","users",true),text("artistname","نام هنری"),field("bio","معرفی","textarea"),
    file("profile_pic","تصویر پروفایل"),file("background","تصویر کاور"),text("youtube_embed","لینک ویدئو",false),
  ]},
  stores:{title:"فروشگاه‌های هنرمندان",capability:"catalog",columns:["name","artist","active","shipping_price"],fields:[
    entity("artist","هنرمند","artists",true,"store-owner"),text("name","نام فروشگاه"),field("description","توضیحات","textarea"),
    file("logo","نشان فروشگاه"),file("banner","بنر"),checkbox("active","فعال"),number("shipping_price","هزینه ارسال"),
    number("packaging_price","هزینه بسته‌بندی"),text("shipping_method","روش ارسال"),
  ]},
  users:{title:"کاربران",capability:"users",columns:["username","email","phone","first_name","last_name","is_active","created_at"],fields:[
    text("username","نام کاربری"),field("email","ایمیل","email",true),text("first_name","نام",false),
    text("last_name","نام خانوادگی",false),field("password","رمز اولیه","password",true,true),checkbox("is_active","حساب فعال"),
  ]},
  categories:{title:"دسته‌بندی‌ها",capability:"catalog",columns:["code","name","active","position"],fields:[
    field("code","کد دسته‌بندی",undefined,true,true),text("name","نام دسته‌بندی"),checkbox("active","فعال"),number("position","ترتیب نمایش"),
  ]},
  shipping:{title:"ارسال",capability:"shipping",columns:["id","order","store","method","state","tracking","shipped_at"]},
  returns:{title:"مرجوعی‌ها",capability:"returns",columns:["id","order","reason","state","refund_amount","created_at"]},
  payments:{title:"پرداخت‌ها",capability:"finance",columns:["id","order","purpose","status","amount","ref_id","paid_at"]},
  finance:{title:"امور مالی",capability:"finance",columns:["artist","order","kind","gross","platform_share","artist_share","settlement_status","created_at"]},
  variants:{title:"تنوع و موجودی",capability:"catalog",columns:["sku","product","stock","selling_price","active"],fields:[
    entity("product","محصول","products",true),text("sku","شناسه SKU"),number("stock","موجودی"),
    number("original_price","قیمت اصلی"),number("selling_price","قیمت فروش"),number("cost_price","بهای تمام‌شده"),
    number("artist_estimated_profit","سود برآوردی هنرمند"),number("purchase_limit","محدودیت خرید"),
    field("attributes","سایز، رنگ و سایر ویژگی‌ها (JSON)","json"),checkbox("active","تنوع فعال"),
  ]},
  images:{title:"تصاویر محصولات",capability:"catalog",columns:["id","product","position"],fields:[
    entity("product","محصول","products",true),file("image","تصویر",true),number("position","ترتیب نمایش"),
  ]},
  seo:{title:"سئوی فروشگاه",capability:"settings",columns:["title","page_type","object_id","is_indexable","is_active"],fields:[
    {key:"page_type",label:"نوع صفحه",kind:"choice",required:true,options:{STORE_PRODUCT:"محصول",STORE_CATEGORY:"دسته‌بندی",STORE_ARTIST:"فروشگاه هنرمند"}},entity("object_id","صفحهٔ مرتبط","dynamic"),
    text("slug","شناسهٔ یکتای سئو"),text("title","عنوان"),field("description","توضیحات","textarea"),
    text("canonical_url","نشانی Canonical",false),text("robots","دستور خزنده",false),
    checkbox("is_indexable","قابل ایندکس"),checkbox("is_active","فعال"),
  ]},
  commissions:{title:"سیاست کمیسیون",capability:"settings",columns:["platform_percent","effective_at","description"],createOnly:true,fields:[
    number("platform_percent","درصد سهم میلی‌فای"),field("effective_at","زمان شروع اجرا","datetime-local",true),text("description","علت تغییر"),
  ]},
  taxes:{title:"سیاست مالیات",capability:"settings",columns:["rate","effective_at","note"],createOnly:true,fields:[
    number("rate","نرخ مالیات"),field("effective_at","زمان شروع اجرا","datetime-local",true),text("note","علت تغییر"),
  ]},
};

export const labels:Record<string,string> = {
  id:"شناسه",customer:"مشتری",item_count:"تعداد اقلام",total:"مبلغ نهایی",payment_status:"وضعیت پرداخت",
  state:"وضعیت",created_at:"تاریخ ثبت",updated_at:"آخرین ویرایش",title:"نام محصول",artist:"هنرمند",category:"دسته‌بندی",
  active:"فعال",store:"فروشگاه",artistname:"نام هنری",user:"حساب کاربر",store_id:"شناسه فروشگاه",name:"نام",
  shipping_price:"هزینه ارسال",username:"نام کاربری",email:"ایمیل",first_name:"نام",last_name:"نام خانوادگی",
  is_active:"حساب فعال",code:"کد",order:"سفارش",method:"روش ارسال",tracking:"کد رهگیری",shipped_at:"تاریخ ارسال",
  reason:"علت",refund_amount:"مبلغ بازپرداخت",purpose:"روش پرداخت",status:"وضعیت",amount:"مبلغ",ref_id:"شماره مرجع",
  paid_at:"تاریخ پرداخت",kind:"نوع",gross:"فروش خالص کالا",platform_share:"سهم میلی‌فای",artist_share:"سهم هنرمندان",
  settlement_status:"وضعیت تسویه",sku:"SKU",product:"محصول",stock:"موجودی",selling_price:"قیمت فروش",position:"ترتیب",
  platform_percent:"درصد کمیسیون",effective_at:"زمان اجرا",description:"توضیحات",rate:"نرخ مالیات",note:"یادداشت",page_type:"نوع صفحه",object_id:"شناسه صفحه",is_indexable:"قابل ایندکس",
  users:"کاربران",active_users:"کاربران فعال",artists:"هنرمندان",active_stores:"فروشگاه‌های فعال",products:"محصولات",
  open_returns:"مرجوعی‌های باز",drafts:"محصولات پیش‌نویس",orders:"کل سفارش‌ها",reserved:"رزرو شده",paid:"پرداخت شده",cancelled:"لغو شده",
  platform:"درآمد میلی‌فای",previous:"وضعیت پیشین",current:"رویداد",payment_method:"روش پرداخت",payment_reference:"مرجع پرداخت",
  recipient:"گیرنده",phone:"تماس",postal_code:"کد پستی",province:"استان",city:"شهر",street:"خیابان",
  address:"آدرس",number:"پلاک",unit:"واحد",quantity:"تعداد",product_title:"عنوان محصول",original_price:"قیمت اصلی",
  original_subtotal:"جمع قیمت اصلی",product_discount:"تخفیف",product_subtotal:"بهای کالا",tax:"مالیات",shipping:"ارسال",packaging:"بسته‌بندی",
};
export const states:Record<string,string> = {
  DRAFT:"پیش‌نویس",APPROVED:"تأییدشده",REJECTED:"ردشده",RESERVED:"منتظر پرداخت",PAID:"پرداخت‌شده",
  PROCESSING:"در حال پردازش",PACKING:"بسته‌بندی",PACKED:"بسته‌بندی‌شده",READY_TO_SHIP:"آماده ارسال",
  SHIPPED:"ارسال‌شده",IN_TRANSIT:"در مسیر",OUT_FOR_DELIVERY:"در حال تحویل",DELIVERED:"تحویل‌شده",DELIVERY_FAILED:"ناموفق در تحویل",
  CANCELLED:"لغوشده",FAILED:"ناموفق",EXPIRED:"منقضی",REFUNDED:"بازپرداخت‌شده",SUCCESS:"موفق",PENDING:"در انتظار",
  MERCH_WALLET:"کیف پول",MERCH_ZIBAL:"زیبال",SALE:"فروش",REFUND:"بازپرداخت",UNSETTLED:"تسویه‌نشده",
  REQUESTED:"درخواست‌شده",UNDER_REVIEW:"در حال بررسی",RETURN_IN_TRANSIT:"در مسیر بازگشت",RECEIVED:"دریافت‌شده",ADMIN_NOTE:"یادداشت داخلی",
  RETURN_REQUESTED:"درخواست مرجوعی",RETURNED:"مرجوع‌شده",
};
export const cashKeys = new Set(["total","gross","platform","platform_share","artist_share","amount","refund_amount","shipping_price","selling_price",
  "original_price","original_subtotal","product_discount","product_subtotal","tax","shipping","packaging","price"]);
export const fa = new Intl.NumberFormat("fa-IR");
const date = new Intl.DateTimeFormat("fa-IR-u-ca-persian",{dateStyle:"medium",timeStyle:"short",timeZone:"Asia/Tehran"});
export function display(value:unknown,key="") {
  if(value===null||value===undefined||value==="") return "—";
  if(typeof value==="boolean") return value?"بله":"خیر";
  if(typeof value==="object") return typeof (value as {name?:unknown}).name==="string" ? String((value as {name:string}).name) : JSON.stringify(value);
  if(cashKeys.has(key)&&Number.isFinite(Number(value))) return fa.format(Number(value))+" تومان";
  if(typeof value==="string"&&/^\d{4}-\d{2}-\d{2}T/.test(value)&&!Number.isNaN(Date.parse(value))) return date.format(new Date(value));
  if(typeof value==="number"&&!["id","order","user","store","product","store_id"].includes(key)) return fa.format(value);
  return states[String(value)]??String(value);
}
