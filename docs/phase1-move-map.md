# فاز ۱ — نقشهٔ دقیق جابه‌جایی (چیدمان و ابزار)

تاریخ: ۲۶ آذر ۱۴۰۵ · شاخهٔ اجرا: `plan-a/monorepo` (از `plan-a/baseline` + PR پایتون 3.13)
پلن مادر: `docs/restructure-plan.md`، بخش ۷، فاز ۱ · وضعیت: **منتظر تأیید؛ هیچ `git mv` انجام نشده است.**

این نقشه جای `docs/monorepo-plan.md` قبلی را می‌گیرد. یافته‌های گام ۱ آن (وابستگی‌های مسیر در compose، Dockerfile، CI، اسکریپت‌ها، آزمون‌ها و Caddy) همچنان معتبرند و این‌جا تکرار نمی‌شوند. فقط **مقصدها** با تصمیم‌های ۲۶ آذر عوض شده‌اند.

## ۱. جدول جابه‌جایی

| کامیت | مسیر فعلی | مسیر جدید | یادداشت |
|---|---|---|---|
| ۱ docs | ۱۸ `CHANGES-*.md` | `docs/changelog/` | |
| | ۴ `REPORT-*`، `AUDIT-*`، `SECURITY-REVIEW-FA.md`، `CHECKLIST-v8.4.2-FA.md` | `docs/reports/` | |
| | `TEST-DEBUG-PLAYBOOK-FA.md` | `docs/TEST-DEBUG-PLAYBOOK-FA.md` | |
| ۲ infra | `docker-compose.prod.yml` | `infra/compose/docker-compose.prod.yml` | با `--project-directory` ریشه و `name: ${COMPOSE_PROJECT_NAME}` (بخش ۳) |
| | `Caddyfile` | `infra/caddy/Caddyfile` | |
| | `tools/monitor/stack/**`، `health-alert.sh`، `tests/` | `infra/monitoring/**` | |
| | `install.sh`، `update.sh`، `backup.sh` | `infra/scripts/` | **+ سه پوشش یک‌خطی در ریشه** |
| | `tools/backup/**`، `tools/setup-env.sh`، `tools/server-status.sh`، `tools/lib/qx-env.sh`، `tools/db/`، `tools/db-clean/**` | `infra/scripts/{backup,lib,db,db-clean}/…` | |
| | `tools/verify-backup.sh` | **بی‌تغییر** | در پیام کاربرنمای بودجه آمده است |
| ۳ panel | `frontend/**` (۲۲۶ فایل) | `apps/panel/**` | جدا شدن landing در فاز ۵ است |
| ۴ budget | `services/budget/**` (۶۱ فایل) | `apps/budget/**` | **موقت**؛ در فاز ۳ به `apps/api/app/modules/budget` می‌رود |
| ۵ api | `backend/**` (۳۱۳ فایل) | `apps/api/**` | نام پکیج `app`، پوشهٔ `alembic/` و `tests_predeploy/` در این فاز همان می‌مانند |
| ۶ tools و tests | `tools/predeploy/**`، `tools/loadtest`، `tools/supply-chain`، `tests/contract`، `tests/golden` | بی‌جابه‌جایی | فقط مسیرهای داخلشان اصلاح می‌شود |
| — | `README.md`، `VERSION`، `.env.example`، `contracts/` | بی‌تغییر | `README.md` شمارهٔ نسخه را نگه می‌دارد، چون آزمون `test_v837_ops` آن را می‌خواند |

## ۲. فایل‌هایی که مسیر داخلشان اصلاح می‌شود (نامزدها، بر اساس grep روی خط پایهٔ فعلی)

| کامیت | فایل نامزد |
|---|---:|
| ۱ docs | 9 |
| ۲ infra | 62 |
| ۳ panel | 57 |
| ۴ budget | 46 |
| ۵ api | 112 |

فهرست فایل‌به‌فایل در پیوست الف آمده است.

**قواعد:**
- در کد آزمون فقط ثابت‌های مسیر عوض می‌شوند، و هر فایل آزمونِ اصلاح‌شده با دلیل در `docs/monorepo-report.md` ثبت می‌شود.
- در کد اپ، docstringها و پیام‌های کاربرنما دست نمی‌خورند و در فهرست استثنای grep پذیرش می‌آیند.

## ۳. ایمنی سرور (تصمیم‌های ۲۶ آذر)

