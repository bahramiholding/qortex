# گزارش فاز ۱ — چیدمان مونوریپو و ابزار

## گزارش مونوریپو — ۲۶ آذر ۱۴۰۵ (2026-12-16)
شاخه: `refactor/phase1-layout` (از `plan/modular-monorepo` ← `plan-a/baseline`) · پلن: `docs/restructure-plan.md`، فاز ۱ · ADR: `docs/adr/0001-monorepo-layout.md`

## ۱. کامیت‌ها و جابه‌جایی‌ها

| commit | کار | تغییرنام (R) | اصلاح‌شده (M) | تازه (A) |
|---|---|---:|---:|---:|
| `3339b4d` | `docs/`: ۱۸ CHANGES ← `docs/changelog/`، گزارش‌ها ← `docs/reports/`، دستورنامه ← `docs/` | 26 | 7 | — |
| `b01fb2e` | `infra/`: compose، Caddy، install/update/backup، پشتیبان، پاک‌سازی، qx-env، پایش | 45 | 26 | — |
| `3c672c7` | پوشش‌های یک‌خطی در مسیرهای قدیم (`install.sh`، `update.sh`، `backup.sh`، `tools/monitor/health-alert.sh`) | — | — | 4 |
| `175674a` | دستورنامهٔ آزمون به مسیرهای `infra/` | — | 2 | — |
| `d37d3af` | `frontend/` ← `apps/panel/` (+ اصلاح عمق ریشه در آزمون‌های infra) | 226 | 51 | — |
| `f5e094e` | `services/budget/` ← `apps/budget/` + جابه‌جایی یک‌بارهٔ `.env` بودجه | 61 | 42 | 1 |
| `dad65ff` | `backend/` ← `apps/api/` + جابه‌جایی یک‌بارهٔ `.env` هسته | 314 | 75 | — |
| `aa2b05d` | ابزار: uv workspace و `uv.lock`، Makefile، pre-commit، `.editorconfig`، `packages/qortex-core`، `packages/api-client` | — | 3 | 12 |
| `29c1fe2` | اصلاح پوشهٔ تودرتو در آزمون پایش + ADR 0001 + README | — | 3 | 1 |
| **جمع** | | **672** | | |

همهٔ جابه‌جایی‌ها با `git mv` انجام شد. `git log --follow` تاریخچهٔ کامل را تا `fce3061` نشان می‌دهد، برای نمونه `docs/changelog/CHANGES-v8.4.2-FA.md` و `infra/scripts/update.sh`.

## ۲. فایل‌هایی که مسیرشان اصلاح شد

- **اسکریپت‌های سرور:** عمق `cd "$(dirname "$0")/…"`، `. infra/scripts/lib/qx-env.sh`، و همهٔ فرمان‌های `docker compose`، که حالا با `--project-directory .` اجرا می‌شوند.
- **compose:** فقط مسیر Caddyfile و context و env_file اپ‌ها. خروجی `docker compose config` چیدمان قدیم و تازه، زیر پوشه‌ای با همان نام، فقط در مسیر Caddyfile فرق دارد. نام پروژه و volumeها یکی‌اند.
- **CI (`ci.yml`) و `run-all.sh`:** ساخت ایمیج، `working-directory`، `cache-dependency-path`، و mount مخزن زیر `/` (apps، tools، infra) تا ریشهٔ آزمون‌ها در کانتینر همان `/` بماند. dependabot.
- **ابزارها:**
  - `full-run.sh`: گام‌های ruff، pytest، پوشش، فرانت، قرارداد و مرورگر
  - `check_contract.py`: تشخیص مسیرهای هسته با `apps/api/`. بدون این اصلاح، بررسی پارامترهای query بی‌صدا متوقف می‌شد
  - `snapshot.py`، `make_reference.py`، `make_golden.py`، fixtures، app-e2e، bundle-size، i18n، و بندهای چک‌لیست
- **کد اپ:** فقط توضیح‌ها و متن راهنمای ابزارهای خط فرمان (`app/tools/*`). هیچ پیام API یا متن رابط کاربری عوض نشد. فایل‌های ترجمه دست نخوردند.
- **آزمون‌ها: ۳۱ فایل.**
  - ممیزی خودکار (`_work/audit_test_edits.py`): هر خط تغییرکرده با برگرداندن مسیرهای تازه به قدیم عین خط قبلی می‌شود.
  - **تنها استثنا** `project()` در `infra/scripts/backup/tests/test_backup_live.py` است. حالا هر دو چیدمان را می‌سازد، تا مقایسه با نسخهٔ قدیمی (v8.3.6) همچنان روی چیدمان قدیم اجرا شود، و `.env` بودجه را در جای همان چیدمان می‌نویسد. هیچ assertی عوض نشد.
  - عمق ریشه: `parents[2]` به `parents[3]`، و `BACK.parent` به `BACK.parents[1]`.
  - `test_v8312_audit` (Y09): فهرست پیشوندهای مسیرهای دستورنامه `infra|apps` را هم می‌گیرد، تا مسیرهای جابه‌جاشده بی‌صدا از بررسی بیرون نیفتند.
- **انتهای خط:** دو فایل CRLF (`.gitignore` و یک صفحهٔ پنل) در میانهٔ کار LF شده بودند. برگردانده شدند، و ابزارهای جابه‌جایی حالا انتهای خط هر فایل را حفظ می‌کنند.

