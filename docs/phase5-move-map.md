# فاز ۵ — نقشهٔ جداسازی landing و panel (پیش از هر `git mv`)

**تاریخ:** ۲۷ آذر ۱۴۰۵ (2026-12-17) · **شاخه‌ای که ساخته می‌شود:** `refactor/phase5-landing-panel` (از `refactor/phase3-budget-module`) · **وضعیت:** گام ۰ و ۱ انجام شد (بخش ۸). گام ۲ (`packages/i18n`) منتظر تصمیم کارفرما است.

تصمیم‌های گرفته‌شده (۲۶ آذر): یک دامنه، تقسیم بر اساس مسیر در Caddy؛ نشانی‌ها عوض نمی‌شوند؛ UI و UX عیناً همان می‌ماند (`docs/restructure-plan.md` بخش ۶).

## ۱. وضع امروز

- `apps/panel` یک اپ Next.js 15 (React 19) است با چهار گروه مسیر: `(site)`، `(auth)`، `(console)` و `offline`، به‌علاوهٔ `api/public/{rates,stats}`، `api/revalidate-site`، `robots.ts` و `sitemap.ts`.
- آزمون‌های مرورگر اجرای کامل (auth، i18n، captcha، apidemo، ensweep، mobile، e2e_full، sweep) Next را اجرا نمی‌کنند. `tools/predeploy/app-e2e/build.mjs` کل `apps/panel/src` را با esbuild می‌سازد و فهرست مسیرها را از همان درخت می‌خواند (`gen-routes.mjs`). صفحه‌های سایت هم از همین راه آزموده می‌شوند.

## ۲. بستهٔ وابستگی صفحه‌های سایت

بستهٔ import از نقطه‌های ورود لندینگ (`(site)/*`، `api/public/*`، `robots.ts`، `sitemap.ts`): **۳۵ فایل**.

**فقط لندینگ (۲۴)؛ با `git mv` به `apps/landing/src/` می‌روند:**
`app/(site)/layout.tsx`، `app/(site)/page.tsx`، `app/(site)/legal/[slug]/page.tsx`، `app/api/public/rates/route.ts`، `app/api/public/stats/route.ts`، `app/robots.ts`، `app/sitemap.ts`، `components/site/*` (۱۰ فایل)، `lib/server-api.ts`، `lib/site-media.ts`، `lib/budget/i18n-en.ts`، `lib/generated/{extra-icons,i18n-extra}.ts`، `lib/i18n/{catalog,engine}.ts`.

برخی از این‌ها (`lib/i18n/{catalog,engine}`، `lib/generated/i18n-extra`، `lib/budget/i18n-en`) را پنل هم از راه فایل‌های مشترک می‌خواند. پس جای واقعی‌شان `packages/i18n` است، نه لندینگ (بخش ۳).

**مشترک با پنل (۱۱)؛ به `packages/*` می‌روند و هر دو اپ از آن‌جا می‌خوانند:**

| فایل | بستهٔ مقصد | فراخوان در پنل |
|---|---|---|
| `components/ui/Icon.tsx`، `components/ui/T.tsx`، `lib/generated/icon-paths.ts` | `packages/ui` | error، not-found، offline، (auth)، (console) |
| `lib/i18n/index.tsx`، `lib/generated/i18n-en.ts`، `lib/site-i18n.ts` (+ catalog، engine، i18n-extra، budget/i18n-en) | `packages/i18n` | providers، (console)، account |
| `lib/engine/finance.ts` | `packages/finance-engine` | (console)، wizard (**موتور مالی: بایت‌به‌بایت، مرجع مالی TypeScript نگهبان است**) |
| `lib/format.ts`، `lib/selectors.ts`، `lib/site-content.ts`، `lib/generated/seed.ts` | `packages/ui` یا `packages/site-content` | (console)، shell، store، api |

## ۳. ساختار هدف

```
apps/landing/   Next.js: (site)، api/public/*، robots، sitemap، layout و providers سبک خودش، assetPrefix=/_landing
apps/panel/     Next.js: (auth)، (console)، offline، api/revalidate-site، service worker
packages/ui/  packages/i18n/  packages/finance-engine/  packages/site-content/  packages/api-client/ (موجود)
```

- واردکردن‌ها از `@/lib/...` به `@qortex/ui`، `@qortex/i18n` و مانند آن تغییر می‌کند (pnpm workspace، `transpilePackages` در Next). محتوای فایل‌ها عوض نمی‌شود.
- `apps/landing` لایهٔ ریشهٔ خودش را دارد: همان `globals.css` و همان فونت و تم، تا ظاهر صفحه عیناً بماند.

## ۴. زیرساخت

| چیز | تغییر | بازگشت |
|---|---|---|
| compose | **سرویس تازهٔ `landing`** (ایمیج از `apps/landing/Dockerfile`، همان الگوی پنل) | یک خط در Caddy |
| Caddy | `/`، `/legal/*`، `/api/public/*`، `/robots.txt`، `/sitemap.xml` و `/_landing/*` به `landing:3000`؛ بقیه به پنل | برگرداندن همان بلوک |
| `/api/revalidate-site` | در پنل می‌ماند و لندینگ را با **توکن** صدا می‌زند. امروز بی‌احراز هویت است؛ افزودن توکن سخت‌گیری امنیتی است و جدا اعلام می‌شود | — |
| service worker | فقط پنل. لندینگ کش HTTP عادی دارد | — |
| CI | build هر دو اپ؛ فیلتر مسیر | — |

