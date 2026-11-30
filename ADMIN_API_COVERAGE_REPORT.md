# پوشش API پنل مدیریت میلی‌فای استور

## نسخه و ساختار

مبنای کار `ilia131/milify-store`، شاخهٔ `main` در کامیت `78fa3e890d26e68d77c08eb9cdf8023b8f71fb2c` است. پنل در `admin-frontend/` برنامهٔ مستقل Next.js است. APIهای مدیریتی در `store_admin/` با پیشوند `/api/store-admin/` هستند. پنل هنرمند، Store Frontend و پنل عمومی مدیریت Milify برنامه‌های جداگانه‌اند.

## احراز هویت و مجوزها

پنل با `POST /api/store-admin/login/` و بدنهٔ `{email,password}` از اعتبارسنجی Django و Simple JWT استفاده می‌کند. صدور توکن محدود به حساب فعال staff با نقش فروشگاه است. نرخ تلاش ورود ۸ بار در دقیقه برای IP است. مسیر Refresh همان سیاست چرخش و blacklist بک‌اند را مصرف می‌کند. BFF مسیرهای مجاز را از همان دامنهٔ پنل منتشر می‌کند، روی درخواست‌های نوشتن Origin را بررسی می‌کند و توکن‌ها را در کوکی‌های HttpOnly، host-only و SameSite Strict نگه می‌دارد. در HTTPS کوکی Secure است. API مدیریتی توکن Bearer با Scope اختصاصی می‌خواهد و نقش حساب را مجدداً از دیتابیس می‌خواند.

| نقش | دسترسی |
| --- | --- |
| Superuser | همه منابع پنل، مالی، تنظیم سیاست، نشانی‌های ذخیره‌شده، لغو و بازپرداخت مجاز |
| `STORE_ADMIN` | کاتالوگ، کاربران مشتری، سفارش‌ها، ارسال، مرجوعی، نشانی تحویل سفارش و مشاهده امور مالی |
| `ORDER_MANAGER` | سفارش، ارسال، مرجوعی و نشانی Snapshot تحویل |
| `PRODUCT_MANAGER` | کاتالوگ، هنرمند، فروشگاه و انتشار کنترل‌شده |
| `SUPPORT` | خواندن سفارش با دادهٔ محدود مشتری و بدون نشانی، مرجع پرداخت و یادداشت داخلی |

عضویت در گروه‌ها از Django Admin با دسترسی موجود Superuser انجام می‌شود. Staff عمومی بدون عضویت دسترسی ندارد. عملیات مدیریت مشتری فیلدهای Staff، Superuser و گروه‌ها را قبول نمی‌کند و حساب Staff از این مسیر قابل ویرایش نیست. هیچ مسیر عمومی برای تخصیص نقش وجود ندارد. عملیات مالی از قواعد سرویس‌های فعلی عبور می‌کنند.

## APIهای متصل

مسیرها پس از پیشوند `/api/store-admin/` نوشته شده‌اند. APIهای فهرست به‌شکل `{count,next,previous,results}` با صفحهٔ ۲۵ ردیفی پاسخ می‌دهند. پارامترهای معمول `search`، `page` و `ordering` هستند. پاسخ خطا با ساختار استاندارد DRF شامل `detail` یا نام فیلد و خطای اعتبارسنجی است. مدل‌ها در OpenAPI موجود Django شناسایی می‌شوند و Scheme مربوط به JWT پنل ثبت شده است.

| مسیر | متد و مجوز | بدنه / پاسخ |
| --- | --- | --- |
| `login/`, `refresh/` | POST با اعتبار حساب یا Refresh پنل | اعتبار ورود یا `{refresh}`، پاسخ Access/Refresh به BFF |
| `session/` | GET، POST با نشست مدیر | نام و قابلیت‌ها؛ POST برای Blacklist کردن Refresh صاحب نشست |
| `dashboard/` | GET مدیر فعال | کارت‌ها بر اساس نقش، تجمیع Ledger و کارنامهٔ کالا و هنرمند برای نقش مالی |
| `users/`, `users/{id}/` | GET/POST/PATCH با `users` | حساب مشتری، وضعیت و موبایل تأییدشده؛ رمز اولیه فقط نوشتنی |
| `users/{id}/addresses/` | GET با `private` | نشانی ذخیره‌شده؛ مشاهده حسابرسی می‌شود |
| `artists/`, `stores/` | GET/POST/PATCH با `catalog` | پروفایل و دارایی تصویری، ارتباط مالک، وضعیت فروشگاه و تنظیمات ارسال |
| `products/`, `variants/`, `images/`, `categories/` | GET/POST/PATCH با `catalog` | کاتالوگ، ویژگی و SKU، موجودی، تصاویر Multipart و ترتیب و وضعیت دسته |
| `products/{id}/publication/` | POST با `catalog` | `{state}`، نشر فقط با دسته و فروشگاه فعال و SKU فعال |
| `products/{id}/changes/` | GET با `catalog` | تاریخچهٔ ثبت‌شدهٔ VariantChange |
| `orders/`, `orders/{id}/`, `orders/{id}/timeline/` | GET با `orders` | مشتری، پرداخت، مبلغ و اقلام، فیلتر تاریخ/وضعیت/پرداخت/هنرمند/فروشگاه/کاربر؛ Snapshot نشانی فقط با مجوز تحویل |
| `orders/{id}/note/` | POST با `shipping` | `{note}`، یادداشت داخلی |
| `orders/{id}/cancel/`, `orders/{id}/refund/` | POST با `refund` | عملیات سرویس معتبر روی سفارش؛ بازپرداخت فقط کیف پول طبق شرایط موجود |
| `shipping/`, `shipping/{id}/transition/` | GET/POST با `shipping` | مرسوله؛ `{state,tracking,metadata?}` |
| `returns/`, `returns/{id}/transition/`, `returns/{id}/evidence/` | GET/POST با `returns` و حسب عملیات `delivery` یا `refund` | وضعیت، اقلام و دلیل؛ `{state,restock?}`؛ مستند محافظت‌شده |
| `payments/`, `finance/` | GET با `finance` | پرداخت‌های مرتبط با سفارش فروشگاه و ردیف‌های Ledger؛ مرجع بانکی بدون اسرار درگاه |
| `commissions/`, `taxes/`, `seo/` | GET/POST با `settings`؛ SEO همچنین PATCH | افزودن نسخه سیاست با زمان اجرا یا ویرایش متادیتای صفحات فروشگاه |

