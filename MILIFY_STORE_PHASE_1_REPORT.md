# Milify Store — Phase 1

## معماری و وضعیت اولیه

Marketplace مرکزی از قبل کاتالوگ، فروشگاه هنرمند، قیمت و Variant، سبد، آدرس، Quote، سفارش، پرداخت Wallet، ارسال و Timeline داشت. Frontend موسیقی در frontend و Django مرکزی در همین مخزن بودند. Store مستقل وجود نداشت. اکنون Store در store-frontend است، با package.json و lockfile، Next.js App Router، TypeScript، Tailwind، RTK Query، فایل محیط، Dockerfile و تست‌های مستقل. Build و اجرا نیازی به frontend موسیقی یا وابستگی‌های آن ندارند. Frontend موسیقی تغییر نکرد.

## مسیرها و اتصال‌ها

| مسیر Store | داده و عملیات |
|---|---|
| / | دسته‌بندی‌ها و محصولات واقعی، بخش منتخب در دسته‌های موجود، فهرست صفحه‌بندی |
| /search/ و /category/{code}/ | جست‌وجوی نام کالا، هنرمند و دسته، پیشنهاد Header با debounce، بازهٔ قیمت، مرتب‌سازی و فیلتر موجودی |
| /product/{slug}-{id}/ | تصاویر، قیمت و موجودی SKU، انتخاب تعداد، مشخصات، افزودن به سبد و ادامهٔ خرید |
| /artist/{store-id}/ | پروفایل و محصولات Store، Follow/Unfollow با API مشترک Artist |
| /cart/ و /checkout/ | سبد Django، تغییر تعداد و حذف، Quote واقعی کل سبد، انتخاب یا ساخت آدرس و ثبت سفارش با request_key |
| /account/ | ثبت‌نام Djoser، ورود Django JWT، پروفایل، تغییر رمز و خروج |
| /account/addresses/ | فهرست، ساخت، ویرایش، حذف و انتخاب پیش‌فرض |
| /account/orders/ و /account/orders/{id}/ | تاریخچه، فاکتور، مرسوله، رهگیری، تاریخچه وضعیت و پرداخت Wallet |
| /account/transactions/ | موجودی و تراکنش‌های Wallet با صفحه‌بندی و لینک سفارش مرتبط |
| /sitemap.xml و /robots.txt | Sitemap فروشگاه و محرومیت مسیرهای خصوصی از crawl |
| /healthz | سلامت فرایند Store |

صفحات از APIهای موجود artist_merchandise، Artist Follow، Wallet، profile، users و jwt استفاده می‌کنند. Backend برای جست‌وجو و فیلتر واقعی کاتالوگ، تعداد موجود پس از رزرو، اطلاعات عمومی Artist و دادهٔ نمایش سبد توسعه یافت. Store checkout کل basket را از cart/checkout-items می‌خواند و از quote و snapshot Django برای مبلغ نهایی استفاده می‌کند. انتخاب پرداخت Wallet فقط در صورت اعلام ACTIVE توسط Backend نمایش داده می‌شود. قیمت و مالیات از مرورگر پذیرفته نمی‌شوند. مهمان برای تغییر سبد وارد حساب می‌شود. سبد مهمان محلی و ادغام آن پیاده نشده است.

## احراز هویت و امنیت

سرویس BFF هم‌مبدأ با allowlist مسیرهای API، JWT موجود Django را در Cookieهای host-only، HttpOnly و SameSite=Lax نگه می‌دارد. در HTTPS گزینه Secure فعال است. Refresh به Django ارسال می‌شود. هیچ JWT در localStorage قرار نمی‌گیرد. Origin روی درخواست‌های تغییر حالت کنترل می‌شود و Django مالکیت داده‌ها را بررسی می‌کند. Store از همان حساب مرکزی استفاده می‌کند و نشست مرورگر مستقل است. SSO میان زیردامنه‌ها فعال نیست. این معماری CORS مستقیم از مرورگر به دامنهٔ API را لازم ندارد.

## SEO

