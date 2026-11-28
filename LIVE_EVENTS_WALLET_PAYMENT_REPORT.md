# Milify Backend Phase 2 — Live Events, Wallet and Payment

## ممیزی مبنا

`accounts.UserListener` مدل کاربر است. مالکیت رویداد از رابطهٔ یک‌به‌یک `artists.Artist.user` تعیین می‌شود. `music.Songs` به Artist از طریق TrackArtist متصل است و این فاز تغییری در آن نمی‌دهد. JWT و مجوزهای DRF موجود استفاده می‌شوند. Django Admin برای مشاهدهٔ رکوردها و مدیریت کمیسیون استفاده می‌شود. Redis و Celery بررسی شدند. درستی ظرفیت به قفل PostgreSQL وابسته است و آزادشدن رزرو به اجرای job یا cache وابسته نیست. Compose از PostgreSQL 17 استفاده می‌کند.

Wallet، WalletTransaction و Payment از subscriptions بازاستفاده شدند. موجودی معتبر فعلی، balance ذخیره‌شده در Wallet است. سابقهٔ قدیمی از ابتدا از ledger بازسازی یا reconcile نشده است. برای خرید و Refund بلیت، تغییر موجودی و ثبت ledger در تراکنش واحد زیر lock انجام می‌شود. Wallet، Payment و WalletTransaction در Django Admin فقط خواندنی شدند. این محدودیت APIهای قانونی خرید اشتراک یا Beat را عوض نمی‌کند.

## مدل‌ها و وضعیت‌ها

- LiveEvent متعلق به Artist و شامل برنامهٔ زمانی، timezone، مکان، تصاویر، ظرفیت، قیمت، قوانین refund و لینک خصوصی آنلاین است.
- رویداد جدید Draft است. مالک یا Superuser می‌تواند Draft را ویرایش کند. انتشار و تغییر وضعیت فروش توسط Superuser از API انجام می‌شود. SOLD_OUT از ظرفیت آزاد صفر قابل تشخیص است. وضعیت فروش و بازهٔ زمان در رزرو هر دو بررسی می‌شوند.
- TicketOrder به User، LiveEvent و Payment موجود متصل است. رزرو حداکثر ۱۵ دقیقه و تا پایان فروش معتبر است. ظرفیت رزروهای منقضی در محاسبه آزاد می‌شود و وضعیت خواندنی EXPIRED نمایش داده می‌شود. قفل رویداد مانع رزرو بیش از ظرفیت است.
- Ticket برای هر صندلی یک UUID تصادفی دارد و فقط پس از خرید Wallet موفق صادر می‌شود. مالک Artist یا Superuser می‌تواند در بازهٔ برگزاری بلیت را یک بار مصرف کند.
- CommissionPolicy تاریخچهٔ افزایشی دارد. سهم دوم از ۱۰۰ منهای سهم Milify محاسبه می‌شود. مدیر با مجوز Superuser در Django Admin درصد، زمان شروع و توضیح را ثبت می‌کند. پیش‌فرض ۵۰٪ است. کل سفارش به تومان محاسبه و سهم Milify با Decimal به پایین تا تومان کامل گرد می‌شود. باقی‌مانده سهم Artist است. درصد و هر دو مبلغ در زمان خرید snapshot می‌شوند.
- بازپرداخت کامل Wallet فقط با Superuser، بلیت مصرف‌نشده و رعایت زمان refund قابل انجام است. رویداد لغوشده نیز قابل refund است. وضعیت REFUNDED مبلغ snapshot را برای تاریخچه حفظ می‌کند و سفارش از درآمد خالص خارج می‌شود. پرداخت سهم Artist و تسویهٔ بانکی انجام نمی‌شود.
- FinanceAudit کاربر، مرجع، زمان و عملیات رزرو، لغو، خرید، Refund، ثبت intent، تغییر کمیسیون و اعتبارسنجی ورودی را نگه می‌دارد.

## API