## ۵. ابزار آزمون (تغییر ابزار، نه آزمون)

- `tools/predeploy/app-e2e/build.mjs` و `gen-routes.mjs` هر دو درخت (`apps/landing/src` و `apps/panel/src`) را در یک بستهٔ پیش‌نمایش می‌سازند. فهرست مسیرها همان ۴۹ مسیر پیمایش و ۴۸ مسیر apidemo می‌ماند.
- `extract_frontend.mjs` (قرارداد فرانت و بک‌اند) و `i18n-audit` روی هر دو درخت اجرا می‌شوند. معیار: همان ۲۸۱ فراخوانی و ۰ مورد.
- معیار پذیرش: اجرای کامل ۲۹/۲۹ برابر خط پایه، پیمایش ۲۴۵ بازدید با ۰ مشکل، موبایل ۲۰۲ بازدید با ۰ مشکل، مرجع مالی TypeScript با ۰ اختلاف، و `next build` هر دو اپ.

## ۶. ترتیب کامیت‌ها (هر کدام با آزمون سریع و قرارداد)

1. `packages/finance-engine` (فقط جابه‌جایی؛ مرجع مالی TS ۰ اختلاف)
2. `packages/i18n`
3. `packages/ui` و `packages/site-content`
4. `git mv` فایل‌های فقط-لندینگ به `apps/landing`، به‌همراه اسکلت Next لندینگ
5. ابزار پیش‌نمایش و قرارداد روی دو درخت
6. compose و Caddy و توکن revalidate
7. اجرای کامل، `next build` هر دو اپ، گزارش

## ۷. تصمیم‌های لازم پیش از شروع

1. **سرویس تازهٔ `landing` در compose** (یک کانتینر بیشتر روی سرور پس از استقرار) — تأیید؟
2. **توکن برای `/api/revalidate-site`** (سخت‌گیری امنیتی؛ متغیر تازهٔ `.env` پنل و لندینگ که `setup-env.sh` می‌سازد) — تأیید؟
3. **`assetPrefix=/_landing`** برای جلوگیری از برخورد `/_next/*` — یا دامنهٔ جدای پنل (`app.<domain>`) که نشانی‌ها را عوض می‌کند؟

## ۸. پیشرفت (۲۷ آذر)

| گام | کامیت | نتیجه |
|---|---|---|
| اصلاح ساخت پنل (پیش‌موجود در v8.4.2) | `ff3d762` روی `fix/panel-build-lint` | `next build` پنل در v8.4.2 روی سه خطای ESLint (دو import و یک ثابتِ بی‌استفاده) می‌افتاد؛ ایمیج وب اصلاً ساخته نمی‌شد. ساخت خود v8.4.2 (`fce3061`) همین سه خطا را داد. اصلاح بی تغییر رفتار؛ ساخت پس از آن موفق (۵۵/۵۵ صفحهٔ ایستا) |
| ۰. ساخت ایمیج پنل از ریشهٔ مخزن | `5b64a74` | `apps/panel/Dockerfile.dockerignore` (زمینهٔ ساخت ۴٫۵MB). پاسخ ۸ صفحه با ساخت قبلی یکی است |
| ۱. `packages/finance-engine` | `cacc8e6` | جابه‌جایی بایت‌به‌بایت؛ مسیر قدیم فقط re-export است. جدول مسیرهای `next build` (۶۵ خط اندازه) یکسان؛ مرجع مالی TS با تلورانس ۰ اختلاف؛ اجرای کامل **۲۹/۲۹** (`qx-run-p8`) |

**گام ۲ متوقف است.** فایل‌های i18n (`lib/i18n/{catalog,engine,index}`، `lib/generated/{i18n-en,i18n-extra,seed}`، `lib/budget/i18n-en`) را آزمون‌ها و چک‌لیست با **مسیر و متن** می‌خوانند:
- `test_round6` متن catalog و i18n-extra را می‌خواند؛
- `test_v839_hardening` یک فایل generated را می‌خواند؛
- بند ۲۵۶ چک‌لیست الگویی در `lib/i18n/catalog.ts` می‌جوید؛
- `i18n_fe_check.mts` آن‌ها را با مسیر نسبی import می‌کند.

re-export برای import کار می‌کند، ولی برای آزمونی که متن فایل را می‌خواند نه. لندینگ بی i18n ساخته نمی‌شود. پس ادامهٔ فاز ۵ همان تصمیم «آزمون‌ها همان الگو را در جای تازهٔ فایل بخوانند» را لازم دارد که برای لایه‌بندی بک‌اند هم باز است. فایل‌های بی‌ارجاع (`components/ui/{Icon,T}`، `icon-paths`، `format`، `selectors`، `site-content`، `site-i18n`، `server-api`، `site-media`) آزادند، ولی بعضی‌شان خود به i18n وابسته‌اند.