اپ موجود seo، نوع‌های STORE_PRODUCT، STORE_CATEGORY و STORE_ARTIST را در SEOPage پشتیبانی می‌کند. عنوان، توضیحات، canonical، Open Graph، Twitter و index/noindex قابل تنظیم‌اند. دادهٔ مرجع از کاتالوگ واقعی می‌آید. Sitemap موارد غیرفعال و noindex را کنار می‌گذارد. قیمت Offer از تومان به ریال IRR تبدیل می‌شود. امتیاز ساختگی یا AggregateRating بدون داده ارائه نمی‌شود. صفحات عمومی دادهٔ اولیه را سمت سرور می‌گیرند و کاتالوگ و مسیرهای خصوصی به‌شکل مستقل API واقعی دارند.

Migration جدید seo/0005_alter_seopage_page_type_and_more برای نوع محتوا و uniqueness است. Backend و دیتابیس همچنان مشترک‌اند.

## Deploy مستقل

store-frontend/README.md، .env.example و deploy/nginx-store.conf.example تنظیمات را ثبت می‌کنند. Store با Docker یا standalone روی 3001 اجرا می‌شود. در production، STORE_ORIGIN باید https://store.milify.ir و MILIFY_API_ORIGIN باید API عمومی یا نشانی داخلی مورد اعتماد Django باشد. DNS، TLS و نصب روی زیرساخت واقعی در این مرحله انجام نشدند. بررسی /healthz سلامت فرایند Store است و باید در کنار پایش Django استفاده شود.

## API Gap و محدودیت‌ها

- هیچ امتیاز، نظر، پرفروش‌ترین، قیمت ارسال پویا یا ETA قبل از خرید از Backend تأیید نشد. وضعیت ETA واقعی بعد از سفارش در صورت ثبت نمایش داده می‌شود. فیلتر مستقل Artist در صفحه دسته‌بندی، افزون بر جست‌وجو با نام Artist و صفحهٔ عمومی هر فروشنده، هنوز در UI ارائه نشده است.
- پرداخت خارجی Deferred است. فقط Wallet عملیاتی است. تاریخچهٔ مستقل intentهای بانکی/خطای پرداخت در حساب مشتری وجود ندارد. تراکنش‌های قطعی Wallet نمایش داده می‌شوند.
- لینک Stream یا Artist Studio برای هر Artist مشخص نشده و لینک ساختگی نمایش داده نمی‌شود. صفحات حقوقی فروشگاه و پیوند شبکه‌های اجتماعی تأییدشده هنوز محتوا ندارند.
- تصاویر واقعی با Next Image، نسبت ثابت و lazy loading رندر می‌شوند. تصاویر دامنه‌های بیرونی مستقیماً دریافت می‌شوند و تبدیل اندازه/CDN، آزمون Core Web Vitals و بررسی رسمی دسترس‌پذیری باقی هستند.

## تأیید نهایی

- npm run build و npm run typecheck برای پروژهٔ مستقل موفق بودند.
- Migration کامل PostgreSQL 17.12 با Redis موقت اجرا شد. هر ۴۶ تست Django در suiteهای SEO، Marketplace، Live Events، Listening Rooms، Subscription، Mobile Auth و Users موفق شدند. تست SEO از حذف محصول noindex از sitemap و عدم انتشار metadata محصول Draft اطمینان داد.
- ۳ تست HTTP پروژه Store روی Next.js و Django واقعی موفق شدند. سناریوی یکپارچهٔ مستقل هم JWT و Refresh، کوکی HttpOnly، Follow/Unfollow، سبد، Quote، آدرس، سفارش، پرداخت Wallet، فاکتور، رهگیری و ledger را با دادهٔ فیکسچر در DB موقت تأیید کرد.
- Chromium در ۳۲۰، ۳۹۰، ۷۶۸، ۱۴۴۰ و ۱۹۲۰ پیکسل ۸ مسیر را بررسی کرد و overflow افقی مشاهده نشد. ورود از فرم، افزودن از صفحه محصول، محاسبه فاکتور Checkout و مشاهده Timeline نیز در مرورگر موفق بودند. ثبت‌نام، تغییر رمز، همهٔ حالت‌های ویرایش آدرس و همهٔ صفحات دارای نشست در تمام عرض‌ها در Chromium آزمایش نشدند. دیتابیس و موجودی آزمایشی از production جدا بودند.
- git diff --check موفق شد و مسیر frontend موسیقی تغییر Git ندارد.