1. **نام پروژهٔ compose:**
   - `qx_compose` به `docker compose --project-directory <ریشه> -f infra/compose/docker-compose.prod.yml` تبدیل می‌شود.
   - `update.sh` پیش از هر کار، نام پروژه را از برچسب `com.docker.compose.project` کانتینر `db` در حال اجرا می‌خواند و صادر می‌کند. اگر نتواند، متوقف می‌شود.
   - volumeهای `db-data`، `redis-data`، `api-storage`، `caddy-data` و `caddy-config` با همان نام وصل می‌شوند.
2. **`.env`:**
   - گام یک‌بارهٔ `update.sh`، پیش از هر فرمان compose: `backend/.env` به `apps/api/.env`، و `services/budget/.env` به `apps/budget/.env` می‌رود.
   - جابه‌جایی با `mv` است، نه کپی. اجازهٔ ۶۰۰ حفظ می‌شود.
   - اگر هر دو مسیر هستند و فرق دارند، متوقف می‌شود. اجرای دوباره بی‌اثر است.
3. **پوشش‌های ریشه:** `install.sh`، `update.sh` و `backup.sh` هر کدام `exec bash infra/scripts/<همان> "$@"` می‌کنند. cron شبانه و `deploy.yml` بی‌تغییر کار می‌کنند.
4. **mode اجرایی:** پس از هر `git mv`، `git ls-files -s` باید همان ۱۹ فایل `100755` را نشان دهد (درس فاز ۰).

## ۴. معیار پذیرش هر کامیت

همه با کانتینر `qx-baseline-runner` روی `git archive` شاخه، که mode را نگه می‌دارد:

| معیار | انتظار |
|---|---|
| `full-run.sh` | ۵۶۲/۱، ۱۹۴، ۱۹۰/۱۹۰، ۶۶٫۲٪ |
| `snapshot.py check` | ۰ اختلاف |
| `make_golden.py --check` | ۰ |
| `make_reference.py --check` | ۰ (با یک نسخهٔ Node) |
| `docker build` سه ایمیج | بی‌خطا |
| `smoke.sh` | هر دو سرویس سالم |
| grep مسیر قدیمی پس از کامیت ۵ | ۰ (بجز تاریخچه و فهرست استثنا) |

**تمرین `update.sh` از ساختار قدیم به جدید:**
- روی یک کپی محلی از نصب قدیمی (یک پشتهٔ compose با دادهٔ نمونه و `.env`های قدیمی): هیچ ردیفی کم یا زیاد نشود و volumeها همان بمانند.
- تمرین روی staging واقعی، وقتی فراهم شد.

---

## پیوست الف — فهرست فایل‌به‌فایل نامزدهای اصلاح مسیر

### کامیت ۱ — docs — 9 فایل

<details><summary>فهرست</summary>

- `.env.example`
- `backend/.env.example`
- `backend/tests_predeploy/test_v8312_audit.py`
- `backend/tests_predeploy/test_v837_ops.py`
- `backend/tests_predeploy/test_v838_audit.py`
- `backend/tests_predeploy/test_v839_hardening.py`
- `tools/predeploy/app-e2e/demo_sms_e2e.py`
- `tools/predeploy/local/full-run.sh`
- `tools/predeploy/regression/items.py`

</details>

### کامیت ۲ — infra — 62 فایل

<details><summary>فهرست</summary>

