# گزارش پیشرفت بازسازی — فاز ۲ تا ۴

**تاریخ:** ۲۶ آذر ۱۴۰۵ (2026-12-16) · **شاخه:** `refactor/phase3-budget-module` (پس از `refactor/phase1-layout`) · **وضعیت:** همهٔ کامیت‌ها محلی‌اند؛ هیچ چیز push یا روی سرور مستقر نشده است.

این گزارش ادامهٔ `docs/monorepo-report.md` (فاز ۱) است و طبق `docs/restructure-plan.md` بخش ۷ نوشته شده. هر ادعا یک دستور بازاجرا دارد (بخش ۵).

---

## ۱. خلاصه

| فاز | نتیجه |
|---|---|
| **۲. هستهٔ مشترک** | رجیستری ماژول‌ها (`app/kernel/modules.py`): روترها به همان ترتیب v8.4.2 سوار می‌شوند. چرخهٔ `core/security → routers` با `app/repositories/api_access_repository.py` شکست. `blocking` و `subkeys` یک پیاده‌سازی برای هسته و بودجه دارند (`app/kernel/`). |
| **۳. بودجه به‌عنوان ماژول** | بودجه از ایمیج api اجرا می‌شود و با `QX_BUDGET_INPROCESS=1` درون همان فرایند است. پایگاه و زنجیرهٔ مهاجرت جدای خودش (`qortex_budget`) دست نخورد. Caddy مسیر `/api/v1/budget/*` را به `api:8000` می‌فرستد. سرویس `budget` فقط برای بازگشت یک‌خطی مانده است. |
| **۴. ماژولار کردن دامنه‌ها** | هر ۲۱ دامنه در `apps/api/app/modules/<ماژول>/{api,services,models,schemas}` هستند. در `app/routers` هیچ کد واقعی‌ای نمانده و مسیرهای قدیمی فقط «نام مستعار ماژول» دارند (۱۰۲ فایل). ماژول `site` لایه‌بندی کامل دارد: کنترلر، ریسورس، سرویس و ریپازیتوری. |
| **مستندات کد** | به درخواست کارفرما، توضیح‌های کدی که در این بازسازی نوشته شد انگلیسی است (`720ef8e`). متن‌های کاربرنما، پیام‌های خطا و مستندات `docs/` فارسی ماندند. |

## ۲. ماژول‌ها (فاز ۴)

هر جابه‌جایی دو کامیت دارد: (۱) فقط `git mv`، که git آن را rename ثبت می‌کند و تاریخچه با `git log --follow` می‌ماند؛ (۲) نام مستعار در مسیر قدیم: `sys.modules[__name__] = <ماژول جدید>`. پس هر import قدیمی، نام‌های خصوصی و monkeypatch به همان شیء ماژول می‌رسند.

| ماژول | فایل | لایه‌ها | یادداشت |
|---|---|---|---|
| `site` | ۱۰ | api، schemas، services، repositories، models | لایه‌بندی کامل + `contracts.py` |
| `observers`، `trash`، `search`، `org_hierarchy`، `validation`، `privacy`، `backup` | ۴–۷ | api، services، models، schemas | |
| `workflow`، `documents`، `platform`، `ai_analytics`، `reports` | ۲–۱۱ | api، services، models | |
| `entitlements` | ۶ | api، services، models | |
| `api_access`، `budget_bridge` | ۱ | api | `budget_bridge` = مسیرهای داخلی `internal_budget` (جزو قرارداد) |
| `tickets` | ۹ | api (بسته)، services، models | |
| `identity` | ۵ | api، services | ورود، امنیت ورود، بازیابی گذرواژه |
| `iam` | ۲۰ | api (بسته)، services، models | بیشترین fan-in: user، tenant و org_security |
| `proposals` | ۷ | api، services، models | موتورهای مالی **بایت‌به‌بایت** جابه‌جا شدند (همه R100) |
| `licensing` | ۱۳ | api (بسته)، services، models | **فقط جابه‌جایی**: همهٔ ۱۷ فایل R100. اثرانگشت AST برابر v8.3.12 |

**در `app/services` ماند** (زیرساخت مشترک، import از هسته و لایسنس): `admin_guard`، `email_service`، `storage_service`. `terms_source` فقط re-export ماژول site است.

## ۳. مشکل‌هایی که در فاز ۴ پیدا و اصلاح شد

