# Milify Backend — Pre-Refactor Stability Audit

## Baseline

شاخه `main`، آخرین کامیت `a23bd1d` با عنوان `feat: integrate Milify APIs and verify core flows`. پیاده‌سازی Phase 1.1 هنوز در working tree است. فایل‌های زیرساخت ASGI و nginx، subscriptions و app اتاق‌ها جزو تغییرات پیشین‌اند. خروجی QA نیز untracked است. تنها تغییر این ممیزی همین گزارش است. تست‌ها با پایگاه داده و Redis موقت اجرا شدند.

## تست‌های موجود

فرمان `manage.py test listening_rooms subscriptions --noinput` مجدداً با PostgreSQL 16.2 و Redis واقعی موقت اجرا شد. **۱۱ تست پاس شدند، بدون skip**. تنظیمات آزمایشی جداول را از مدل‌ها ساختند و ایندکس‌های trigram را کنار گذاشتند. این اجرا زنجیرهٔ Migrationها را تأیید نمی‌کند.

| تست | پوشش اثبات‌شده |
|---|---|
| `listening_rooms/tests.py:94` Duo | ساخت با اشتراک آزمایشی معتبر، ظرفیت ۲ شامل میزبان، دعوت قابل مشاهده برای گیرنده، منع صندلی سوم و اتاق دوم |
| `listening_rooms/tests.py:97` Family | ظرفیت ۶، پنج مهمان و رد مهمان ششم |
| `listening_rooms/tests.py:100` Expiry | رد ساخت بدون اشتراک، پنهان شدن اتاق منقضی و رد فرمان پخش |
| `listening_rooms/tests.py:109` Pending | ۲۰۲ برای هر دو پلن، مبلغ و مدت، استفاده مجدد از Payment Pending، عدم فعال‌سازی یا ایجاد Wallet |
| `listening_rooms/tests.py:127` Permissions and playback | JWT واقعی صادرشده برای حساب آزمایشی، منع مشاهده و مصرف دعوت توسط عضو نامرتبط، مصرف یک‌بارهٔ دعوت، منع تغییر پخش و بستن برای مهمان، رد ترک منتشرنشده، صف، حذف، play/pause/seek/resume/next، دریافت ترک برای عضو، خروج و بستن |
| `listening_rooms/tests.py:163` Premium | رد افزودن ترک تأییدشدهٔ Premium برای حساب بدون دسترسی |
| `listening_rooms/tests.py:175` Renewal | ایجاد اتاق Family پس از انقضای اتاق Duo و تمدید entitlement |
| `listening_rooms/tests.py:186` Race | دو درخواست روی اتصال‌های DB مستقل برای یک صندلی. نتیجه یک ۲۰۰ و یک ۴۰۰ |
| `listening_rooms/tests.py:204` WebSocket | رد کاربر غیرعضو و Origin نامعتبر، پذیرش دو عضو، snapshot اولیه، انتشار صف و وضعیت play به هر دو، قطع دسترسی عضو بعد از خروج |
| `subscriptions/tests.py:22` Purchase repeat | خرید مجدد در حضور اشتراک فعال کیف پول را دوباره کم نمی‌کند |
| `subscriptions/tests.py:34` Invalid plan | UUID نامعتبر پاسخ ۴۰۰ می‌گیرد |

هنوز پوشش کامل برای کوکی و CSRF اتاق‌ها، JWT منقضی حین اتصال، Redis outage/reconnect واقعی، حضور یک کاربر در دو اتاق تحت رقابت، هم‌زمانی close/join و purchase، تغییر دسترسی Premium حین پخش، سنجش drift صدا روی دستگاه‌ها، آزمون بار و انتشار چند worker وجود ندارد. suite فوق کل Backend را اجرا نمی‌کند. Schema OpenAPI تولید شد و diagnostics موجود سایر Viewها در آن گزارش شده‌اند.

## Migration و PostgreSQL

هدف اعلام‌شده در `docker-compose.yml:51` برابر PostgreSQL 17 است. نسخهٔ دقیق سرور عملیاتی از workspace قابل احراز نیست. توابع `TrigramSimilarity` در `music/views.py:452–508` به pg_trgm متکی‌اند. `SearchVector` و `SearchRank` قابلیت‌های جداگانهٔ full-text خود PostgreSQL هستند. ایندکس‌های عنوان آهنگ و نام هنرمند به GIN و operator class‌ `gin_trgm_ops` نیاز دارند.