- `.env.example`
- `.github/workflows/ci.yml`
- `.github/workflows/deploy-self-hosted.yml`
- `.github/workflows/deploy.yml`
- `Caddyfile`
- `backend/.dockerignore`
- `backend/app/main.py`
- `backend/app/tools/check_keys.py`
- `backend/app/tools/reset_2fa.py`
- `backend/app/tools/storage_to_s3.py`
- `backend/app/version.py`
- `backend/docker-entrypoint.sh`
- `backend/tests_predeploy/test_runall_skip.py`
- `backend/tests_predeploy/test_v82_deploy.py`
- `backend/tests_predeploy/test_v8310_phase1.py`
- `backend/tests_predeploy/test_v8311_rls_identity.py`
- `backend/tests_predeploy/test_v8312_audit.py`
- `backend/tests_predeploy/test_v837_ops.py`
- `backend/tests_predeploy/test_v838_audit.py`
- `backend/tests_predeploy/test_v839_hardening.py`
- `backend/tests_predeploy/test_v840.py`
- `backup.sh`
- `docker-compose.prod.yml`
- `frontend/src/components/live/BackupLive.tsx`
- `frontend/src/lib/api/client.ts`
- `frontend/src/lib/server-api.ts`
- `install.sh`
- `services/budget/budget_svc/i18n_en.json`
- `services/budget/budget_svc/main.py`
- `tools/backup/check-backup.sh`
- `tools/backup/restore.sh`
- `tools/backup/schedule.sh`
- `tools/backup/tests/fake_compose.sh`
- `tools/backup/tests/fake_docker_inspect.sh`
- `tools/backup/tests/fakebin/docker`
- `tools/backup/tests/test_backup_live.py`
- `tools/backup/tests/test_restore_live.py`
- `tools/backup/verify-backup.sh`
- `tools/db-clean/demo-data.sh`
- `tools/db-clean/tests/test_demo_data.py`
- `tools/db-clean/tests/test_prepared_sql_live.py`
- `tools/db-clean/tests/test_rls_live.py`
- `tools/db-clean/tests/test_upgrade_from_v82_live.py`
- `tools/db/create_app_role.sql`
- `tools/lib/qx-env.sh`
- `tools/monitor/health-alert.sh`
- `tools/monitor/stack/alertmanager/alertmanager.yml`
- `tools/monitor/stack/docker-compose.monitoring.yml`
- `tools/monitor/stack/prometheus/alerts.yml`
- `tools/monitor/stack/prometheus/prometheus.yml`
- `tools/monitor/stack/up.sh`
- `tools/monitor/tests/test_stack_live.py`
- `tools/predeploy/healthchecks/test_healthchecks_live.py`
- `tools/predeploy/local/full-run.sh`
- `tools/predeploy/regression/items.py`
- `tools/predeploy/regression/run_checklist.py`
- `tools/predeploy/run-all.sh`
- `tools/server-status.sh`
- `tools/setup-env.sh`
- `tools/supply-chain/pin.sh`
- `tools/verify-backup.sh`
- `update.sh`

</details>

### کامیت ۳ — apps/panel — 57 فایل

<details><summary>فهرست</summary>

- `.github/dependabot.yml`
- `.github/workflows/ci.yml`
- `.gitignore`
- `backend/app/core/common_passwords.py`
- `backend/app/core/config.py`
- `backend/app/core/password_policy.py`
- `backend/app/i18n_en.json`
- `backend/app/routers/backup.py`
- `backend/app/routers/licensing/payments.py`
- `backend/app/services/finance_engine.py`
- `backend/app/services/gdrive_oauth.py`
- `backend/app/services/membership_rules.py`
- `backend/app/services/wizard_validation.py`
- `backend/tests_predeploy/test_bundle_budget.py`
- `backend/tests_predeploy/test_engine_parity.py`
- `backend/tests_predeploy/test_gdrive_oauth.py`
- `backend/tests_predeploy/test_irr_bep_edges.py`
- `backend/tests_predeploy/test_round4_static.py`
- `backend/tests_predeploy/test_round6.py`
- `backend/tests_predeploy/test_round8.py`
- `backend/tests_predeploy/test_terms_source.py`
- `backend/tests_predeploy/test_v82_deploy.py`
- `backend/tests_predeploy/test_v8310_phase1.py`
- `backend/tests_predeploy/test_v8312_audit.py`
- `backend/tests_predeploy/test_v837_ops.py`
- `backend/tests_predeploy/test_v838_audit.py`
- `backend/tests_predeploy/test_v839_hardening.py`
- `backend/tests_predeploy/test_v841.py`
- `backend/tests_predeploy/test_v842.py`
- `docker-compose.prod.yml`
- `frontend/src/app/(auth)/login/page.tsx`
- `frontend/src/lib/budget/fixture.ts`
- `frontend/src/lib/budget/review-flow.ts`
- `frontend/src/lib/budget/service.ts`
- `frontend/src/lib/i18n/catalog.ts`
- `services/budget/budget_svc/i18n_en.json`
- `services/budget/tools/make_frontend_fixture.py`
- `tests/golden/finance/make_reference.py`
- `tools/predeploy/app-e2e/build.mjs`
- `tools/predeploy/app-e2e/demo_sms_e2e.py`
- `tools/predeploy/app-e2e/src/App.tsx`
- `tools/predeploy/auth-e2e/run_auth_e2e.py`
- `tools/predeploy/bundle-size.mjs`
- `tools/predeploy/contract/check_contract.py`
- `tools/predeploy/contract/extract_frontend.mjs`
- `tools/predeploy/fixtures/make_fixtures.py`
- `tools/predeploy/i18n_auth_audit.py`
- `tools/predeploy/i18n_fe_check.mts`
- `tools/predeploy/local/full-run.sh`
- `tools/predeploy/regression/items.py`
- `tools/predeploy/regression/run_checklist.py`
- `tools/predeploy/round5-preview/build.mjs`
- `tools/predeploy/round5-preview/src/Preview.tsx`
- `tools/predeploy/run-all.sh`
- `tools/predeploy/site-test/build.mjs`
- `tools/predeploy/site-test/route_check.mjs`
- `tools/predeploy/site-test/src/SitePreview.tsx`