| کامیت | مشکل | چطور پیدا شد | اصلاح |
|---|---|---|---|
| `ed429ef` | پس از جابه‌جایی `reports` (`881abce`)، مسیر قالب اکسل (`ASSET_PATH`، نسبی به `__file__`) به پوشه‌ای ناموجود اشاره می‌کرد. خروجی «قالب اکسل» در تولید با FileNotFoundError می‌افتاد | ممیزی همهٔ مسیرهای نسبی به `__file__` پس از خطای مشابه در کپچا. آزمون‌های محیط جانشین این فایل را باز نمی‌کنند | `rsplit("/", 4)`، یعنی همان `app/assets/Qortex-Template.xlsx`. **آزمون تازه** `test_module_assets.py` همهٔ این مسیرها را می‌سنجد |
| `087900a` | فونت کپچا (`CAPTCHA_FONT`) همان مشکل را داشت | آزمون `test_v842` کپچا | `parents[3]` در همان کامیت جابه‌جایی |
| `5bcc557` | نام مؤلفهٔ OpenAPI `app__routers__auth__RegisterRequest` عوض شد، چون دو مدل هم‌نام‌اند و FastAPI با مسیر ماژول نام‌گذاری می‌کند. شِما یکی بود | `snapshot.py check`: ۱ اختلاف | `__module__ = "app.routers.auth"` در بدنهٔ کلاس. قرارداد دوباره ۰ اختلاف |
| `7359a51` | ابزار مرورگر `real_captcha.py` (کپچای واقعی سرور برای آزمون‌های مرورگر) ریشهٔ import را از مسیر فایل کپچا (`SRC.parents[2]`) می‌ساخت؛ پس از بازنویسی مسیر، `import app` می‌افتاد | اجرای کامل اول فاز ۴: گام‌های auth، i18n، captcha و mobile منتظر کپچا ماندند | ریشه از خود فایل ابزار (`apps/api`). کد برنامه دست نخورد |
| `dcc69d9` | بررسی‌های «کد دارد/ندارد» چک‌لیست فایل را در مسیر قدیم می‌خواندند، یعنی فایل مستعار؛ ۱۴ از ۶۱ بررسی کد رد شد | اجرای کامل اول فاز ۴: چک‌لیست ۱۵۳/۱۹۰ (همراه گام‌های مرورگر) | `code_check()` نام مستعار را دنبال می‌کند. **آزمون تازه** `test_checklist_code_checks.py` هر ۶۱ بررسی را در آزمون سریع اجرا می‌کند (بی اصلاح ۱۴ رد، با اصلاح ۰) |
| `f45c2f8` | اسکریپت `inprocess-check.sh` روی Windows بی probe «۰ اختلاف» می‌داد (اسنپ‌شات را با کپی خودش مقایسه می‌کرد) | خطای docker در خروجی | probe در کپی دورریختنی، فایل تازه، و در نبود نتیجه شکست. اجرای واقعی: بخش ۴ |

**درس:** آزمون سریع (محیط جانشین) فایل‌های همراه، OpenAPI واقعی، ابزارهای مرورگر و چک‌لیست را نمی‌بیند. اجرای کامل پس از فاز ۳ تا پایان جابه‌جایی‌ها تکرار نشد، پس این‌ها دیر پیدا شدند. از این پس: بررسی قرارداد بعد از هر جابه‌جایی جزو اسکریپت دسته‌ای است؛ آزمون دارایی‌ها و بررسی‌های کد چک‌لیست جزو آزمون سریع‌اند؛ و `modularize.py` فقط رشتهٔ مسیر را بازنویسی می‌کند، پس هر `parents[N]` که از آن رشته ساخته شود باید جدا بررسی شود (جست‌وجو انجام شد: مورد دیگری نیست).

## ۴. نتیجهٔ آزمون‌ها

| بررسی | دستور (بخش ۵) | نتیجه |
|---|---|---|
| آزمون سریع (ruff F + pytest، محیط جانشین) | `quick-check.sh` | **۶۶۳ موفق، ۲ اجرانشده** (G06 و `test_site_module` بی sqlalchemy)، ۰ رد |
| قرارداد API (OpenAPI هسته و بودجه + جدول مسیرها) | `snapshot.py check` در `qx-api:p4` | **۰ اختلاف** |
| قرارداد فرانت و بک‌اند | `check_contract.py` | **۲۸۱ فراخوانی فرانت · ۳۶۹ مسیر سرور · ۰ مورد** |
| probe همهٔ مسیرها روی پشتهٔ واقعی (PG16 + Redis، بودجهٔ درون‌فرایندی) | `inprocess-check.sh qx-api:p4` | **۳۸۳ مسیر** (۳۰۲ هسته، ۸۱ بودجه)، **۱ اختلاف**: `GET /health/ready` ریشهٔ داخلی بودجه. همان تفاوت مستند فاز ۳ است: در حالت درون‌فرایندی این مسیر را فرایند api پاسخ می‌دهد |
| مرجع مالی، موتورهای پایتون (NPV، IRR، نقطهٔ سربه‌سر، اقساط، بودجه) | `make_reference.py --check` در `qx-api:p4` | **۰ اختلاف** (بخش TypeScript در این ایمیج اجرا نمی‌شود) |
| مرجع مالی، موتور TypeScript پنل | همان، در `qx-baseline-runner:3` با esbuild | ۶۸ اختلاف فقط در رقم آخر اعشار (Node 22 در برابر Node 24 مرجع؛ `docs/baseline.md`). با `--tol 0.01`: **۰ اختلاف**. کد پنل در فاز ۴ دست نخورد |
| خروجی‌های طلایی اکسل و PDF | `make_golden.py --check` در `qx-api:p4` | **۰ اختلاف** |
| قالب اکسل و فونت کپچا در ایمیج واقعی | بارگذاری مستقیم | `/app/app/assets/Qortex-Template.xlsx` باز شد · فونت موجود |
| اثرانگشت لایسنس (v8.3.12) | `test_v8311_rls_identity`، `test_v842` | برابر |

