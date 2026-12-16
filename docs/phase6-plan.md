# فاز ۶ — CI/CD و staging (آماده‌سازی؛ اجرا پس از دسترسی به مخزن گیت‌هاب و سرور)

**تاریخ:** ۲۷ آذر ۱۴۰۵ (2026-12-17) · **وضعیت:** فقط طرح. هیچ گردش‌کار، سرور یا رازی تغییر نکرده است.

## ۱. وضع امروز (از خود فایل‌ها)

| فایل | چه می‌کند |
|---|---|
| `.github/workflows/ci.yml` | روی push و PR اجرا می‌شود. کارها: `backend` (آزمون‌ها در ایمیج api روی Python 3.13)، `migrations` (PostgreSQL واقعی و دودآزمایی api)، `parity` (موتور مالی پایتون در برابر TypeScript)، `frontend` (نوع‌ها، **`npm run build`**، آزمون‌های کلاینت، قرارداد، زبان) و `security` |
| `.github/workflows/deploy.yml` | پس از **موفقیت** CI روی `main`: با SSH وارد سرور می‌شود و `update.sh` را اجرا می‌کند (environment `production`؛ رازهای `SSH_HOST`، `SSH_USER`، `SSH_KEY`، `SSH_PORT`، `SSH_FINGERPRINT` و `DEPLOY_PATH`) |
| `.github/workflows/deploy-self-hosted.yml` | جایگزین دستی با اجراکنندهٔ خودمیزبان روی سرور (برچسب `qortex-vps`)، برای وقتی که GitHub به سرور SSH ندارد |

**پیامد یافتهٔ فاز ۵:** کار `frontend` در CI روی v8.4.2 در «ساخت تولیدی» می‌افتاد (همان سه خطای ESLint، `ff3d762`). پس اگر v8.4.2 push شده بود، CI قرمز می‌شد و `deploy.yml` اجرا نمی‌شد.

## ۲. کار فاز ۶ که بی سرور آماده می‌شود

1. **ساخت هر دو ایمیج در CI**: `docker build apps/api`، و `docker build -f apps/panel/Dockerfile .` از ریشه (فاز ۵، گام ۰). تا امروز ایمیج وب در CI ساخته نمی‌شد و فقط `npm run build` اجرا می‌شد.
2. **فیلتر مسیر** (`paths`) برای هر کار، تا تغییر مستندات همهٔ CI را اجرا نکند (ADR 0001).
3. **گردش‌کار staging** (`deploy-staging.yml`): همان `deploy.yml` با environment `staging`، رازهای جدا و اجرای دستی یا روی شاخهٔ `staging`. اسکریپت‌ها عوض نمی‌شوند؛ `update.sh` نام پروژهٔ compose را از کانتینر در حال اجرا می‌خواند (فاز ۱).
4. **دروازهٔ پیش از استقرار:** اجرای کامل ۲۹ گام روی همان commit در CI، در کانتینر مرجع (`tools/predeploy/local/baseline-runner.Dockerfile`)، به‌عنوان کار جدا.

## ۳. نیاز به کارفرما

| چیز | چرا |
|---|---|
| مخزن گیت‌هاب (و دسترسی push) | همهٔ شاخه‌ها محلی‌اند. CI فقط روی گیت‌هاب اجرا می‌شود |
| سرور staging (یا کپی سرور تولید) | تمرین `update.sh` روی چیدمان مونوریپو: جابه‌جایی `.env`، نام پروژهٔ compose، ساخت ایمیج وب از ریشه، بودجهٔ درون‌فرایندی |
| رازهای environment `staging` | همان فهرست `deploy.yml` برای سرور staging |
| **پشتیبان کامل تولید** پیش از اولین استقرار | قانون ۹. شامل پایگاه هسته، `qortex_budget`، فایل‌های `.env` و volumeها |
| تأیید ادغام شاخه‌ها به `main` | قانون ۶. ترتیب پیشنهادی: `fix/panel-build-lint` ← `refactor/phase1-layout` ← `refactor/phase3-budget-module` ← `refactor/phase5-landing-panel` |

## ۴. ترتیب پیشنهادی پس از دسترسی

1. push شاخه‌ها (بی ادغام) و دیدن CI سبز روی هر کدام.
2. پشتیبان تولید.
3. استقرار روی staging و اجرای کامل در برابر staging.
4. ادغام به `main` با تأیید شما. `deploy.yml` پس از CI سبز مستقر می‌کند. بازگشت: `git revert` همان ادغام، و برای بودجه، برگرداندن یک خط در Caddy (`budget:8100`).
