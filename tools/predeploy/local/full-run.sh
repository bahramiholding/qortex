#!/usr/bin/env bash
# همهٔ آزمون‌های محلی کورتکس پلاس با یک دستور — v8.3.12 (v8.4.1: گام پوشش آزمون)
#
#   bash tools/predeploy/local/full-run.sh                         # فقط نسخهٔ فعلی
#   QX_OLD_ROOTS=/tmp/ver bash tools/predeploy/local/full-run.sh   # + چک‌لیست روی نسخه‌های قدیمی (/tmp/ver/v8.3.10/qortex-plus …)
#   QX_ONLY="pytest rlslive" bash tools/predeploy/local/full-run.sh  # فقط همین گام‌ها
#
# خروجی: /tmp/qx-run/summary.txt، لاگ هر گام در /tmp/qx-run/logs/، تصویرها در /tmp/qx-run/shots/،
# چک‌لیست در /tmp/qx-run/checklist.md و جدول نسخه‌ها در /tmp/qx-run/compare.md.
# خط پایه و معنای هر گام: docs/TEST-DEBUG-PLAYBOOK-FA.md بخش ۴.
#
# فقط محیط آزمون: هیچ گامی به سرور، درگاه یا پنل پیامک واقعی وصل نمی‌شود. آزمون‌های مرورگر با API ساختگی
# (auth-e2e/fake_api.py) یا حالت نمایشی (mock) اجرا می‌شوند؛ RLS و منطق سرور را آزمون‌های زنده و pytest می‌سنجند.
# این اسکریپت را هنگام اجرا ویرایش نکنید (bash فایل را تکه‌تکه می‌خواند).
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
OUT="${QX_RUN_OUT:-/tmp/qx-run}"
LOGS="$OUT/logs"; SHOTS="$OUT/shots"
NM="${QX_NODE_MODULES:-/opt/npm-tools/node_modules}"
ESBUILD="${QX_ESBUILD:-$NM/.bin/esbuild}"
TSX="${QX_TSX:-$NM/.bin/tsx}"
PY="${QX_PYTHON:-python3}"
ONLY=" ${QX_ONLY:-} "
VERSION="$(tr -d '[:space:]' < "$ROOT/VERSION")"
mkdir -p "$LOGS" "$SHOTS"
: > "$OUT/summary.txt"
PIDS=()

cleanup() { for p in "${PIDS[@]:-}"; do [[ -n "$p" ]] && kill "$p" 2>/dev/null; done; }
trap cleanup EXIT

want() { [[ "$ONLY" == "  " || "$ONLY" == *" $1 "* ]]; }

# step <نام> <مهلت ثانیه> <فرمان…> : خروجی در logs/<نام>.log؛ نتیجه و خط آخر در summary.txt
step() {
  local name="$1" t="$2"; shift 2
  want "$name" || return 0
  local t0=$SECONDS rc
  printf '▶ %-12s … ' "$name"
  ( cd "$ROOT" && timeout "$t" "$@" ) > "$LOGS/$name.log" 2>&1; rc=$?
  local last; last="$(grep -v '^\s*$' "$LOGS/$name.log" | tail -1 | cut -c1-200)"
  local st="PASS"; [[ $rc -ne 0 ]] && st="FAIL(rc=$rc)"; [[ $rc -eq 124 ]] && st="TIMEOUT"
  printf '%s %ss\n' "$st" "$((SECONDS - t0))"
  printf '%-12s %-12s %5ss  %s\n' "$name" "$st" "$((SECONDS - t0))" "$last" >> "$OUT/summary.txt"
}
skip() { printf '%-12s %-12s %5s  %s\n' "$1" "—" "" "$2" >> "$OUT/summary.txt"; echo "— $1: $2"; }

echo "کورتکس پلاس $VERSION — آزمون کامل محلی ($(date '+%F %T'))"
echo "ریشه: $ROOT · خروجی: $OUT"

# ── محیط ────────────────────────────────────────────────────────────────────
HAVE_PG=0
if bash "$ROOT/tools/predeploy/local/pg-up.sh" >/dev/null 2>&1; then
  eval "$(bash "$ROOT/tools/predeploy/local/pg-up.sh" --env)"; HAVE_PG=1
fi
HAVE_REDIS=0; command -v redis-server >/dev/null && HAVE_REDIS=1
HAVE_NODE=0; [[ -x "$ESBUILD" && -x "$TSX" && -d "$NM/react" ]] && command -v node >/dev/null && HAVE_NODE=1
HAVE_PW=0; "$PY" -c "import playwright" 2>/dev/null && HAVE_PW=1
HAVE_RUFF=0; command -v ruff >/dev/null && HAVE_RUFF=1
{
  echo "# کورتکس پلاس $VERSION — $(date '+%F %T')"
  echo "# PostgreSQL=$HAVE_PG Redis=$HAVE_REDIS Node/esbuild/tsx/react=$HAVE_NODE Playwright=$HAVE_PW ruff=$HAVE_RUFF"
} >> "$OUT/summary.txt"
export NODE_PATH="$NM" QX_ESBUILD="$ESBUILD"