## ۳. ایمنی سرور (تصمیم‌های کارفرما، ۲۶ آذر)

| موضوع | پیاده‌سازی | آزمون |
|---|---|---|
| volumeهای داده | compose همیشه با `--project-directory .` از ریشه اجرا می‌شود؛ نام پروژه همان نام پوشهٔ نصب است | مقایسهٔ `docker compose config`؛ `test_compose_always_runs_from_the_repo_root` |
| `.env` سرور | `qx_migrate_env_layout`: `backend/.env` به `apps/api/.env`، و `services/budget/.env` به `apps/budget/.env`. یک بار، با `mv`، اجازهٔ ۶۰۰، تکرارپذیر، در تعارض متوقف می‌شود، هیچ فایلی پاک نمی‌شود. `qx_env_path` برای خواننده‌های پیش از update.sh (پشتیبان شبانه، بازیابی، پایش) | ۵ آزمون تازه در `test_monorepo_layout.py` |
| cron و استقرار | پوشش‌های یک‌خطی در مسیرهای قدیم | `test_old_paths_exec_the_moved_script` (۵ مسیر) |
| پشتیبان‌های قدیمی | قالب بایگانی (`backend.env`، `budget.env`) عوض نشد؛ بازیابی پشتیبان‌های قدیمی همان است | `restorelive` (۲۱ ✓) |

## ۴. نتیجهٔ آزمون‌ها، پیش و پس

اجرای کامل `full-run.sh` در کانتینر مرجع روی `git archive` هر حالت:

| شاخص | خط پایه (`plan-a/baseline`) | پس از فاز ۱ |
|---|---|---|
| آزمون بک‌اند | ۵۶۲ موفق، ۱ اجرانشده | **۵۸۰ موفق** (۵۶۲ + ۱۸ آزمون تازهٔ مونوریپو)، ۱ اجرانشده (G06)، ۰ رد |
| جداسازی (RLS) | ۱۹۴ | پیش از کامیت `29c1fe2`: ۱۹۴ ✓ (جدول زیر) |
| چک‌لیست | ۱۹۰/۱۹۰ | پیش از `29c1fe2`: ۱۸۹/۱۹۰ (W09 به‌خاطر آزمون پایش؛ اصلاح شد) — اجرای نهایی: جدول زیر |
| پوشش | ۶۶٫۲٪ | ۶۶٫۲٪ |
| قرارداد فرانت و بک‌اند | ۲۸۱ · ۳۶۹ · ۰ | ۲۸۱ · ۳۶۹ · ۰ |
| مرورگر (auth، i18n، کپچا، موبایل، e2e، پیمایش) | همه سبز | همه سبز |

<!-- FINAL-RUN -->

## ۵. فایل‌های مشکوک برای تصمیم بعدی (دست نخورده)

| فایل | چرا |
|---|---|
| `apps/panel/scripts/codegen.mjs` | ورودی‌اش `tools/extract-sources.cjs` در مخزن نیست |
| `apps/panel/scripts/make-entitlements-fixture.mjs`، `make-parity-fixture.mjs` | به `backend/tests/…` و `demo/tests/…` اشاره می‌کنند که وجود ندارند |
| `apps/panel/package.json` › `i18n` | `./tests/alias.mjs` وجود ندارد |
| `apps/budget/pyproject.toml` › `testpaths = ["tests"]` | پوشهٔ `tests` بودجه وجود ندارد؛ آزمون‌های بودجه در `apps/api/tests_predeploy` هستند |
| `tools/verify-backup.sh` | پوشش از v8.3.7؛ نامش در پیام کاربرنمای بودجه است، پس می‌ماند |
| `apps/api/app/schemas/{financial,organization,user,proposal}.py` | بی‌فراخوان (ممیزی ۲۶ آذر) |
| مدل‌های `TicketRole`، `UserTicketAccess`، `DepartmentTicketConfig` | بی‌فراخوان |
| مسیر Celery `app.tasks.generate_report_task` | کار تعریف نشده است |

## ۶. ریسک‌ها و تفاوت با نقشه

1. **asyncpg:** هسته 0.30.0 و بودجه 0.32.0، یعنی همان نسخه‌ای که امروز در ایمیج بودجه نصب است (پین شد). در فاز ۳، که بودجه درون فرایند API می‌آید، باید یکی شوند و این تصمیم با آزمون پیش و پس گرفته می‌شود.
2. **pnpm workspace و فیلتر `paths` در CI** به فاز ۵ و ۶ موکول شدند (ADR 0001).
3. **پوشه‌های `modules/`، `tests/` و `migrations/`** به‌جای `tests_predeploy` و `alembic` در این فاز ساخته نشدند (ADR 0001).
4. **تمرین `update.sh` روی کپی سرور قدیم:** منطقش با آزمون‌های واحد پوشش داده شده است (جابه‌جایی `.env` و پوشش‌ها)، و `opslive` خود `update.sh` را روی یک درخت شبیه سرور با compose ساختگی اجرا می‌کند. **روی staging یا کپی واقعی سرور اجرا نشده است**، چون محیطش فراهم نیست.
5. **CI روی GitHub اجرا نشده است**، چون مخزن remote ندارد. تغییرهای `ci.yml` فقط با همان دستورها در کانتینرهای محلی سنجیده شدند.
