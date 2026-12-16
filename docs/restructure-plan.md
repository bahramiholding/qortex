# پلن بازسازی کورتکس پلاس — مونوریپوی ماژولار (FastAPI) با پنل و لندینگ جدا

نسخه: پیش‌نویس ۱ — ۲۶ آذر ۱۴۰۵ (2026-12-16)
شاخه: `plan/modular-monorepo` (از `plan-a/baseline`، commit `7b344ff`)
وضعیت: **جهت پلن تأیید شد (۲۶ آذر). فهرست ماژول‌ها منتظر اسکرین‌شات کارفرماست. هیچ فایلی جابه‌جا نشده است.**

این سند جای «نقشهٔ مونوریپو»ی قبلی (`docs/monorepo-plan.md` روی `plan-a/monorepo`: `apps/core-api`، `apps/budget-api`، `apps/web`) را می‌گیرد. خط پایهٔ فاز ۰ (`docs/baseline.md`) و همهٔ ابزارهای سنجش آن، معیار هر گام این پلن هستند.

---

## ۰. تصمیم‌های کارفرما (۲۶ آذر)

| موضوع | تصمیم |
|---|---|
| بودجه | دیگر سرویس جدا نیست؛ **ماژول درون‌فرایندی API** می‌شود |
| پایگاه‌دادهٔ بودجه | **جدا می‌ماند** (`qortex_budget`، زنجیرهٔ مهاجرت خودش با `budget_alembic_version`). هیچ دادهٔ بودجه جابه‌جا نمی‌شود |
| فرانت | **دو اپ:** `landing` (سایت عمومی) و `panel` (ورود و برنامهٔ واردشده) |
| چیدمان | `apps/api`، `apps/panel`، `apps/landing` + `packages/` + `infra/` |
| قرارداد API | **ثابت:** ۳۶۸ مسیر، شکل درخواست و پاسخ، کد وضعیت و پیام خطا عیناً همان |
| ساختار هر ماژول | لایه‌ها: روتر (کنترلر) ← شِما (ریسورس) ← سرویس ← ریپازیتوری ← مدل |

**قواعدی که از پلن الف می‌مانند:**
- هیچ قابلیتی حذف نمی‌شود.
- عددهای مالی مقدس‌اند.
- RLS ضعیف نمی‌شود.
- منطق لایسنس، پرداخت و پیامک فقط جابه‌جا می‌شود، عوض نمی‌شود.
- سخت‌گیرانه‌ترین رفتار امنیتی می‌ماند.
- آزمون برای سبز شدن عوض نمی‌شود.
- فقط شاخه و PR؛ هیچ push به `main` یا تغییر روی سرور بی‌اجازه.
- پیش از کار مخرب، توقف برای تأیید.

---

## ۱. خلاصهٔ ممیزی (۲۶ آذر)

### ۱.۱ بک‌اند هسته (`backend/app`)

| یافته | عدد و شاهد |
|---|---|
| مسیرها | ۲۹۴ (۲۹۳ `@router` + ۱ `public_router`) در ۳۳ روتر، `main.py:157-208` |
| دامنه‌ها | حدود ۲۰ دامنه. بزرگ‌ترها: IAM (کاربر، سازمان، نقش) ۵۳ مسیر، لایسنس/پرداخت/پیامک ۴۰، تیکت ۳۲، احراز هویت ۲۲، گزارش و خروجی ۱۷، طرح‌ها ۱۶ |
| لایهٔ ریپازیتوری | **وجود ندارد.** |
| دسترسی مستقیم روترها به DB | proposals ۴۷، users ۴۵، workflow ۳۷، tickets_core ۳۶، auth ۳۵، admin_gateways ۳۴ |
| سرویس‌هایی که DB را مستقیم می‌خوانند | privacy_service ۳۷، licensing_admin_service ۳۶، user_management_service ۲۴ |
| منطق کسب‌وکار درون روتر | proposals ۴۳۹ خط، tickets_core ۳۶۷، users ۳۵۰، admin ۳۱۲. کمک‌تابع‌هایی مثل `proposals._build_engine` و `payments._finalize_payment` |
| وابستگی‌های درهم | روترها تابع‌های خصوصی هم را صدا می‌زنند (`proposals._sync_wizard_kpis` از ai و analytics، `auth._issue` از sms_auth). چرخهٔ `entitlements ↔ internal_budget`. چرخهٔ هسته به روتر: `core/security.py:177` ← `routers/api_access` |
| مدل نابه‌جا | `OrganizationMembership` در `models/ticket.py:39`، ولی مفهوم IAM است و ۱۶ فایل در ۶ دامنه آن را می‌خوانند |
| کد مرده | ۴ فایل شِما (`schemas/financial|organization|user|proposal.py`) و ۳ مدل (`TicketRole`، `UserTicketAccess`، `DepartmentTicketConfig`) فراخوان ندارند |
| کارهای Celery | ۱۱ کار. مسیر `generate_report_task` در `celery_app.py:27` به کاری اشاره می‌کند که وجود ندارد |
| سازوکار روشن/خاموش | `platform_toggles` (کلید سراسری) و `FEATURE_CATALOG` (۱۲ کلید پولی) و `feature_gate`. اجرای سمت سرور ناقص است و `main.py` همیشه هر ۳۳ روتر را بار می‌کند |