# ── ۱. ایستا ────────────────────────────────────────────────────────────────
if [[ $HAVE_RUFF == 1 ]]; then
  step ruff 300 ruff check --select F --no-cache apps/api/app apps/api/alembic apps/api/tests_predeploy apps/api/budget_svc apps/api/budget_alembic tools
else skip ruff "ruff نصب نیست"; fi
step secrets 300 "$PY" tools/predeploy/secret_scan.py .
step pytest 2400 bash -c "cd apps/api && '$PY' -m pytest -q tests_predeploy -p no:cacheprovider -rs"
# v8.4.1: پوشش آزمونِ منطق مالی و امنیتی (tools/predeploy/coverage_lite.py؛ بی pytest-cov). فقط گزارش، نه دروازه.
COV_TARGETS="app/modules/proposals/services/finance_engine.py,app/modules/proposals/services/financial_engine.py,app/core/security.py,app/core/rls_ctx.py,\
app/core/rate_limit.py,app/kernel/content_guard.py,app/core/upload_limits.py,app/core/totp_recovery.py,app/core/totp_vault.py,\
app/core/codes.py,app/core/password_policy.py,app/modules/iam/services/membership_rules.py,app/modules/tickets/services/ticket_rules.py,\
app/modules/iam/services/org_structure_rules.py,app/modules/org_hierarchy/services/org_hierarchy_rules.py,app/modules/identity/services/phone_otp_rules.py,app/services/admin_guard.py,\
budget_svc/engine/cost.py,budget_svc/engine/revenue.py,budget_svc/engine/rules.py,\
budget_svc/engine/money.py,budget_svc/engine/review_flow.py"
step coverage 2400 bash -c "cd apps/api && PYTHONPATH=../../tools/predeploy QX_COV='$COV_TARGETS' QX_COV_JSON='$OUT/coverage.json' '$PY' -m pytest -q tests_predeploy -p coverage_lite -p no:cacheprovider"
if [[ $HAVE_NODE == 1 ]]; then
  step fe 600 bash -c "cd apps/panel && for t in auth-client sms-auth no-demo-data; do echo \"## \$t\"; '$TSX' tests_predeploy/\$t.test.mts || exit 1; done"
  step contract 600 bash -c "cd apps/panel && node ../../tools/predeploy/contract/extract_frontend.mjs src '$NM' > '$OUT/fe-calls.json' && '$PY' ../../tools/predeploy/contract/check_contract.py '$OUT/fe-calls.json'"
  step i18n_audit 600 bash -c "cd apps/panel && QX_TS_NM='$NM' '$PY' ../../tools/predeploy/i18n_auth_audit.py"
  step bundle 900 node tools/predeploy/bundle-size.mjs
else for s in fe contract i18n_audit bundle; do skip $s "Node/esbuild/tsx نیست"; done; fi

# ── ۲. زنده روی PostgreSQL و Redis ─────────────────────────────────────────
OLD="${QX_OLD_ROOTS:-}"
V82=""; V836=""
[[ -n "$OLD" && -d "$OLD/v8.2/qortex-plus" ]] && V82="$OLD/v8.2/qortex-plus"
[[ -n "$OLD" && -d "$OLD/v8.3.6/qortex-plus" ]] && V836="$OLD/v8.3.6/qortex-plus"
if [[ $HAVE_PG == 1 ]]; then
  step rlslive 1800 "$PY" infra/scripts/db-clean/tests/test_rls_live.py
  step upgrade 1800 "$PY" infra/scripts/db-clean/tests/test_upgrade_from_v82_live.py ${V82:+"$V82"}
  step prepared 1200 "$PY" infra/scripts/db-clean/tests/test_prepared_sql_live.py "$ROOT"
  step democlean 900 "$PY" infra/scripts/db-clean/tests/test_demo_data.py
  if [[ $HAVE_REDIS == 1 ]]; then
    step opslive 1800 "$PY" infra/scripts/backup/tests/test_backup_live.py ${V836:+"$V836"}
  else skip opslive "Redis نیست"; fi
  step restorelive 1200 "$PY" infra/scripts/backup/tests/test_restore_live.py
  step monlive 900 "$PY" infra/monitoring/tests/test_stack_live.py "$ROOT"
else for s in rlslive upgrade prepared democlean opslive restorelive monlive; do skip $s "PostgreSQL نیست"; done; fi
if [[ $HAVE_REDIS == 1 ]]; then
  step healthlive 600 "$PY" tools/predeploy/healthchecks/test_healthchecks_live.py
else skip healthlive "Redis نیست"; fi