</details>

### کامیت ۴ — apps/budget — 46 فایل

<details><summary>فهرست</summary>

- `.github/dependabot.yml`
- `.github/workflows/ci.yml`
- `backend/.env.example`
- `backend/app/core/subkeys.py`
- `backend/tests_predeploy/test_budget_pipeline.py`
- `backend/tests_predeploy/test_core_budget_contract.py`
- `backend/tests_predeploy/test_round8.py`
- `backend/tests_predeploy/test_v82_deploy.py`
- `backend/tests_predeploy/test_v8310_phase1.py`
- `backend/tests_predeploy/test_v837_ops.py`
- `backend/tests_predeploy/test_v838_audit.py`
- `backend/tests_predeploy/test_v839_hardening.py`
- `backend/tests_predeploy/test_v83_live_gateways.py`
- `backend/tests_predeploy/test_v842.py`
- `backup.sh`
- `docker-compose.prod.yml`
- `frontend/src/app/(console)/app/org-activity/page.tsx`
- `frontend/src/components/site/SiteBody.tsx`
- `frontend/src/lib/budget/fixture.ts`
- `frontend/src/lib/budget/i18n-en.ts`
- `frontend/src/lib/budget/review-flow.ts`
- `frontend/src/lib/budget/service.ts`
- `frontend/src/lib/budget/types.ts`
- `frontend/src/lib/i18n/engine.ts`
- `frontend/src/lib/reports.ts`
- `install.sh`
- `services/budget/budget_svc/subkeys.py`
- `services/budget/tools/make_frontend_fixture.py`
- `tests/contract/snapshot.py`
- `tests/golden/finance/make_reference.py`
- `tests/golden/reports/make_golden.py`
- `tools/backup/tests/test_backup_live.py`
- `tools/db-clean/demo-data.sh`
- `tools/db-clean/tests/test_demo_data.py`
- `tools/db-clean/tests/test_prepared_sql_live.py`
- `tools/lib/qx-env.sh`
- `tools/monitor/stack/up.sh`
- `tools/monitor/tests/test_stack_live.py`
- `tools/predeploy/contract/check_contract.py`
- `tools/predeploy/healthchecks/test_healthchecks_live.py`
- `tools/predeploy/local/full-run.sh`
- `tools/predeploy/run-all.sh`
- `tools/predeploy/site-test/run_site.py`
- `tools/server-status.sh`
- `tools/setup-env.sh`
- `update.sh`

</details>

### کامیت ۵ — apps/api — 112 فایل

<details><summary>فهرست</summary>