### ۱.۲ سرویس بودجه (`services/budget/budget_svc`)

| یافته | شاهد |
|---|---|
| اندازه | ۷۵ مسیر (+ ۲ سلامت) در یک `routers.py` (۹۷۲ خط). حدود ۹٬۸۰۰ خط با مهاجرت‌ها. موتور `engine/*` (cost، revenue، rules، money) |
| پل HTTP به هسته | ۵ فراخوانی (`core_client.py`): context، org-users، usage، refund، events. با `X-Service-Key` |
| احراز هویت | JWT را خودش رمزگشایی می‌کند، با همان کلید و همان فهرست ابطال Redis. کش زمینه ۳۰ ثانیه است و هنگام خرابی هسته تا ۳۰۰ ثانیه |
| RLS | فقط `qortex.org_id` را تنظیم می‌کند (`rls.py:8-9`). شنوندهٔ سراسری `Session.after_begin` دارد، همان‌طور که هسته دارد |
| **خطر جدی** | مهاجرت ۰۲۵ بودجه تابع `qx_tenant_ok` را با بدنهٔ قدیمی بازنویسی می‌کند. اگر روزی روی پایگاه هسته اجرا شود، **RLS هسته ضعیف می‌شود** |
| رفتارهای متفاوت با هسته | شکل بدنهٔ ۴۲۲ و ۴۰۲ و HTTPException با `detail` دیکشنری؛ سرآیندهای امنیتی؛ throttle ندارد؛ `ETag` را expose می‌کند؛ پاسخ JSON معمولی است، نه ORJSON؛ میان‌افزار بازپرداخت سهمیه روی هر پاسخ ≥۴۰۰ |
| زمان‌بند | حلقهٔ asyncio با قفل advisory در lifespan (`main.py:22-56`)، هر ۶۰۰ ثانیه |
| تداخل مسیر | `/health/ready` و `/metrics` بودجه با همان مسیرهای هسته یکی‌اند. این دو فقط روی پورت داخلی ۸۱۰۰ بودند و Caddy بیرون نمی‌داد |
| برخورد جدول یا کلاس | **ندارد.** همهٔ جدول‌ها `budget_*` هستند و دو پایگاه جدا |

### ۱.۳ فرانت (`frontend/`)

| گروه | صفحه | نوع | وابستگی گذرا |
|---|---|---|---|
| `(site)` | ۲ (`/`، `/legal/[slug]`) + `api/public/*` + robots/sitemap | عمومی | ۲۷ فایل، ۱۰٬۸۵۹ خط |
| `(auth)` | ۳ (`/login`، `/register`، `/reset`) | عمومی، ولی وضعیت‌دار | ۳۷ فایل |
| `(console)` | ۴۸ صفحه زیر `/app/*` (بودجه ۱۱ صفحه) | واردشده | ۱۱۰ فایل، ۴۰٬۷۳۴ خط |

**گره‌های جداسازی:**
1. احراز هویت کاملاً سمت مشتری است. کوکی `qx_rt` با `SameSite=Strict` و `Path=/api/v1/auth` است، پس **ورود و ثبت‌نام باید با پنل هم‌مبدأ بمانند.**
2. `layout.tsx` ریشه و `providers.tsx` میان سایت و پنل مشترک‌اند.
3. service worker دامنهٔ `/` دارد.
4. صفحهٔ CMS پنل `POST /api/revalidate-site` را **بی‌احراز هویت** صدا می‌زند (یافتهٔ امنیتی).
5. زبان از راه localStorage مشترک است.