| آزمون‌های بک‌اند با FastAPI و SQLAlchemy واقعی (همان دستور CI) | `pytest tests_predeploy` در `qx-api:p4` | **۶۵۶ موفق، ۰ رد**، ۱۱ اجرانشده فقط به‌خاطر محیط ایمیج (node/esbuild ۸، git ۱، docker ۱، jsonschema ۱) |

### اجرای کامل (۳۲ گام، کانتینر مرجع فاز ۰، `git archive` از `dcc69d9`)

| شاخص | خط پایه v8.4.2 | فاز ۳ (`qx-run-p3`) | فاز ۴، اجرای اول (`qx-run-p4`) | **فاز ۴، نهایی (`qx-run-p4b`)** |
|---|---|---|---|---|
| گام‌ها | ۳۲/۳۲ | ۳۱/۳۲ (پوشش؛ مسیرش بعداً اصلاح شد) | ۲۷/۳۲ | **۳۲/۳۲** |
| pytest | ۵۶۲ موفق، ۱ اجرانشده | ۵۹۴، ۲ | ۶۰۰، ۳ | **۶۶۲ موفق، ۳ اجرانشده، ۰ رد** |
| پوشش | ۶۶٫۲٪ | — | ۶۶٫۲٪ | **۶۶٫۲٪** |
| قرارداد فرانت و بک‌اند | ۲۸۱ · ۳۶۹ · ۰ | ۲۸۱ · ۳۶۹ · ۰ | ۲۸۱ · ۳۶۹ · ۰ | **۲۸۱ · ۳۶۹ · ۰** |
| جداسازی، ارتقا، عملیات، بازیابی، پایش، سلامت | همه ✓ | همه ✓ | همه ✓ | **همه ✓** |
| مرورگر: auth، i18n، captcha، settings | ۵۱، ۵۱، ۹۰، ۱۵ | همه ✓ | ✗ (کپچای ابزار، `7359a51`) | **۵۱/۵۱ · ۵۱/۵۱ · ۹۰/۹۰ · ۱۵/۱۵** |
| موبایل، e2e، پیمایش، apidemo، ensweep | همه ✓ | همه ✓ | موبایل ✗ (همان علت) | **۲۰۲ بازدید ۰ مشکل · ۶۸/۶۸ · ۲۴۵ بازدید ۰ مشکل · ۰ · ۰** |
| چک‌لیست | ۱۹۰/۱۹۰ | ۱۹۰/۱۹۰ | ۱۵۳/۱۹۰ (`dcc69d9`) | **۱۹۰/۱۹۰** |

افزایش شمار pytest نسبت به خط پایه فقط از آزمون‌های تازهٔ بازسازی است (بخش ۶). هیچ آزمونی کم نشده است.

## ۵. دستورهای بازاجرا

```bash
# آزمون سریع (همان کانتینر مرجع فاز ۰)
docker run --rm -v <repo>:/r:ro -v <_work>:/host:ro qx-baseline-runner:3 bash /host/quick-check.sh apps/api apps/api/app apps/api/alembic apps/api/tests_predeploy apps/api/budget_svc apps/api/budget_alembic tools infra packages
# ایمیج واقعی
docker build -t qx-api:p4 apps/api
# قرارداد API
docker run --rm --user root --network none -v <repo>:/repo:ro --entrypoint sh qx-api:p4 -c 'cp -a /repo /tmp/r && cd /tmp/r && python tests/contract/snapshot.py check'
# probe پشتهٔ واقعی با بودجهٔ درون‌فرایندی
bash tools/predeploy/local/inprocess-check.sh qx-api:p4 qx-baseline-runner:3 tests/contract/snapshots/probe.anon.json
# مرجع مالی و خروجی‌های طلایی
docker run --rm --user root --network none -v <repo>:/repo:ro --entrypoint sh qx-api:p4 -c 'cp -a /repo /tmp/r && cd /tmp/r && python tests/golden/finance/make_reference.py --check'
docker run --rm --user root -v <repo>:/repo:ro --entrypoint sh qx-api:p4 -c 'cp -a /repo /tmp/r && cd /tmp/r && pip install -q pypdf==5.1.0 && python tests/golden/reports/make_golden.py --check'
# اجرای کامل (۳۲ گام)
git archive --prefix=qortex-plus/ -o src.tar HEAD
docker run --rm --shm-size=1g -v <_work>:/host -v <repo>/tools/predeploy/local/run-baseline.sh:/run-baseline.sh:ro qx-baseline-runner:3 bash /run-baseline.sh /host/src.tar /host/qx-run-p4
```