- `.github/dependabot.yml`
- `.github/workflows/ci.yml`
- `.gitignore`
- `backend/.dockerignore`
- `backend/.env.example`
- `backend/alembic/versions/001_initial.py`
- `backend/alembic/versions/021_not_null_alignment.py`
- `backend/app/core/celery_app.py`
- `backend/app/core/config.py`
- `backend/app/i18n_en.json`
- `backend/app/models/document.py`
- `backend/app/routers/admin.py`
- `backend/app/routers/documents.py`
- `backend/app/routers/tickets/messages.py`
- `backend/app/services/admin_guard.py`
- `backend/app/services/gdrive_oauth.py`
- `backend/app/services/storage_service.py`
- `backend/app/tools/storage_to_s3.py`
- `backend/tests_predeploy/live/live_security_test.py`
- `backend/tests_predeploy/test_core_budget_contract.py`
- `backend/tests_predeploy/test_round4_static.py`
- `backend/tests_predeploy/test_round6.py`
- `backend/tests_predeploy/test_round8.py`
- `backend/tests_predeploy/test_runall_skip.py`
- `backend/tests_predeploy/test_v82_deploy.py`
- `backend/tests_predeploy/test_v8310_phase1.py`
- `backend/tests_predeploy/test_v8311_rls_identity.py`
- `backend/tests_predeploy/test_v8312_audit.py`
- `backend/tests_predeploy/test_v837_ops.py`
- `backend/tests_predeploy/test_v838_audit.py`
- `backend/tests_predeploy/test_v839_hardening.py`
- `backup.sh`
- `contracts/budget-event.v1.schema.json`
- `docker-compose.prod.yml`
- `frontend/scripts/make-entitlements-fixture.mjs`
- `frontend/scripts/make-parity-fixture.mjs`
- `frontend/src/app/(auth)/login/page.tsx`
- `frontend/src/app/(auth)/reset/page.tsx`
- `frontend/src/app/(console)/app/licenses/page.tsx`
- `frontend/src/app/(console)/app/orgs/page.tsx`
- `frontend/src/app/(console)/app/proposal/[id]/page.tsx`
- `frontend/src/app/(console)/app/proposals/page.tsx`
- `frontend/src/app/(console)/app/settings/page.tsx`
- `frontend/src/app/(console)/app/team-tools/page.tsx`
- `frontend/src/app/(console)/app/workflow/page.tsx`
- `frontend/src/components/account/AccountSecurityLive.tsx`
- `frontend/src/components/account/OrgSecuritySettings.tsx`
- `frontend/src/components/auth/Captcha.tsx`
- `frontend/src/components/live/BackupLive.tsx`
- `frontend/src/components/settings/GatewayPanel.tsx`
- `frontend/src/lib/api/apikey-service.ts`
- `frontend/src/lib/api/auth-service.ts`
- `frontend/src/lib/api/client.ts`
- `frontend/src/lib/api/directory-service.ts`
- `frontend/src/lib/api/entitlement-service.ts`
- `frontend/src/lib/api/gateway-service.ts`
- `frontend/src/lib/api/report-service.ts`
- `frontend/src/lib/api/terms-service.ts`
- `frontend/src/lib/api/ticket-service.ts`
- `frontend/src/lib/auth.ts`
- `frontend/src/lib/common-passwords.ts`
- `frontend/src/lib/engine/finance.ts`
- `frontend/src/lib/entitlements.ts`
- `frontend/src/lib/i18n/catalog.ts`
- `frontend/src/lib/i18n/engine.ts`
- `frontend/src/lib/proposals/actions.ts`
- `frontend/src/lib/proposals/ai-rules.ts`
- `frontend/src/lib/proposals/review-flow.ts`
- `frontend/src/lib/rbac.ts`
- `frontend/src/lib/reports.ts`
- `frontend/src/lib/site-content.ts`
- `frontend/src/lib/upload-limits.ts`
- `frontend/tests_predeploy/sms-auth.test.mts`
- `install.sh`
- `services/budget/.env.example`
- `services/budget/budget_svc/i18n_en.json`
- `services/budget/requirements.txt`
- `tests/contract/snapshot.py`
- `tests/golden/finance/make_reference.py`
- `tests/golden/reports/make_golden.py`
- `tools/backup/restore.sh`
- `tools/backup/tests/test_backup_live.py`
- `tools/backup/tests/test_restore_live.py`
- `tools/backup/verify-backup.sh`
- `tools/db-clean/tests/rls_v839_cases.py`
- `tools/db-clean/tests/rls_v842_cases.py`
- `tools/db-clean/tests/test_demo_data.py`
- `tools/db-clean/tests/test_prepared_sql_live.py`
- `tools/db-clean/tests/test_rls_live.py`
- `tools/db-clean/tests/test_upgrade_from_v82_live.py`
- `tools/lib/qx-env.sh`
- `tools/monitor/stack/grafana/dashboards/qortex-overview.json`
- `tools/monitor/stack/prometheus/alerts.yml`
- `tools/monitor/stack/up.sh`
- `tools/monitor/tests/test_stack_live.py`
- `tools/predeploy/auth-e2e/real_captcha.py`
- `tools/predeploy/auth-e2e/run_auth_e2e.py`
- `tools/predeploy/auth-e2e/run_captcha_e2e.py`
- `tools/predeploy/auth-e2e/run_i18n_e2e.py`
- `tools/predeploy/contract/check_contract.py`
- `tools/predeploy/coverage_lite.py`
- `tools/predeploy/fixtures/make_fixtures.py`
- `tools/predeploy/i18n_auth_audit.py`
- `tools/predeploy/local/baseline-runner.Dockerfile`
- `tools/predeploy/local/full-run.sh`
- `tools/predeploy/regression/items.py`
- `tools/predeploy/regression/run_checklist.py`
- `tools/predeploy/run-all.sh`
- `tools/predeploy/site-test/server.py`
- `tools/server-status.sh`
- `tools/setup-env.sh`
- `update.sh`

</details>