- `artists/migrations/0006_remove_artist_artists_art_artistn_76b678_gin_and_more.py:17–24` افزونه و ایندکس هنرمند را تعریف می‌کند.
- `music/migrations/0028_auto_20260509_0853.py:15` از TrigramExtension استفاده می‌کند. `0029_auto_20260509_1100.py:13` همان نصب را دوباره از راه SQL اعلام می‌کند و reverse SQL ندارد. `0030_songs_song_title_trgm.py:17` ایندکس GIN را می‌سازد. اهمیت متوسط و ریسک اصلاح تاریخچه زیاد است. وضعیت reverse فقط در محیط مصرف‌نشدنی بررسی شود. هر اصلاح آتی با Migration جدید و پس از تأیید.
- `subscriptions/migrations/0013_listening_plans.py` فیلد ظرفیت و دو seed با UUID ثابت اضافه می‌کند. `listening_rooms/migrations/0001_initial.py:14–18` به migration اشتراک، مدل کاربر و آخرین migration موسیقی وابسته است.

افزونه باید در build یا بسته‌های **خود سرور** نصب شده باشد. به DB تست متصل شوید و در همان DB با نقش مجاز دستورها را اجرا کنید. pg_trgm افزونهٔ trusted است و نقش دارای CREATE روی DB می‌تواند آن را نصب کند. نقش برنامهٔ production می‌تواند جدا از نقش Migration باشد. [مستندات pg_trgm](https://www.postgresql.org/docs/17/pgtrgm.html) · [CREATE EXTENSION](https://www.postgresql.org/docs/17/sql-createextension.html)

```sql
SHOW server_version;
SELECT name, default_version, installed_version
FROM pg_available_extensions WHERE name = 'pg_trgm';
CREATE EXTENSION IF NOT EXISTS pg_trgm;
SELECT extname, extversion FROM pg_extension WHERE extname = 'pg_trgm';
```

روی PostgreSQL موقت 16.2 تلاش اجرای زنجیره کامل به خطای فایل مفقود `pg_trgm.control` خورد. Docker یا Podman در دسترس نبود و دریافت سورس PostgreSQL 17 نیز timeout شد. **Migration سرتاسری روی PostgreSQL 17 باز است.** در محیط مستقل PostgreSQL 17، دو سناریو اجرا شود. اول DB خالی با extension موجود در بسته سرور و بدون نصب اولیهٔ extension در DB برای بررسی bootstrap تاریخی. دوم clone آزمایشی از schema پیش از فاز، اجرای `migrate --plan`، سپس `migrate --noinput`، بررسی seedها و ایندکس‌ها و اجرای تست‌ها با Redis جدا. اگر نقش migration اجازه نصب افزونه ندارد، provisioning آن را قبل از migration در همان DB انجام دهد. داده یا آدرس production برای این تست به کار نرود.

## نقشهٔ اجزا و مرزها

| بخش | مسئولیت و ارتباط |
|---|---|
| backend | settings و URLconf، DRF، JWT، ASGI HTTP/WebSocket، cache و ذخیره‌سازی |
| users، accounts | کاربر واقعی UserListener، JWT/Google/Djoser، پروفایل و اعلان. اعلان‌ها به signal های Artist/Album/Songs گوش می‌دهند |
| artists، music | Artist و Follow، آلبوم، جست‌وجو، Songs، TrackArtist، پلی‌لیست، Shorts و ثبت پخش. Serializer پخش به قوانین اشتراک و storage وابسته است |
| songsview، recentlyplayed | ثبت view و history با FK به Songs و کاربر. باید معنای آن‌ها در کنار SongListen روشن باشد |
| subscriptions | Plan، Subscription، Wallet، Payment و دسترسی آهنگ مختص هنرمند. اتاق‌ها و Beat Marketplace به بخش‌هایی از آن وابسته‌اند |
| music_producer | Beat، License، خرید و استریم خرید. در خرید از Wallet و ledger استفاده می‌کند |
| ads | مدل کمپین، آگهی، Impression/Click، billing و API مدیریت |
| listening_rooms | entitlement و قفل عضویت، صف، playback، دعوت و Channels. اپ مصرف‌کنندهٔ Subscription، Songs و JWT |
| recommendations، ml-service | تولید پیشنهاد، ranking و fallback، cache و سرویس جدا. APIهای پخش و کاوش مصرف‌کننده‌اند |
| seo | metadata و sitemap از Artist و Songs |
| analytics، ai_agent | اجزای کمکی و مدل‌های job ورود داده. وجود کد به معنی اتصال Route عمومی نیست |

## یافته‌های قابل اقدام

«ریسک تغییر» ریسک اعمال اصلاح بر رفتار موجود است. رفتارهای زیر از سورس استنباط شده‌اند مگر آزمون ذکر شده باشد. موارد مجوز روی سرویس عملیاتی بازتولید نشده‌اند.

| محل | مشکل و شواهد | اهمیت | ریسک تغییر | اقدام پیشنهادی و وابستگی |
|---|---|---|---|---|
| `artists/views.py:112–127`، `artists/urls.py` و `artists/serializers.py:106–135` | مسیرهای ایجاد و ویرایش پروفایل Artist دارای AllowAny یا مجوز ضمنی‌اند. در View بررسی مالکیت صریح دیده نشد | بحرانی | زیاد | ابتدا تست ناشناس/مالک/غیرمالک/staff را روی URL نهایی بنویسید. سپس permission مرکزی همراه با محدودکردن queryset و فیلدهای قابل نوشتن. وابسته به UserListener، فرآیند ساخت پروفایل و مصرف‌کنندگان Artist API |
| `songsview/views.py:16–59` | queryset پیش‌فرض همهٔ Viewهاست و scope مالکیت صریح ندارد. create برای Song از get مستقیم استفاده می‌کند. مسیر delete دستی با متد destroy روتر نیاز به بررسی دارد | زیاد | متوسط | ماتریس verb و مالکیت با دو حساب محلی. سپس scope یا مدل عمومی شمارنده و رفتار ۴۰۴. وابسته به APIهای آمار و Songs |
| `music/views.py:657–678` و `music/models.py:206` | افزودن پلی‌لیست از الگوی exists → count → create استفاده می‌کند. رقابت می‌تواند validation را دور بزند و حذف میانی می‌تواند position برابر بسازد | زیاد | متوسط | قرارداد ترتیب را با تست قفل والد و constraint تثبیت کنید. پیش از constraint دادهٔ موجود بررسی شود. وابسته به Playlist API و ترتیب Frontend |
| `music/views.py:725–744` و `artists/views.py:155–177` | toggle پسندیدن و دنبال‌کردن نسبت به retry ذاتاً غیر idempotent است. ثبت موازی Like با unique constraint می‌تواند خطا بدهد | متوسط | زیاد | تست retry و رقابت، بعد عملیات set-state سازگار با مصرف‌کننده. به شمارنده، اعلان‌ها و cache وابسته است |
| `subscriptions/views.py:583–886,1012–1248` و `music_producer/views.py:663–1111` | مسیرهای مالی بزرگ با lockها، debit و ثبت رویداد آمیخته‌اند. الگوی wallet purchase در چند دامنه تکرار شده و ترتیب اخذ قفل باید مستند شود | زیاد | زیاد | تست invariant موجودی، rollback، precision، idempotency و lock order برای هر مسیر. استخراج تدریجی service پس از تثبیت قرارداد. وابسته به WalletTransaction، Payment، BeatPurchase و PlatformRevenue |
| `subscriptions/models.py:193–207`، `accounts/models.py:89–96`، `subscriptions/views.py:971–1009` و `listening_rooms/services.py:23–33` | اعتبار اشتراک در چند محل محاسبه می‌شود. معیار شروع در اتاق لحاظ می‌شود و در چند query پلتفرم فقط status و expiry آمده | زیاد | زیاد | تست future start، پایان دقیق و cancellation و سپس تعریف predicate مشترک. وابسته به entitlement خرید، نمایش Ads و پروفایل |
| `accounts/signals.py:1–13` و `subscriptions/signals.py:1–50` | دو تعریف ایجاد Wallet دیده می‌شود. import مدل در هر دو با مکان فعلی مدل‌ها هم‌خوانی ندارد و `apps.py` آنها را ثبت نمی‌کند. cache write در signal به commit مقید نشده | متوسط | زیاد | اول مسیر واقعی ساخت حساب و wallet lazy را ثبت کنید. حذف کد مرده یا ثبت یک handler پس از تست، و cache write پس از commit. وابسته به accounts، Google login و پرداخت |
| `music/views.py:452–605`، `artists/serializers.py:137–179` و `music/serializers.py:129–184` | جست‌وجو و serialization روابط و aggregation پرکار دارند. فراخوانی قاعده Premium برای هر ترک و nested access ریسک N+1 دارد. هزینه با داده واقعی اندازه‌گیری نشده | متوسط | متوسط | بودجهٔ query، EXPLAIN ANALYZE روی دادهٔ تست و prefetch کنترل‌شده. وابسته به pg_trgm، SongPlayerSerializer، Explore و Artist API |
| `music/models.py:62–176,430–609`، `music/services/recommendation.py:604–800` و `music/signals.py:10+` | مدل‌های آهنگ و تعامل علاوه بر داده، متریک، تاریخچه و منطق رفتار را حمل می‌کنند. mutation، signal و Redis در مسیر واحد پخش قرار دارند | زیاد | زیاد | ترسیم منابع حقیقت پخش و شمارنده‌ها و تست DB هنگام rollback / Redis outage. استخراج write service با حفظ داده و ترتیب event. وابسته به recommendations، recentlyplayed و analytics |
| `accounts/notifications/signals.py:11–95` | ایجاد Artist، Album یا Songs از مسیر signal به اعلان پیوند می‌خورد. ترتیب ساخت رابطه‌های آهنگ و commit می‌تواند مخاطبان اعلان را تغییر دهد | متوسط | متوسط | تست import گروهی و ساخت آهنگ با TrackArtist و زمان dispatch. وابسته به NotificationService و پخش آثار |
| `users/views.py:38–262,285–337` و `users/authentication.py:7–27` | ورود Google، ایجاد حساب، refresh و کوکی چند مسیر دارند. سطح پوشش رفتار CSRF و تنظیمات cookie بین مسیرها کامل نیست | زیاد | زیاد | fixture قراردادهای header/cookie، refresh rotation، logout و CSRF. تثبیت helper مشترک بعد از تست. وابسته به Djoser و Next.js proxy |
| `ads/views.py:152–223` و `ads/billing.py:14+` | مشاهده کامل ویدئو از progress ارسالی کلاینت استنتاج می‌شود. دو مسیر billing و event بر budget مشترک اثر دارند. قفل‌ها وجود دارند و مقاومت در برابر الگوهای غیرعادی اندازه‌گیری نشده | زیاد | زیاد | تست تطابق event، rate-limit، idempotency و مرز بودجه هم‌زمان. وابسته به Campaign و پرداخت تبلیغات |
| `listening_rooms/consumers.py:16–100` و `listening_rooms/services.py:83–94` | WebSocket برای هر عضو JWT و DB و snapshot را دوباره می‌خواند. خطای Redis بعد از commit ثبت می‌شود و وضعیت با snapshot دوره‌ای جبران می‌گردد. بار و احیای چند worker آزموده نشده | متوسط | متوسط | اندازه‌گیری query و latency در Fan-out و تست قطع Redis. snapshot خصوصی را تحت همان مجوز نگه دارید. وابسته به Channels، Redis و PostgreSQL |
| `listening_rooms/payments.py:17–33` | پرداخت Pending با قفل کاربر و مبلغ ثبت می‌شود. درگاه و گذار تأییدشده هنوز Deferred است و مبلغ جدید می‌تواند رکورد Pending دیگری ایجاد کند | متوسط | زیاد | قبل از اتصال بانک، expiry، محدودیت intent، شناسه یکتای provider، snapshot مبلغ و تست callback تکراری تعریف شود. وابسته به Payment و Subscription |
| `recommendations/services/ml/fallback.py:7–28,192–205`، `backend/settings.py:184–190,243–246` | مسیر ranking و fallback به Redis و سرویس بیرونی متکی است. کلیدها و TTL جدا هستند. پوشش رفتار هنگام timeout، cold cache و تغییر نسخه مدل در این ممیزی تأیید نشد | متوسط | متوسط | ساخت ماتریس cache scope، timeout budget و load test. وابسته به music، recentlyplayed و ml-service |
| `seo/views.py:13–95` | sitemap و metadata از کاتالوگ خوانده می‌شوند. حجم پاسخ و اثر خطای SEO در صفحهٔ اصلی اندازه‌گیری نشده | کم | کم | بودجه اندازه و بررسی scope انتشار با کاتالوگ تست. وابسته به ArtistSEO، SongSEO و crawler |
| `backend/urls.py:39–74` و `ai_agent/models.py:3–31` | URLconf چند اپ را زیر یک prefix جمع می‌کند و کد کمکی را نمی‌توان از روی وجود مدل به API عملیاتی نسبت داد. diagnostics تولید Schema برای endpointهای قدیمی زیاد است | متوسط | زیاد | snapshot قرارداد route/schema و فهرست مصرف‌کنندگان پیش از جابه‌جایی یا حذف. وابسته به همه clients و CI |

## ترتیب پیشنهادی Refactor

1. تثبیت نقطهٔ مبنا با اجرای کامل Migration روی PostgreSQL 17، Redis جدا، فیکسچر مالکیت و ثبت snapshot OpenAPI. توقف اگر bootstrap یا upgrade خطا داد.
2. پس از تأیید، اول مسیرهای write و مالکیت Artist و SongsView با تغییر کوچک و تست abuse از طریق حساب آزمایشی. تضادهای قرارداد را پیش از تغییر API ثبت کنید.
3. تثبیت قواعد مالی، زمان اشتراک، ترتیب قفل و rollback. سپس استخراج یک جریان خرید در هر PR و کنترل تطابق ledger قبل و بعد.
4. اصلاح هم‌زمانی پلی‌لیست و toggleها پس از بررسی داده و قرارداد کلاینت. سپس اصلاح queryها فقط با بودجه و مقایسه برنامهٔ اجرا.
5. بهبود observability و تست خطای Redis و WebSocket، سپس منظم‌کردن signalها و ماژول‌های بزرگ در تغییرات کوچک. Artist Dashboard خارج از محدوده است. هر مرحله با تست و تأیید مستقل آغاز شود.