---

## ۲. ساختار هدف

```
qortex-mono/
├─ apps/
│  ├─ api/                         FastAPI — یک برنامه، ماژولار (هسته + بودجه)
│  │  ├─ app/
│  │  │  ├─ main.py                کارخانهٔ برنامه؛ ماژول‌های فعال را از رجیستری سوار می‌کند
│  │  │  ├─ kernel/                زیرساخت مشترک (فقط یک نسخه از هر چیز)
│  │  │  │  ├─ config/  db/  security/  rls/  i18n/  documents/ (pdf، xlsx، branding)
│  │  │  │  ├─ content_guard/  rate_limit/  observability/  errors/  tasks/ (celery)
│  │  │  │  └─ modules/            قرارداد ماژول، رجیستری، کلید روشن/خاموش
│  │  │  ├─ shared/                پایهٔ ریپازیتوری، واحد کار، صفحه‌بندی، شِماهای مشترک
│  │  │  └─ modules/
│  │  │     ├─ identity/           (نمونهٔ ساختار هر ماژول — بخش ۳)
│  │  │     ├─ …                    (فهرست بخش ۴)
│  │  │     └─ budget/
│  │  │        ├─ module.py  api/  schemas/  services/  repositories/  models/
│  │  │        ├─ engine/           موتور محاسبهٔ بودجه — بی‌تغییر
│  │  │        └─ migrations/       زنجیرهٔ جدا روی qortex_budget
│  │  ├─ migrations/               زنجیرهٔ هسته (alembic فعلی)
│  │  ├─ tests/                    tests_predeploy فعلی + آزمون‌های ماژول
│  │  ├─ Dockerfile  docker-entrypoint.sh  pyproject.toml
│  ├─ panel/                       Next.js — (auth) + (console) + /offline
│  └─ landing/                     Next.js — (site) + api/public/* + robots/sitemap
├─ packages/
│  ├─ ui/                          Icon، T، کامپوننت‌های مشترک
│  ├─ i18n/                        کاتالوگ و فایل‌های تولیدی زبان
│  ├─ api-client/                  کلاینت فعلی + انواع تولیدشده از OpenAPI
│  └─ finance-engine/              finance.ts (ویزارد، پیش‌نمایش زنده و VerdictCalculator لندینگ)
├─ infra/  compose/  caddy/  monitoring/  scripts/ (install، update، backup، restore…)
├─ tools/  tests/contract  tests/golden  docs/ (adr، changelog، reports)
└─ pyproject.toml (uv workspace)  package.json + pnpm-workspace.yaml  Makefile  .pre-commit-config.yaml
```

**نام پکیج پایتون:**
- `app` همان می‌ماند.
- `budget_svc` به `app.modules.budget` تبدیل می‌شود. این تنها تغییر نام گستردهٔ import است و در PR جدای خودش انجام می‌شود (بخش ۷، فاز ۳).

---

## ۳. الگوی هر ماژول (best practice برای FastAPI)

```
modules/<name>/
├─ module.py          مانیفست: نام، نسخه، پیشوند مسیر، کلید ویژگی، روترها، کارهای زمان‌بندی‌شده، پایگاه‌داده، وابستگی به ماژول‌های دیگر
├─ api/               کنترلرها: فقط ورودی و خروجی HTTP، وابستگی‌ها (احراز هویت، مجوز، gate)، فراخوانی سرویس، نگاشت خطای دامنه به HTTP
│  └─ <resource>.py   یک فایل برای هر منبع REST (مثلاً proposals.py، comments.py)
├─ schemas/           ریسورس‌ها: مدل‌های Pydantic v2 درخواست و پاسخ (همان شکل فعلی، بایت‌به‌بایت)
├─ services/          منطق کسب‌وکار و موارد استفاده. نه HTTP، نه SQL مستقیم. تراکنش با واحد کار
├─ repositories/      فقط دسترسی به داده (SQLAlchemy async)؛ یک ریپازیتوری برای هر aggregate
├─ models/            مدل‌های ORM همین ماژول
├─ contracts.py       رابط عمومی برای ماژول‌های دیگر (تابع‌ها و DTOها). تنها چیزی که بیرون import می‌کند
├─ tasks.py           کارهای Celery همین ماژول (اختیاری)
├─ errors.py          خطاهای دامنه
└─ tests/             آزمون واحد سرویس و ریپازیتوری
```

