# کورتکس پلاس — Qortex Plus

سامانهٔ SaaS تدوین طرح تجاری و بودجهٔ سالانه، با سایت معرفی، پنل سازمان‌ها و پنل سوپرادمین.

## ساختار (مونوریپو — پلن بازسازی، `docs/restructure-plan.md`)

| پوشه | چیست |
| --- | --- |
| `apps/api/` | API هسته (FastAPI، PostgreSQL، Redis، Celery)، مهاجرت‌های Alembic و آزمون‌های `tests_predeploy` |
| `apps/budget/` | سرویس بودجهٔ سالانه با پایگاه جدای `qortex_budget` (در فاز ۳ ماژول درون‌فرایندی API می‌شود) |
| `apps/panel/` | سایت معرفی و کنسول (Next.js 15؛ در فاز ۵ به `landing` و `panel` جدا می‌شود) |
| `packages/qortex-core/` | کد مشترک پایتون (اسکلت؛ فاز ۲) |
| `packages/api-client/` | انواع TypeScript تولیدشده از OpenAPI (اسکلت) |
| `infra/compose/` | `docker-compose.prod.yml` (همیشه با `--project-directory .` از ریشه) |
| `infra/caddy/` | `Caddyfile` |
| `infra/scripts/` | `install.sh`، `update.sh`، `backup.sh`، پشتیبان و بازیابی، `setup-env.sh`، `server-status.sh`، پاک‌سازی دادهٔ نمونه |
| `infra/monitoring/` | پایش اختیاری (Prometheus، Grafana، Alertmanager) و هشدار سلامت |
| `tools/` | آزمون‌های پیش از استقرار (`predeploy`)، تست بار (`loadtest`)، زنجیرهٔ تأمین |
| `tests/` | اسنپ‌شات قرارداد API و خروجی‌های مرجع (مالی، گزارش، PDF، اکسل) |
| `docs/` | خط پایه، پلن‌ها، ADR، تغییرات نسخه‌ها (`changelog/`) و گزارش‌ها (`reports/`) |
| `.github/workflows/` | آزمون خودکار (CI) و استقرار خودکار (CD) |

`install.sh`، `update.sh` و `backup.sh` در ریشه فقط پوشش یک‌خطی‌اند و همان اسکریپت `infra/scripts/` را اجرا می‌کنند
(cron پشتیبان شبانه و استقرار خودکار بی‌تغییر کار می‌کنند).

### راه‌اندازی و آزمون از ریشه

```
make setup        # uv (پایتون 3.13) + npm
make up           # کل سامانه با Docker؛ پیش از آن یک بار: bash infra/scripts/setup-env.sh <دامنه>
make test         # همهٔ آزمون‌ها در کانتینر مرجع (خط پایه: docs/baseline.md)
make contract     # قرارداد API در برابر اسنپ‌شات خط پایه
make golden       # خروجی‌های مرجع مالی و گزارش
```

### ماژول‌های بک‌اند (از v8.4.0)

سه روتر بزرگ به بسته‌های جدا با فایل‌های کوچک و یک‌موضوعی تفکیک شده‌اند (نشانی‌های API همان است):

| بسته | فایل‌ها |
| --- | --- |
| `apps/api/app/routers/licensing/` | `schemas`، `_common`، `sms_auth`، `plans`، `purchases`، `payments`، `admin_gateways`، `admin_catalog`، `admin_licenses` |
| `apps/api/app/routers/user_management/` | `_common`، `accounts`، `profiles`، `roles`، `users_admin`، `org_structure`، `referral_links`، `api_keys`، `alerts`، `analytics` |
| `apps/api/app/routers/tickets/` | `_common`، `memberships`، `administration`، `moderation`، `tickets_core`، `messages` |

توضیح هر فایل در `__init__.py` همان بسته است. قاعده‌های خالص (بی پایگاه‌داده) در `app/services/*_rules.py` اند.

## نسخه

نسخهٔ فعلی: **8.4.2**
- تغییرات هر نسخه در `docs/changelog/CHANGES-v*-FA.md` است.
- چک‌لیست همهٔ باگ‌های رفع‌شده و وضعیتشان در هر نسخه در `docs/reports/CHECKLIST-v8.4.2-FA.md` است.
- برای اجرای دوبارهٔ چک‌لیست: `python3 tools/predeploy/regression/run_checklist.py --md checklist.md`
- آزمون و دیباگ کامل (برای نشست تازه): `docs/TEST-DEBUG-PLAYBOOK-FA.md`؛ همهٔ آزمون‌های محلی با یک دستور: `bash tools/predeploy/local/full-run.sh`