## ۶. تغییرهای اعلام‌شدهٔ آزمون (قانون ۵)

هیچ assertی حذف یا سست نشد و هیچ آزمونی skip یا xfail نشد. همهٔ تغییرها فقط مسیر یا دامنهٔ اسکن‌اند:

| کامیت | تغییر | دلیل |
|---|---|---|
| `91be4ff` | `_src.resolve`: خواندن کد از طریق نام مستعار | آزمون‌های ایستا همان کدی را بخوانند که پیش از جابه‌جایی می‌خواندند، نه فایل مستعار خالی |
| `08c08e4` | `_routes.route_table` و دو آزمون `test_v840` از `resolve` استفاده می‌کنند. استثنای لایسنس در آزمون ممیزی (`test_v8310_phase1`) مسیر ماژول را هم می‌پذیرد | بستهٔ روترِ جابه‌جاشده. دامنهٔ استثنای لایسنس همان است (خواست صاحب پروژه) |
| `187bb58` | `schema_from_models.model_files` مدل‌های ماژول‌ها را هم می‌یابد | جدول `site_contents` بی‌صدا از شِمای ساخته‌شده از مدل‌ها افتاده بود |
| کامیت‌های جابه‌جایی | ثابت‌های مسیر در آزمون‌ها (`app/routers/x.py` به `app/modules/<m>/api/x.py`)، با `tools/dev/modularize.py` | فقط مسیر؛ هر خط بازنویسی‌شده در لاگ ابزار چاپ شد |
| `720ef8e` | `test_module_registry` (آزمون تازهٔ همین بازسازی): پیام خطای انگلیسی رجیستری | ترجمهٔ پیام خطای کدی که خودم نوشته بودم |

آزمون‌های تازه: `test_checklist_code_checks.py`، `test_module_assets.py`، `test_site_module.py`، `test_module_registry.py`، `test_budget_inprocess.py`، `test_monorepo_layout.py` و `test_monorepo_tooling.py`.

## ۷. تفاوت با پلن و کارهای باقی‌مانده

1. **لایه‌بندی کامل (repository و schema جدا)** فقط برای `site` انجام شد. بقیهٔ ماژول‌ها فعلاً «ماژول جابه‌جاشده» هستند، یعنی کنترلر و سرویس در پوشهٔ خودشان ولی کد بی‌تغییر. لایه‌بندی هر کدام PR جدا با همان معیارهاست. نکتهٔ پیدا شده: جابه‌جایی `app/schemas/user_management.py` نام مؤلفهٔ OpenAPI دومین `RegisterRequest` را عوض می‌کند و همان پین `__module__` را لازم دارد.
2. **تقسیم درون بسته‌ها طبق جدول بخش ۴ پلن** انجام نشد: `licensing/sms_auth` به identity، `user_management/api_keys` به api_access و `user_management/accounts` به identity. بسته‌ها یکجا جابه‌جا شدند. `sms_auth` جزو لایسنس است و طبق قانون ۱۰ دست نمی‌خورد.
3. **فاز ۳C (یکی کردن ماژول‌های واگرا):** content_guard، safe_xlsx، pdf، branding، i18n، jalali و metrics_lite هنوز انجام نشده است.
4. **`app/repositories/api_access_repository.py`** هنوز در `app/repositories` است و به ماژول api_access نرفته.
5. **فاز ۵ (landing و panel) و فاز ۶ (CI/CD و staging)** آغاز نشده‌اند.
6. **اجرا روی CI گیت‌هاب و staging** نشده است، چون مخزن remote و محیط staging ندارد.

## ۸. تصمیم‌های منتظر کارفرما

- حذف باقی‌ماندهٔ `apps/budget` (Dockerfile، requirements، pyproject و ابزار مرده) و توقف سرویس قدیمی `budget` در compose (اکنون فقط برای بازگشت می‌ماند)
- مخزن گیت‌هاب برای push و اجرای CI
- پشتیبان تولید پیش از اولین استقرار
- تلورانس مالی (پیشنهاد: ۰ برای پایتون، رقم آخر اعشار برای TypeScript)
- اسکرین‌شات‌های فهرست ماژول‌ها