# ── ۳. مرورگر ───────────────────────────────────────────────────────────────
if [[ $HAVE_NODE == 1 && $HAVE_PW == 1 ]]; then
  BENV=(env QX_TOOLS_NM="$NM" QX_REACT_NM="$NM")
  step build_api 900 "${BENV[@]}" QX_DATA_MODE=api QX_OUT="$OUT/dist-api" node tools/predeploy/app-e2e/build.mjs apps/panel
  ROUTES="$ROOT/tools/predeploy/app-e2e/src/routes.gen.tsx"
  "$PY" tools/predeploy/fixtures/make_fixtures.py "$OUT/fixtures" >/dev/null 2>&1 || cp tools/predeploy/fixtures/*.json "$OUT/fixtures/" 2>/dev/null
  A="$OUT/dist-api"
  step auth 1200 "$PY" tools/predeploy/auth-e2e/run_auth_e2e.py "$A" "$SHOTS/auth"
  step i18n 1200 "$PY" tools/predeploy/auth-e2e/run_i18n_e2e.py "$A" "$SHOTS/i18n"
  step captcha 1200 "$PY" tools/predeploy/auth-e2e/run_captcha_e2e.py "$A" "$SHOTS/captcha"
  step settings 600 "$PY" tools/predeploy/auth-e2e/run_settings_e2e.py "$A" "$SHOTS/settings"   # v8.3.12
  step apidemo 1800 "$PY" tools/predeploy/auth-e2e/api_demo_sweep.py "$A" "$OUT/fixtures/needles.json" "$ROUTES" "$SHOTS/apidemo"
  step ensweep 1800 "$PY" tools/predeploy/auth-e2e/en_sweep.py "$A" "$ROUTES" "$SHOTS/ensweep"
  step mobile 2400 "$PY" tools/predeploy/auth-e2e/mobile_sweep.py "$A" "$ROUTES" "$SHOTS/mobile" --shots
  step build_mock 900 "${BENV[@]}" QX_DATA_MODE=mock QX_OUT="$OUT/dist-mock" node tools/predeploy/app-e2e/build.mjs apps/panel
  if want e2e_full || want demo_sms || want sweep; then
    "$PY" tools/predeploy/app-e2e/serve.py "$OUT/dist-mock" 8790 >/dev/null 2>&1 & PIDS+=($!)
    "$PY" tools/predeploy/app-e2e/serve.py "$OUT/dist-mock" 8791 >/dev/null 2>&1 & PIDS+=($!)
    sleep 1
  fi
  step e2e_full 1800 env QX_DRAFT_JSON="$OUT/fixtures/draft.json" "$PY" tools/predeploy/app-e2e/e2e_full.py "$SHOTS/e2e_full" --base http://127.0.0.1:8790
  step demo_sms 900 "$PY" tools/predeploy/app-e2e/demo_sms_e2e.py "$SHOTS/demo_sms" --base http://127.0.0.1:8791
  step sweep 2400 "$PY" tools/predeploy/app-e2e/sweep.py "$SHOTS/sweep" --base http://127.0.0.1:8790
  cleanup; PIDS=()
else for s in auth i18n captcha settings apidemo ensweep mobile e2e_full demo_sms sweep; do skip $s "Node یا Playwright نیست"; done; fi

# ── ۴. چک‌لیست پسرفت و مقایسهٔ نسخه‌ها ─────────────────────────────────────
PGFLAG=(); [[ $HAVE_PG == 0 ]] && PGFLAG=(--no-pg)
step checklist 5400 "$PY" tools/predeploy/regression/run_checklist.py --label "v$VERSION" --e2e "$LOGS" \
  --json "$OUT/json/v$VERSION.json" --md "$OUT/checklist.md" "${PGFLAG[@]}"
if [[ -n "$OLD" && -d "$OLD" ]] && want compare; then
  JS=()
  for d in $(ls -d "$OLD"/v*/qortex-plus 2>/dev/null | sort -V); do
    v="$(basename "$(dirname "$d")")"
    [[ "$v" == "v$VERSION" ]] && continue
    echo "▶ چک‌لیست $v"
    "$PY" tools/predeploy/regression/run_checklist.py --root "$d" --label "$v" --json "$OUT/json/$v.json" "${PGFLAG[@]}" \
      > "$LOGS/checklist-$v.log" 2>&1
    JS+=("$OUT/json/$v.json")
  done
  JS+=("$OUT/json/v$VERSION.json")
  "$PY" tools/predeploy/regression/run_checklist.py --compare "${JS[@]}" --md "$OUT/compare.md"
  printf '%-12s %-12s %5s  %s\n' compare "-" "" "$(grep -c . "$OUT/compare.md") سطر · $(grep -o 'پسرفت.*' "$OUT/compare.md" | head -1)" >> "$OUT/summary.txt"
fi

echo
echo "════ خلاصه ($OUT/summary.txt) ════"
cat "$OUT/summary.txt"
grep -q -E 'FAIL|TIMEOUT' "$OUT/summary.txt" && exit 1 || exit 0