## نصب و به‌روزرسانی روی سرور

```bash
sudo bash install.sh example.com           # نصب نخست (پشتیبان روزانه را هم زمان‌بندی می‌کند)
sudo bash update.sh                         # هر به‌روزرسانی: پشتیبان ← ساخت ← اجرا ← بررسی نسخه و مهاجرت‌ها
sudo bash infra/scripts/server-status.sh            # گزارش وضعیت سرور (سرویس‌ها، نسخه، پایگاه‌داده، پشتیبان، گواهی، خطاها)
sudo bash infra/scripts/backup/verify-backup.sh     # تازه‌ترین پشتیبان را روی پایگاه موقت بازیابی و شمارش می‌کند
sudo bash infra/scripts/backup/restore.sh           # بازیابی در روز حادثه (بی گزینه فقط پیش‌نمایش؛ با --yes-replace-live-data واقعی)
sudo bash tools/predeploy/run-all.sh        # همهٔ آزمون‌ها روی سرور
sudo bash infra/monitoring/health-alert.sh --install   # هشدار خودکار سلامت هر ۱۵ دقیقه (فرمان ارسال: ALERT_CMD در .env)
sudo bash infra/monitoring/up.sh         # اختیاری: نمودار و هشدار زنده (Prometheus، Grafana) — infra/monitoring/README-FA.md
```

پشتیبان هر روز ساعت ۳:۳۰ گرفته می‌شود (`BACKUP_SCHEDULE` در `.env`) و ۱۴ نسخهٔ آخر می‌ماند (`BACKUP_KEEP`).
وضعیت زمان‌بندی: `sudo bash infra/scripts/backup/schedule.sh --status`.
نسخهٔ بیرون از سرور: `BACKUP_OFFSITE_CMD` در `.env` (نمونه‌ها در `docs/changelog/CHANGES-v8.3.8-FA.md`).
گزارش ممیزی امنیت و معماری (به‌روز تا v8.3.10): `docs/reports/AUDIT-v8.3.10-FA.md`؛ گزارش آزمون، دیباگ و تفکیک ماژول‌ها v8.4.0: `docs/reports/REPORT-v8.4.0-FA.md`؛ آزمون عملکردی جریان‌ها و قرارداد هسته و بودجه v8.4.1: `docs/reports/REPORT-v8.4.1-FA.md`. ممیزی دوم (پیامک، کپچا، ورود، عضویت، ماتریس مجوز، قواعد طرح، محاسبات، بودجه) v8.4.2: `docs/reports/REPORT-v8.4.2-FA.md`؛ تعریف شاخص‌های مالی: `docs/FINANCE-FORMULAS-FA.md`؛ قرارداد رویداد بودجه: `contracts/budget-event.v1.schema.json`.
رمز Redis (`REDIS_PASSWORD`) را `update.sh` بار اول خودش می‌سازد. مدیر پلتفرم باید ورود دومرحله‌ای داشته باشد.
هر سازمان از «کاربران و دسترسی‌ها ← امنیت سازمان» می‌تواند ۲FA را برای مدیرانش اجباری و هوش مصنوعی بیرونی را خاموش کند.

فایل‌های `.env` فقط روی سرورند و هرگز به مخزن نمی‌روند.

## CI/CD

با هر `git push` روی `main`، گردش‌کار **CI** آزمون‌ها را اجرا می‌کند و اگر همه سبز بود، **Deploy** سرور را به‌روز می‌کند.
تا وقتی رازهای استقرار تنظیم نشده‌اند، Deploy بی‌خطا رد می‌شود و فقط یک یادداشت می‌گذارد.
مخزن را **خصوصی (Private)** نگه دارید.
رازهای لازم (`SSH_HOST`، `SSH_USER`، `SSH_KEY`، `SSH_PORT`، `DEPLOY_PATH`) و گام‌های راه‌اندازی در راهنمای تصویری CI/CD آمده‌اند.

## چرخهٔ لایسنس

ثبت‌نام ← ساخت سازمان ← درخواست پلن ← پرداخت (آنلاین یا دستی) ← تأیید سوپرادمین ← باز شدن طرح، بودجه و دعوت
به اندازهٔ لایسنس (تعداد طرح، تعداد بودجه، کاربر، مدت و قابلیت‌ها).
