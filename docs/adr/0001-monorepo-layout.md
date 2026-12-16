# ADR 0001 — چیدمان مونوریپو (فاز ۱)

- وضعیت: پذیرفته (کارفرما، ۲۶ آذر ۱۴۰۵) · پلن مادر: `docs/restructure-plan.md`
- بافت: یک مخزن با سه اپ (هسته، بودجه، فرانت) که پوشه‌ها، اسکریپت‌های سرور، compose و گزارش‌ها همه در ریشه پراکنده بودند.

## تصمیم

```
apps/api      ← backend/          (پکیج app، alembic/، tests_predeploy/ بی‌تغییر نام)
apps/budget   ← services/budget/  (موقت؛ فاز ۳ ماژول درون‌فرایندی API با همان پایگاه جدا)
apps/panel    ← frontend/         (فاز ۵: landing و panel جدا)
packages/     qortex-core (پایتون)، api-client (TypeScript) — اسکلت
infra/        compose/، caddy/، scripts/ (install، update، backup، …)، monitoring/
docs/         changelog/، reports/، adr/، baseline و پلن‌ها
tests/        contract/، golden/ (خط پایهٔ فاز ۰)
```

## چه چیزی عمداً عوض نشد و چرا

| مورد | دلیل |
|---|---|
| نام پکیج‌های پایتون `app` و `budget_svc` | تغییر import ها جدا و در فاز ۳ |
| `tests_predeploy` (نه `tests/`) | نامش در `.dockerignore`، mountهای CI و run-all، `testpaths`، چک‌لیست ۱۹۰ بندی و دستورنامه آمده است |
| `alembic/` (نه `migrations/`) | `script_location` و ابزارهای پشتیبان و وضعیت سرور |
| ایمیج‌ها از `requirements.txt` ساخته می‌شوند | رفتار ایمیج تولید ثابت بماند؛ `pyproject` و `uv.lock` همان پین‌ها را دارند و آزمون برابری‌شان را می‌سنجد |
| pnpm workspace | به فاز ۵ موکول شد؛ تا آن زمان ایمیج panel با `npm ci` و `package-lock.json` خودش بی‌تغییر ساخته می‌شود |
| `contracts/` و `tools/verify-backup.sh` | قرارداد مشترک دو اپ؛ نام `tools/verify-backup.sh` در پیام کاربرنمای بودجه آمده است |
| `modules/` در ریشه (پرامپت اول) | ماژول‌ها در خود کد API می‌مانند (`apps/api/app/modules/*/module.py`، فاز ۲)، نه پوشهٔ جدا |
| فیلتر `paths` در CI | به گام CI/CD (فاز ۶) موکول شد؛ بدون اجرای واقعی روی GitHub، تغییر منطق workflow ریسک دارد |

## ایمنی سرور

- **compose:** همیشه با `--project-directory .` از ریشه اجرا می‌شود. نام پروژه (نام پوشهٔ نصب) و volumeها (`db-data`، `redis-data`، `api-storage`، `caddy-data`، `caddy-config`) دقیقاً همان می‌مانند. خروجی `docker compose config` چیدمان قدیم و تازه فقط در مسیر Caddyfile فرق دارد.
- **`.env`:**
  - `qx_migrate_env_layout`، یک بار در `update.sh` و `setup-env.sh`، این دو را جابه‌جا می‌کند: `backend/.env` به `apps/api/.env`، و `services/budget/.env` به `apps/budget/.env`.
  - جابه‌جایی با `mv` است، اجازهٔ ۶۰۰ حفظ می‌شود، اجرای دوباره بی‌اثر است و در تعارض متوقف می‌شود.
  - `qx_env_path` کمک می‌کند خواننده‌ها (پشتیبان، بازیابی، پایش) پیش از اجرای `update.sh` هم فایل را پیدا کنند.
- **پوشش‌ها:**
  - `install.sh`، `update.sh` و `backup.sh` در ریشه، و `tools/monitor/health-alert.sh`.
  - cron شبانه، `deploy.yml` و دستورهای راهنما بی‌تغییر کار می‌کنند.
  - حذفشان در یک انتشار بعدی است.

## پیامدها

- همهٔ مسیرهای وابسته (CI، اسکریپت‌ها، آزمون‌ها، ابزارها) اصلاح شدند. در آزمون‌ها فقط ثابت‌های مسیر عوض شد. فهرست در `docs/monorepo-report.md` است.
- تاریخچهٔ هر فایل با `git mv` و در کامیت‌های جدا حفظ شد (`git log --follow`).