| روش و مسیر | کاربرد |
|---|---|
| GET /api/live-events/ و GET /api/live-events/{id}/ | فهرست صفحه‌بندی و جزئیات رویداد، ظرفیت باقی‌مانده و تعداد فروخته‌شده |
| POST /api/live-events/ و PATCH /api/live-events/{id}/ | ایجاد توسط Artist و ویرایش Draft |
| POST /api/live-events/{id}/state/ | تغییر وضعیت توسط Superuser. بدنه نمونه `{"state":"PUBLISHED"}` |
| POST /api/live-events/{id}/reserve/ | `{"quantity":2,"request_key":"<uuid>"}` |
| GET /api/tickets/ و GET /api/tickets/{id}/ | سفارش‌های صاحب JWT و بلیت‌های معتبر همان حساب |
| POST /api/tickets/{id}/pay-wallet/ | پرداخت از موجودی، ثبت مالی و صدور بلیت در یک تراکنش |
| POST /api/tickets/{id}/pay-bank/ | ایجاد Payment Pending و پاسخ 202 با checkout خالی |
| POST /api/tickets/{id}/cancel/ | لغو رزرو پرداخت‌نشده |
| POST /api/tickets/{id}/refund/ | بازپرداخت کامل Wallet توسط Superuser |
| POST /api/tickets/redeem/{token}/ | استفادهٔ یک‌باره از بلیت |
| GET /api/tickets/{id}/online-entry/ | لینک خصوصی رویداد برای خریدار، در زمان رویداد |
| GET /api/wallet/ و GET /api/wallet/transactions/ | موجودی و تاریخچهٔ صفحه‌بندی‌شدهٔ صاحب حساب |
| POST /api/wallet/top-up/ | `{"amount":100000,"request_key":"<uuid>"}`، پاسخ 202 |
| POST /api/payments/callback/ | 503 و gateway_deferred |
| GET /api/live-event-revenue/ | گزارش خالص سفارش‌های PAID، مالک Artist فقط سهم رویدادهای خود و Superuser همه را می‌بیند |

## درگاه بانکی و محدودیت‌های عملیاتی

درگاه واقعی در repo پیدا نشد. قرارداد PaymentProvider در `live_events/payments.py` درخواست checkout و پاسخ verification را جدا می‌کند. intent از مدل Payment فعلی استفاده می‌کند. شارژ موفق، پرداخت بانکی بلیت و Refund بانکی Deferred هستند. هیچ کلید، redirect، یا callback موفق ساختگی وجود ندارد. یک سفارش با intent بانکی فعال از Wallet پرداخت نمی‌شود و کاربر برای تغییر روش می‌تواند رزرو قبلی را لغو کند. callback تکراری در این وضعیت همواره 503 می‌دهد. idempotency تسویهٔ بانکی پس از اتصال provider باید با reference یکتا و تراکنش واقعی بررسی شود.

در اتصال آینده، پس از تأیید Provider و مشخص‌شدن واحد مبلغ، نتیجه باید مستقیماً از Provider احراز و شناسه، مبلغ و reference با Payment قفل‌شده تطبیق داده شود. پرداخت بعد از پایان رزرو نیاز به مسیر reconciliation یا refund دارد تا ظرفیت منقضی دوباره فروخته نشود. لینک آنلاین در زمان اجرای رویداد محدود به خریدار است ولی پس از دریافت یک URL مشترک قابل اشتراک است. محدودیت پخش و صدور لینک کوتاه‌عمر به سرویس استریم نیاز دارد.

مدیریت تغییر وضعیت رویداد و Refund از API مدیر انجام می‌شود. Django Admin مشاهدهٔ رویداد، سفارش، بلیت، کیف پول و audit و افزودن سیاست کمیسیون را دارد. دکمه‌های تأیید/رد و Refund در خود Admin و گردش کار مستقل تسویهٔ Artist در این نسخه موجود نیستند. گزارش درآمد از snapshot سفارش‌ها استخراج می‌شود و جدول تسویهٔ بانکی ندارد.

## Migration و آزمون

Migrationهای جدید `live_events/0001_initial` و `subscriptions/0014_payment_purpose_payment_request_key_and_more` هستند. Migrationهای تاریخی تغییر نکردند. schema آزمایشی PostgreSQL 16.2 از مدل‌ها با حذف trigram index ساخته شد. Redis واقعی موقت برای مجموعهٔ رگرسیون استفاده شد. این محیط جایگزین اجرای Migration روی PostgreSQL 17 با pg_trgm نیست. CLI خشک Migration برای چهار app و diff بررسی شدند. هیچ دادهٔ عملیاتی استفاده نشد.

۳۴ تست Django پاس شدند. ۸ تست جدید موارد مالکیت، انتشار و پایان فروش، آزادشدن رزرو منقضی، رقابت آخرین صندلی، پرداخت Wallet و تکرار، تغییر مبنای کمیسیون و snapshot، refund و گزارش خالص، مجوز تغییر کمیسیون در Admin، رقابت دو برداشت، مصرف یک‌باره و بسته بودن callback بانکی را پوشش می‌دهند. مسیر موفق شارژ بانکی و خرید بانکی به Provider واقعی نیاز دارد و آزموده نشده است.