**قاعده‌های وابستگی** (با `import-linter` در CI اجباری):
1. `api → services → repositories → models`؛ هیچ لایه‌ای لایهٔ بالاتر را import نمی‌کند.
2. ماژول فقط `kernel/`، `shared/` و **`contracts.py` ماژول دیگر** را import می‌کند. هرگز `services`، `repositories` یا `models` ماژول دیگر را import نمی‌کند.
3. `kernel/` هیچ ماژولی را import نمی‌کند. این چرخهٔ فعلی `core/security.py → routers/api_access` را می‌شکند: وارونگی وابستگی با رابطی که ماژول ثبت می‌کند.
4. رخدادهای میان ماژولی (مثل رویدادهای بودجه به ممیزی و هشدار) از راه یک گذرگاه رخداد درون‌فرایندی ساده در `kernel` منتقل می‌شوند، با همان شِمای `contracts/budget-event.v1.schema.json`.

**روشن/خاموش ماژول:**
- مانیفست هر ماژول `feature_key` دارد، از همان `FEATURE_CATALOG` و `platform_toggles` موجود.
- رجیستری در زمان راه‌اندازی ماژول‌های **نصب‌شده** را سوار می‌کند (`QX_MODULES`، پیش‌فرض: همه).
- در زمان اجرا، gate هر ماژول همان `feature_gate` و `platform_toggles` فعلی است.
- **رفتار فعلی عوض نمی‌شود:** پیش‌فرض همه روشن است و همان‌جاهایی gate دارند که امروز دارند. تکمیل gateهای سمت سرورِ جاافتاده (users، roles، pipelines…) **قابلیت تازه** است و جداگانه تصمیم گرفته می‌شود (`docs/backlog.md`).

---

## ۴. فهرست پیشنهادی ماژول‌ها (موقت — با اسکرین‌شات کارفرما تطبیق داده می‌شود)

