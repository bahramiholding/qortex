# کورتکس پلاس — v8.2 (رفع خطاهای گزارش تشخیصی سرور، ۲۹ آبان ۱۴۰۵)

## زنجیرهٔ خطا روی سرور

همهٔ نشانه‌ها از دو خطای کد بود؛ بقیه پیامد آن‌ها بودند:

```
api  ← مهاجرت 024 کرش می‌کرد (و پشتش 027)  ──►  ری‌استارت بی‌پایان (~۳۵۷۷ بار)
     ├─► worker و beat منتظر «healthy» شدن api ماندند  ──►  Created، هرگز اجرا نشدند
     └─► Caddy به api نمی‌رسید  ──►  GET /api/v1/auth/captcha = 502
budget ← alembic پکیج budget_svc را پیدا نمی‌کرد  ──►  ری‌استارت بی‌پایان (~۳۶۳۴ بار)
web    ← Next.js روی IP کانتینر گوش می‌داد  ──►  healthcheck ناموفق (روی سرور دستی رفع شده بود)
```

## رفع‌ها

| # | سرویس | خطا | علت ریشه‌ای | رفع |
|---|-------|-----|-------------|-----|
| ۱ | api | `PostgresSyntaxError: cannot insert multiple commands into a prepared statement` | مهاجرت `024_plus_row_level_security` دو `CREATE OR REPLACE FUNCTION` (`qx_tenant_ok` و `qx_current_user`) را در یک `op.execute()` داشت. asyncpg هر دستور را prepared می‌فرستد و PostgreSQL در آن فقط یک فرمان می‌پذیرد. چون همهٔ مهاجرت‌ها در یک تراکنش‌اند، ۰۰۱ تا ۰۲۳ هم برمی‌گشتند و هر ری‌استارت از صفر شروع می‌کرد. | هر تابع در یک `op.execute` جدا. همهٔ مهاجرت‌ها و کل کد پایتون برای موارد مشابه بررسی شد: مورد دیگری نبود. |
| ۲ | api | `relation "terms_acceptances" already exists` (در گزارش نیست) | **پس از رفع ۱ پیدا شد** و api را دوباره از کار می‌انداخت: مهاجرت `013_tenancy` جدولی با همین نام ولی با طرح قدیمی ساخته بود و `027_plus_terms_acceptance` همان را دوباره می‌ساخت. | ۰۲۷ جدول قدیمی را با نام `terms_acceptances_legacy_013` نگه می‌دارد (همراه با تغییر نام کلید اصلی و کلیدهای خارجی‌اش، تا جدول تازه دقیقاً همان نام‌های طرح اصلی را بگیرد)، جدول تازه را می‌سازد و پذیرش‌های قدیمی را منتقل می‌کند. downgrade جدول قدیمی را دقیقاً به حالت پیشین برمی‌گرداند. |
| ۳ | budget | `ModuleNotFoundError: No module named 'budget_svc'` در `alembic/env.py` خط ۹ | `services/budget/alembic.ini` برخلاف هسته `prepend_sys_path` نداشت. فرمان `alembic` (`/usr/local/bin/alembic`) پوشهٔ جاری `/app` را در مسیر import پایتون نمی‌گذارد. | سه لایهٔ مستقل که هر کدام به‌تنهایی کافی است: `prepend_sys_path = .` در `alembic.ini`؛ افزودن ریشهٔ سرویس به `sys.path` در `env.py`؛ `ENV PYTHONPATH=/app` در `Dockerfile` (و در `docker-entrypoint.sh`). |
| ۴ | web | healthcheck با `ECONNREFUSED` | Docker متغیر `HOSTNAME` را برابر شناسهٔ کانتینر می‌گذارد و `server.js` در Next.js standalone روی همان IP گوش می‌داد. | `ENV HOSTNAME=0.0.0.0` در مرحلهٔ runner فایل `frontend/Dockerfile` و در `docker-compose.prod.yml`. healthcheck هم روی `127.0.0.1` است. |
| ۵ | کپچا | `502` | پیامد ۱ و ۲: Caddy به api نمی‌رسید. خود کد کپچا سالم بود. | با رفع ۱ و ۲ برطرف شد. نکتهٔ جانبی: ورودی کپچا ارقام عربی (٠-٩) بعضی صفحه‌کلیدهای گوشی را پاک می‌کرد؛ حالا پذیرفته می‌شوند. |
| ۶ | api | خطای پنهان: `ImportError: async_session_maker` | `app/services/tenant_service.py` نامی را import می‌کرد که وجود ندارد. فقط با `TENANCY_ENABLED=true` رخ می‌داد. | به `AsyncSessionLocal` اشاره می‌کند. |

## پیشگیری از تکرار