## بازاستفاده و دامنهٔ باقی‌مانده

- API عمومی `artist-merchandise`، `artist-stores`، `orders`، `shipping` و `returns` همچنان برای جریان مشتری یا هنرمند استفاده می‌شوند. پنل از همان مدل‌ها، منطق مالی، ماشین حالت ارسال، مرجوعی و بازپرداخت کیف پول استفاده می‌کند. یادداشت‌های مدیریتی از Timeline عمومی مشتری فیلتر می‌شوند.
- دستهٔ غیرفعال در کاتالوگ، Sitemap و انتخاب خرید جدید نمایش داده نمی‌شود. مهاجرت `artist_merchandise.0006_category_active_position` به همهٔ ردیف‌های قبلی مقدار پیش‌فرض فعال و ترتیب صفر می‌دهد. سفارش‌های موجود Snapshot قبلی را حفظ می‌کنند.
- مدل هنرمند فاقد وضعیت تأیید مستقل و فیلد شبکه‌های اجتماعی عمومی است. وضعیت انتشار فروش از فعال‌بودن فروشگاه و انتشار محصول کنترل می‌شود. موبایل فقط از شمارهٔ تأییدشده نمایش داده می‌شود.
- مسیر `/forgot-password` به جریان موجود بازیابی رمز Milify هدایت می‌شود. تحویل ایمیل بازیابی در محیط مقصد بررسی نشده است. تاریخچهٔ Callback زیبال و بازپرداخت بانکی زیبال در این مرحله ارائه نشده‌اند. صفحه پرداخت از وضعیت ثبت‌شدهٔ Payment استفاده می‌کند. اعلان‌های پنل از صف عملیاتی واقعی ساخته می‌شوند و Inbox مجزا ندارند.

## فایل‌ها و استقرار

- جدید: `store_admin/{access,views,serializers,schema,urls,tests}.py`، برنامه `admin-frontend/` با Dockerfile مستقل، `deploy/admin.compose.yml` و `deploy/nginx-admin.conf.example`.
- تغییر: `backend/urls.py`، فایل‌های کاتالوگ و سرویس‌های مجوز ارسال/مرجوعی در `artist_merchandise/` و `seo/store.py`.
- Compose مستقل به Volumes یا سرویس‌های فروشگاه دست نمی‌زند. تنظیمات `ADMIN_ORIGIN=https://admin.milify.ir` و `MILIFY_API_ORIGIN=https://api.milify.ir` در زمان اجرا خوانده می‌شوند. سرویس روی پورت داخلی ۳۰۰۲ و Bind محلی مستقر می‌شود.
- برای انتشار، Backend و Migration را ابتدا در Staging بررسی کنید. فعال‌سازی Nginx و TLS در Production به دسترسی و تأیید محیط مقصد وابسته است. بررسی HTTPS از این محیط برای `/healthz` پاسخ ۵۰۳ داد. HTTPS زنده و منبع پاسخ تأیید نشده‌اند.

## نتایج آزمون

- ۴۴ تست Django روی PostgreSQL 17.12 و Redis 8.0.2 پاس شدند. پوشش پنل شامل ورود و Refresh، ابطال Refresh در خروج، قطع دسترسی پس از حذف نقش، جلوگیری از استفاده JWT عمومی، ثبت و ویرایش کاربر، اتصال هنرمند و فروشگاه، محصول، SKU، تصویر واقعی آزمایشی، انتشار، تاریخچهٔ موجودی، نشانی Snapshot، جداسازی یادداشت، عملیات ارسال و دسترسی مالی بود. تست‌های بازگشتی فروشگاه، زیبال، رویدادها، Listening Rooms، احراز هویت موبایل و SEO نیز اجرا شدند.
- Migration روی دیتابیس تازهٔ آزمایشی اعمال شد و `makemigrations --check --dry-run` تغییری گزارش نکرد.
- TypeScript و Production Build هر دو Frontend موفق بودند. شش تست HTTP فروشگاه در اتصال واقعی به Django آزمایشی پاس شدند.
- Dockerfile و Compose مستقل آماده‌اند. فایل Compose به‌صورت YAML اعتبارسنجی شد. Docker daemon و Nginx Production در این محیط برای Build کانتینر یا آزمون پیکربندی زنده در دسترس نبودند.
- Chromium ورود، دسترسی به ۱۲ مسیر در عرض‌های ۳۷۵ و ۱۴۴۰، ثبت دسته و خروج را بررسی کرد و خطای JavaScript یا اسکرول افقی مشاهده نشد. Health، رد Origin خارجی، رد درخواست بدون نشست و Redirect بازیابی رمز با درخواست HTTP محلی تأیید شدند.