| # | ماژول | از کجا می‌آید | مسیر | یادداشت |
|---|---|---|---|---|
| 1 | `identity` | auth، auth_security، password_reset، licensing/sms_auth (ورود پیامکی)، user_management/accounts | ۲۲ | ورود پیامکی فقط جابه‌جا می‌شود، منطقش دست نمی‌خورد |
| 2 | `iam` (کاربر، سازمان، نقش) | users، user_management/* (users_admin، profiles، roles، org_structure، referral_links، alerts، analytics)، مدل `OrganizationMembership` | ۵۳ | بیشترین fan-in |
| 3 | `api_access` | api_access، user_management/api_keys | ۷ | |
| 4 | `proposals` (طرح تجاری + محاسبه) | proposals، calc، موتورهای finance_engine، financial_engine و financial_math | ۱۶ | موتورها بایت‌به‌بایت؛ مرجع مالی |
| 5 | `workflow` | workflow، review_flow | ۹ | |
| 6 | `validation` | validation، wizard_validation | ۹ | |
| 7 | `search` | search (فیلتر ذخیره‌شده، اشتراک) | ۹ | |
| 8 | `trash` | trash | ۱۱ | |
| 9 | `documents` | documents، storage | ۵ | |
| 10 | `observers` | observers | ۴ | |
| 11 | `ai_analytics` | ai، analytics، currency، ml | ۹ | |
| 12 | `reports` | reports، reporting، exports، report_scheduler | ۱۷ | golden PDF و اکسل |
| 13 | `licensing` (لایسنس، پرداخت، درگاه پیامک) | licensing/* بجز sms_auth | ۳۵ | **فقط جابه‌جایی** — اثرانگشت AST نگهبان است |
| 14 | `entitlements` | entitlements، entitlement_guard، feature_catalog | ۵ | |
| 15 | `tickets` | tickets/* | ۳۲ | |
| 16 | `backup` | backup، gdrive | ۱۰ | |
| 17 | `privacy` (حریم خصوصی و انطباق) | privacy، access_review، audit_retention | ۱۰ | |
| 18 | `platform` (مدیریت، کلیدها، فضای کار) | admin، platform، workspace | ۱۲ | |
| 19 | `site` (محتوای سایت و عمومی) | site_content، public | ۸ | |
| 20 | `org_hierarchy` | org_hierarchy | ۶ | |
| 21 | `budget` | services/budget کامل | ۷۵ | پایگاه جدا؛ بخش ۵ |
| — | پل داخلی بودجه | internal_budget (۵ مسیر، پنهان از طرح) | ۵ | **مسیرها می‌مانند** (جزو قرارداد)، ولی خود ماژول بودجه دیگر از آن‌ها استفاده نمی‌کند |
| | **جمع** | | **۳۶۸ + ۱** | باید با اسنپ‌شات برابر بماند |

---

## ۵. طرح ادغام بودجه به‌عنوان ماژول (با پایگاه جدا)

1. **دو موتور پایگاه‌داده در یک برنامه:**
   - `kernel/db` دو engine و دو sessionmaker می‌سازد: هسته و بودجه.
   - مخزن‌های ماژول بودجه فقط session بودجه را می‌گیرند.
   - `Base` جدا می‌ماند (دو `DeclarativeBase`).
2. **RLS:**
   - شنوندهٔ `after_begin` هر کدام فقط به **کلاس session خودش** وصل می‌شود، نه سراسری به `Session`.
   - بودجه همان `qortex.org_id` را تنظیم می‌کند، با همان نقش `qortex_app`.
   - ۱۹۴ بررسی جداسازی و بررسی‌های RLS بودجه دوباره اجرا می‌شوند.
3. **حذف پل HTTP:**
   - `core_client` با یک «دروازهٔ هسته»ی درون‌فرایندی (`modules/budget/gateway.py`) جایگزین می‌شود که فقط از `contracts.py` ماژول‌های `iam`، `entitlements` و `platform` استفاده می‌کند.
   - **همان معنا را حفظ می‌کند:** زمینهٔ کاربر، سهمیه و بازپرداخت با همان دفتر Redis، و بدنه‌های دقیق ۴۰۲ و ۴۰۹.
   - مسیرهای ۵ تایی `/internal/budget/*` برای حفظ قرارداد می‌مانند.
   - هشدار: قاعدهٔ MFA مدیر کل در `get_current_user` به مسیر درخواست نگاه می‌کند. دروازه باید همان نتیجهٔ امروز (مسیر `/internal/budget/context`) را بدهد. برایش آزمون جدا نوشته می‌شود.
4. **خطاها و میان‌افزارها با دامنهٔ مسیر:**
   - پاسخ‌های زیر `/api/v1/budget/*` باید عیناً همان بمانند: شکل ۴۲۲، ۴۰۲ و `detail` دیکشنری، سرآیندها، `ETag`، و JSON معمولی به‌جای ORJSON.
   - برای این، یک `APIRouter` با `route_class` و handlerهای مخصوص پیشوند بودجه ساخته می‌شود.
   - throttle سراسری هسته روی بودجه اعمال **نمی‌شود**، چون امروز هم نمی‌شود و اعمالش ۴۲۹ تازه می‌سازد.
   - اثبات: `probe.anon.json` و نمونه‌پاسخ‌های با ورود.
5. **content_guard و safe_xlsx:**
   - یک نسخهٔ مرجع، **با سخت‌گیرانه‌ترین ترکیب**: بررسی‌های PDF هسته + سقف متن بلند بودجه + بررسی سلول اکسل بودجه.
   - این برای مسیرهای بودجه سخت‌گیرتر از امروز است. طبق قاعدهٔ ۸ مجاز است، ولی صریح در PR اعلام می‌شود.
6. **زمان‌بند گزارش:**
   - گام اول: همان حلقهٔ lifespan با قفل advisory، تا رفتار عین امروز بماند.
   - گام بعد (جدا): انتقال به Celery beat.
7. **مهاجرت‌ها:**
   - زنجیرهٔ بودجه در `modules/budget/migrations` با `version_table=budget_alembic_version`.
   - `env.py` آن نگهبانی دارد که **اجرا روی پایگاهی جز `qortex_budget` را رد کند**، به‌خاطر خطر `qx_tenant_ok`.
8. **استقرار:**
   - کانتینر `budget` و بلوک Caddy آن حذف می‌شوند، ولی **فقط پس از** یک دورهٔ اجرای موازی روی staging با probe برابر.
   - تا آن زمان، Dockerfile بودجه برای بازگشت سریع نگه داشته می‌شود.
   - پشتیبان (`backup.sh`) همچنان دو dump می‌گیرد.

---

## ۶. جداسازی فرانت: landing و panel

| اپ | محتوا |
|---|---|
| `apps/landing` | `(site)`، `api/public/*`، robots، sitemap، `/legal/*` |
| `apps/panel` | `(auth)`، `(console)`، `/offline`، `api/revalidate-site`، service worker |
| `packages/ui`، `packages/i18n`، `packages/finance-engine`، `packages/api-client` | کد مشترک |

- **نشانی‌ها عوض نمی‌شوند:**
  - Caddy مسیرها را به اپ مربوط می‌فرستد: `/`، `/legal/*`، `/api/public/*`، `/robots.txt` و `/sitemap.xml` به landing؛ بقیه به panel.
  - برای جلوگیری از برخورد `/_next/*`، landing یک `assetPrefix` جدا می‌گیرد (مثلاً `/_landing`).
  - پیشنهاد جایگزین: دامنهٔ جدا برای پنل (`app.<domain>`). این نشانی‌ها را عوض می‌کند و تصمیمش با شماست.
- **ورود، ثبت‌نام و بازیابی** در panel می‌مانند (کوکی `SameSite=Strict` روی همان مبدأ).
- **`/api/revalidate-site`:**
  - به یک فراخوانی داخلی از panel به landing با توکن تبدیل می‌شود.
  - امروز این endpoint **بی‌احراز هویت** است. افزودن توکن، سخت‌گیری امنیتی است و در PR اعلام می‌شود.
- **service worker** مال panel است. لندینگ فقط کش معمولی HTTP دارد.
- **قانون ۴ پلن اصلی (UI و UX عوض نمی‌شود):** همهٔ صفحه‌ها عیناً همان می‌مانند. اثبات: پیمایش ۲۴۵ صفحه، موبایل ۲۰۲ بازدید و آزمون‌های مرورگر full-run.

---

## ۷. فازها و PRها

هر PR فقط وقتی پذیرفته می‌شود که **همهٔ** این‌ها سبز باشند، با همان کانتینر آزمون فاز ۰:
- `full-run.sh` برابر خط پایه: ۵۶۲/۱، ۱۹۴، ۱۹۰/۱۹۰، ۶۶٫۲٪
- `snapshot.py check`: ۰ اختلاف
- `probe` برابر
- golden: ۰ اختلاف
- مرجع مالی: ۰ اختلاف

| فاز | کار | PRها (تقریبی) | ریسک |
|---|---|---|---|
| **۱. چیدمان و ابزار** | `git mv`: `backend` به `apps/api`، `services/budget` به `apps/budget` (موقت، تا فاز ۳)، `frontend` به `apps/panel`، و compose، Caddy و اسکریپت‌ها به `infra/`. همچنین uv و pnpm workspace، Makefile، pre-commit و CI با فیلتر مسیر | ۶–۸ | **سرور:** نام پروژهٔ compose و volumeها، جای فایل‌های `.env`، و cron پشتیبان (بخش ۸) |
| **۲. هستهٔ مشترک (`kernel`)** | یکی کردن ۹ ماژول تکراری؛ پایهٔ ریپازیتوری و واحد کار؛ رجیستری و مانیفست ماژول؛ شکستن چرخهٔ `core/security → routers` | ۴–۶ | content_guard: ترکیب سخت‌گیرانه |
| **۳. بودجه به‌عنوان ماژول** | بخش ۵: دو engine، دروازهٔ درون‌فرایندی، handlerهای با دامنهٔ مسیر، زمان‌بند، مهاجرت، Caddy و compose | ۵–۷ | MFA، بدنهٔ خطا، throttle، RLS |
| **۴. ماژولار کردن دامنه‌های هسته** | هر ماژول یک PR: جدا کردن روتر، سرویس، ریپازیتوری و شِما، `contracts.py`، و قاعدهٔ import-linter. ترتیب از کم‌خطر به پرخطر: site، workspace و platform، observers، trash، search، documents، org_hierarchy، validation، workflow، reports، ai_analytics، backup، privacy، api_access، entitlements، tickets، iam، identity، proposals. آخر از همه licensing، فقط جابه‌جا | ۲۰–۲۲ | proposals و iam (fan-in بالا) |
| **۵. فرانت: landing و panel** | packages مشترک، دو اپ، Caddy مسیرمحور، revalidate با توکن | ۴–۵ | بی‌احراز هویت بودن revalidate، service worker |
| **۶. تحویل** | فازهای بعدی پلن الف: CI/CD، staging، استقرار بدون قطعی، پایش و پشتیبان | — | |

**پاک‌سازی کد مرده:** ۴ فایل شِما، ۳ مدل بی‌استفاده و مسیر Celery بی‌کار **حذف نمی‌شوند**. فقط در `docs/monorepo-report.md` فهرست می‌شوند و حذفشان جدا تصمیم گرفته می‌شود (قانون ۹).

---

## ۸. ریسک‌ها و تصمیم‌های باز

**تصمیم‌های گرفته‌شده (۲۶ آذر):**

| موضوع | تصمیم |
|---|---|
| مسیریابی landing و panel | یک دامنه، تقسیم بر اساس مسیر در Caddy. نشانی‌ها ثابت می‌مانند |
| نسخهٔ پایتون | ایمیج‌ها و CI به **3.13** می‌روند. آزمون‌ها عوض نمی‌شوند (PR جدا روی خط پایه) |
| `.env` سرور | `update.sh` یک بار، به‌شکل تکرارپذیر، آن‌ها را `mv` می‌کند. اجازهٔ ۶۰۰ حفظ می‌شود. اگر هر دو مسیر هستند و فرق دارند، متوقف می‌شود |
| اسکریپت‌های ریشه | سه پوشش یک‌خطی `install.sh`، `update.sh` و `backup.sh` در دورهٔ گذار می‌مانند |
| نام پروژهٔ compose روی سرور | `update.sh` آن را از برچسب `com.docker.compose.project` کانتینر در حال اجرا می‌خواند و صادر می‌کند. اگر نخواند، متوقف می‌شود. نیازی به دانستن نام پوشه نیست |

**تصمیم‌های هنوز باز:**

1. **اسکرین‌شات فهرست ماژول‌ها:** بخش ۴ با آن تطبیق داده می‌شود.
2. **مسیریابی landing و panel:** مسیرمحور روی یک دامنه (نشانی‌ها ثابت، پیشنهاد) یا دامنهٔ جدا برای پنل.
3. **سرور تولید** (از نقشهٔ قبلی، هنوز باز):
   - نام پوشهٔ نصب، یعنی نام پروژهٔ compose و volumeها
   - جابه‌جایی `backend/.env` و `services/budget/.env`
   - سه شیم ریشه برای cron و `update.sh`
   - محیط staging برای تمرین `update.sh` و اجرای موازی بودجه
4. **نسخهٔ پایتون:** ایمیج و CI روی 3.12 هستند، ولی اثرانگشت‌های لایسنس 3.13 می‌خواهند (`docs/baseline.md`، ریسک ۳). پیشنهاد: ایمیج آزمون و CI روی 3.13، یا اثرانگشت مستقل از نسخه. این تغییر آزمون است و تأیید جدا می‌خواهد.
5. **رفتارهایی که با یکی شدن «سخت‌گیرتر» می‌شوند:** content_guard در بودجه، و توکن برای revalidate. مجاز طبق قاعدهٔ ۸، ولی صریح اعلام می‌شود.
6. **«قابلیت تازه»ها** به `docs/backlog.md` می‌روند و جزو این پلن نیستند: gateهای سمت سرورِ جاافتاده، ویزارد `wizard_steps` سمت سرور، انتقال زمان‌بند به Celery و حذف کد مرده.
7. **حجم کار:** حدود ۴۰–۵۰ PR کوچک. هر PR با همان کانتینر آزمون و همان معیارها سنجیده می‌شود.

---

## ۹. گام بعدی

> **وضعیت (۲۶ آذر، شب):** فاز ۱ تا ۳ و جابه‌جایی همهٔ دامنه‌ها در فاز ۴ انجام شده و با اجرای کامل ۲۹ گام سنجیده شده است (`docs/restructure-progress.md`). لایه‌بندی کامل ماژول‌ها (جز site)، فاز ۳C و فازهای ۵ و ۶ باقی‌اند.

1. دریافت اسکرین‌شات‌ها و تطبیق بخش ۴.
2. تأیید این پلن و تصمیم‌های بخش ۸.
3. آغاز فاز ۱ با نقشهٔ دقیق «مسیر فعلی ← مسیر جدید»، که از `docs/monorepo-plan.md` قبلی با چیدمان تازه به‌روز می‌شود. پیش از اولین `git mv` دوباره منتظر تأیید می‌مانم.