- `backend/tests_predeploy/test_v82_deploy.py` با ۱۴ آزمون. همهٔ خطاهای بالا را می‌گیرد: روی v8.1 یازده آزمون شکست می‌خورد و روی v8.2 همه سبزند.
- CI (`.github/workflows/ci.yml`) کار تازهٔ **migrations** دارد. این کار مهاجرت‌های هسته و بودجه را با همان تصویرهای تولید و asyncpg روی PostgreSQL 16 واقعی اجرا می‌کند (upgrade، downgrade و دوباره upgrade). سپس api را بالا می‌آورد و `/health` و `/api/v1/auth/captcha` را می‌سنجد. تا این کار سبز نشود، استقرار خودکار انجام نمی‌شود.

## آزمون‌های انجام‌شده روی این نسخه

همه روی PostgreSQL 16 واقعی و با همان پروتکل prepared statement که asyncpg به کار می‌برد:

1. v8.1 همان خطای سرور را بازتولید کرد: ۰۰۱ تا ۰۲۳ موفق، سپس ۰۲۴ با `cannot insert multiple commands…`. بعد از rollback هیچ جدولی باقی نماند.
2. v8.2 روی پایگاه دادهٔ خالی: هسته از ۰۰۱ تا ۰۳۱ (۶۵۵ دستور) و بودجه از ۰۲۲ تا ۰۲۷ (۲۵۱ دستور) commit شد.
3. شِمای ساخته‌شده با مدل‌های ORM هر دو سرویس (۶۳ و ۲۰ جدول) یکی است.
4. ارتقای پایگاه دادهٔ دارای داده از ۰۲۳ به آخرین نسخه: بازگشت سرمایه به سال تبدیل شد، رمز ۲FA رمزنگاری شد و پذیرش قوانین قدیمی منتقل شد.
5. مسیر downgrade تا base و upgrade دوباره برای هر دو سرویس آزموده شد.
6. RLS با نقش `qortex_app` (گام ۵ `install.sh`) کار می‌کند. هر سازمان فقط دادهٔ خودش را می‌بیند، ناظر فعال طرح مربوط را می‌بیند و نوشتن برای سازمان دیگر رد می‌شود (`42501`).
7. `env.py` بودجه در همان شرایط اسکریپت `alembic` کار می‌کند. نسخهٔ قبلی همان `No module named 'budget_svc'` سرور را بازتولید کرد.
8. کپچا: ۲۰۰۰ بار صدور و سنجش با ارقام لاتین، فارسی و عربی موفق بود. پاسخ غلط، توکن منقضی و توکن خراب رد شدند.
9. مجموعهٔ آزمون پروژه: ۲۳۴ آزمون موفق. یک آزمون اجرا نشد، چون `pydantic_settings` فقط در محیط آزمون نصب نبود.
10. ساختار کامل دیتابیس v8.2 با ساختاری که v8.1 قرار بود بسازد یکی است؛ تنها فرق، جدول جداگانهٔ `terms_acceptances_legacy_013` است. توابع RLS هم طبق `pg_get_functiondef` عیناً همان‌اند.
11. هر رفع جداگانه آزموده شد: برگرداندن فقط همان رفع، خطای اصلی را دوباره ظاهر می‌کند.
12. مهاجرت‌ها و آزمون‌های تازه با Python 3.12 (نسخهٔ کانتینرها) هم اجرا شدند؛ `docker compose config` و اسکنر رمز CI هم روی این نسخه موفق‌اند.

## استقرار روی سرور

```bash
command -v unzip >/dev/null || apt-get install -y unzip
cd /opt
cp -a qortex-plus qortex-plus.bak-$(date +%F)     # پشتیبان پوشهٔ فعلی (همراه .envها)
unzip -o qortex-plus-v8.2.zip -d /opt             # فایل zip در /opt باشد؛ .envها در zip نیستند و دست نمی‌خورند
cd /opt/qortex-plus
sudo bash install.sh qortexai.ir                  # بی‌خطر برای اجرای دوباره؛ رمزهای موجود حفظ می‌شوند
```

اجرای قبلی `install.sh` در «منتظر سالم شدن api» متوقف شده بود. پس گام‌های ۵ (نقش `qortex_app` و فعال‌شدن واقعی RLS) و ۶ (ساخت حساب سوپرادمین) هیچ‌وقت اجرا نشده بودند. این بار اجرا می‌شوند و گام ۶ ایمیل و رمز مدیر را می‌پرسد.

بررسی پس از استقرار:

```bash
docker compose -f docker-compose.prod.yml ps            # api، budget و web سالم (healthy)؛ worker و beat در حال اجرا
docker compose -f docker-compose.prod.yml logs --tail 40 api budget
curl -s https://qortexai.ir/api/v1/health
curl -s https://qortexai.ir/api/v1/auth/captcha          # {"token": "...", "question": "۷ + ۳ = ؟", ...}
```

تغییری که روی سرور دستی در `docker-compose.prod.yml` داده شده بود (`HOSTNAME`) در همین نسخه هست و با جایگزینی فایل از بین نمی‌رود.
