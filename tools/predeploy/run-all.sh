#!/usr/bin/env bash
# ═════════════════════════════════════════════════════════════════════
#  کورتکس پلاس — همهٔ آزمون‌های پیش از استقرار با یک دستور (روی سرور، پس از install.sh)
#
#    sudo bash tools/predeploy/run-all.sh                        # بدون آزمون زنده با سوپرادمین
#    QX_SA_EMAIL=... QX_SA_PASSWORD='...' sudo -E bash tools/predeploy/run-all.sh
#
#  گام‌ها: ۱ پیکربندی و فایل‌های حساس · ۲ جست‌وجوی رمز لو رفته · ۳ آزمون واحد/جریان اکسل در کانتینر
#          ۴ آسیب‌پذیری پکیج‌ها (pip-audit, npm audit) · ۵ هدر و گواهی HTTPS
#          ۵.۱ سلامت همهٔ سرویس‌ها، ری‌استارت پیاپی و سؤال امنیتی از نشانی عمومی
#          ۵.۲ نسخه و مهاجرت هر دو پایگاه در برابر کد · ۵.۳ پشتیبان‌ها (قدمت، تعداد، محتوا، زمان‌بندی)
#          ۶ آزمون زندهٔ امنیت و جداسازی
#          ۷ اسکرین‌شات صفحه‌ها (Playwright) — QX_SMS_TEST_PHONE=09… یک پیامک کد آزمونی واقعی هم می‌فرستد
#  خروجی: tools/predeploy/report-<تاریخ>/ — هر گام فایل لاگ خودش را دارد؛ خلاصه در summary.txt
#  کد خروج: ۰ فقط وقتی همهٔ گام‌ها PASS باشند · ۱ اگر گامی FAIL شد · ۲ اگر گامی اجرا نشد (SKIP).
#    SKIP دیگر «سبز» حساب نمی‌شود (پیش‌تر نبودن تصویر Playwright یا DOMAIN گام را رد می‌کرد و نتیجه سبز می‌ماند).
#    اگر آگاهانه گامی را کنار می‌گذارید: QX_ALLOW_SKIP=1 — باز هم در summary.txt دیده می‌شود.
# ═════════════════════════════════════════════════════════════════════
set -uo pipefail
cd "$(dirname "$0")/../.."
# shellcheck source=../lib/qx-env.sh
. infra/scripts/lib/qx-env.sh
qx_ensure_redis_password >&2   # v8.3.9: بی آن infra/compose/docker-compose.prod.yml خوانده نمی‌شود
C="docker compose --project-directory . -f infra/compose/docker-compose.prod.yml"
TS="$(date +%Y%m%d-%H%M%S)"; OUT="tools/predeploy/report-$TS"; mkdir -p "$OUT"
get() { grep -E "^$2=" "$1" 2>/dev/null | head -1 | cut -d= -f2- ; }
DOMAIN="$(get .env DOMAIN)"; PIPIDX="$(get .env PIP_INDEX_URL)"; NPMREG="$(get .env NPM_REGISTRY)"
declare -A R
step() { printf '\n\033[1;36m▶ %s\033[0m\n' "$*"; }
res()  { R["$1"]="$2"; [ "$2" = PASS ] && printf '  \033[32m✓ %s\033[0m\n' "$1" || printf '  \033[31m✗ %s (%s)\033[0m\n' "$1" "$2"; }

step "۱ پیکربندی تولید"
bad=0
[ "$(get apps/api/.env APP_ENV)" = production ] || { echo "  APP_ENV باید production باشد"; bad=1; }
[ "$(get apps/api/.env DEBUG)" = false ] || { echo "  DEBUG باید false باشد"; bad=1; }
[ "$(get apps/api/.env CAPTCHA_REQUIRED)" != false ] || { echo "  CAPTCHA_REQUIRED خاموش است"; bad=1; }
for f in .env apps/api/.env apps/budget/.env; do
  p="$(stat -c %a "$f" 2>/dev/null)"; [ "$p" = 600 ] || { echo "  دسترسی $f = $p (باید 600)"; bad=1; }
done
sk="$(get apps/api/.env SECRET_KEY)"; [ "${#sk}" -ge 64 ] || { echo "  SECRET_KEY کوتاه‌تر از ۶۴ نویسه است"; bad=1; }
[[ "$(get apps/api/.env DATABASE_URL)" == *qortex_app* ]] || { echo "  برنامه با نقش qortex_app (زیر RLS) وصل نیست"; bad=1; }
$C config -q 2>"$OUT/compose.log" || { echo "  infra/compose/docker-compose.prod.yml نامعتبر"; bad=1; }
open_ports="$(ss -tlnH 2>/dev/null | awk '{print $4}' | grep -vE '(127\.0\.0\.1|\[::1\]|%lo):' | sed 's/.*://' | sort -un | tr '\n' ' ')"
echo "  پورت‌های باز بیرونی: $open_ports"
for p in $open_ports; do case "$p" in 22|80|443) ;; *) echo "  ⚠ پورت $p از بیرون باز است (پایگاه داده/ردیس نباید باز باشند)"; bad=1;; esac; done
for s in worker beat; do $C ps --format '{{.Service}} {{.State}}' | grep -q "^$s running" || { echo "  سرویس $s در حال اجرا نیست"; bad=1; }; done
# داده‌های رمزنگاری‌شده (راز ۲FA، توکن درایو، درگاه، پیامک) با SECRET_KEY فعلی خوانده می‌شوند؟
$C exec -T api python -m app.tools.check_keys > "$OUT/keys.log" 2>&1 || { tail -3 "$OUT/keys.log"; echo "  SECRET_KEY با داده‌های رمزنگاری‌شده نمی‌خواند (app/tools/check_keys.py)"; bad=1; }
[ $bad = 0 ] && res config PASS || res config FAIL

step "۲ جست‌وجوی رمز و فایل حساس (پوشه + تاریخچهٔ گیت)"
# .env های سرور عمداً اینجا هستند (در .gitignore)؛ فقط اگر در گیت ثبت شده باشند خطاست
QX_SCAN_IGNORE=".env,apps/api/.env,apps/budget/.env,backups" python3 tools/predeploy/secret_scan.py . > "$OUT/secrets.log" 2>&1 && res secrets PASS || { tail -15 "$OUT/secrets.log"; res secrets FAIL; }

step "۳ آزمون واحد، جریان اکسل طرح تجاری و بودجه، نگهبان محتوا (داخل کانتینر api)"
# آزمون‌ها مسیرها را نسبت به ریشهٔ مخزن می‌سازند (parents[3] = «/» در کانتینر)؛ پیش‌تر backend و frontend
# سوار نبودند و آزمون‌های ایستای دور چهارم روی سرور با FileNotFoundError رد می‌شدند.
# مونوریپو (فاز ۱): مخزن با همان چیدمان زیر «/» سوار می‌شود (apps، tools، infra).
$C run --rm --no-deps -T --entrypoint sh -w /apps/api \
  -v "$PWD/apps:/apps:ro" -v "$PWD/apps/api/tests_predeploy:/apps/api/tests_predeploy" \
  -v "$PWD/tools:/tools:ro" -v "$PWD/infra:/infra:ro" -v "$PWD:/repo:ro" \
  -e QX_TEST_OUT=/apps/api/tests_predeploy/out -e QX_REPO_ROOT=/repo -e PIP_INDEX_URL="$PIPIDX" api -c \
  'pip install -q -r /apps/api/requirements-dev.txt >/dev/null 2>&1; python -m pytest -q tests_predeploy -p no:cacheprovider -rs' \
  > "$OUT/unit.log" 2>&1 && res unit PASS || { tail -25 "$OUT/unit.log"; res unit FAIL; }
tail -3 "$OUT/unit.log"

step "۴ آسیب‌پذیری پکیج‌ها"
$C run --rm --no-deps -T --entrypoint sh -e PIP_INDEX_URL="$PIPIDX" api -c \
  'pip install -q pip-audit >/dev/null 2>&1 && pip-audit -r requirements.txt --progress-spinner off' > "$OUT/pip-audit-core.log" 2>&1 \
  && res pip-core PASS || { tail -15 "$OUT/pip-audit-core.log"; res pip-core FAIL; }
$C run --rm --no-deps -T --entrypoint sh -e PIP_INDEX_URL="$PIPIDX" budget -c \
  'pip install -q pip-audit >/dev/null 2>&1 && pip-audit -r requirements.txt --progress-spinner off' > "$OUT/pip-audit-budget.log" 2>&1 \
  && res pip-budget PASS || { tail -15 "$OUT/pip-audit-budget.log"; res pip-budget FAIL; }
docker run --rm -v "$PWD/frontend:/w:ro" -w /w ${NPMREG:+-e npm_config_registry=$NPMREG} node:22-alpine \
  sh -c 'cp -r /w /tmp/w && cd /tmp/w && npm audit --omit=dev --audit-level=high' > "$OUT/npm-audit.log" 2>&1 \
  && res npm-audit PASS || { tail -20 "$OUT/npm-audit.log"; res npm-audit FAIL; }

step "۵ HTTPS و هدرها"
if [ -n "$DOMAIN" ]; then
  h="$(curl -sI --max-time 20 "https://$DOMAIN/login")"; echo "$h" > "$OUT/headers.log"
  ok=1; for k in strict-transport-security content-security-policy x-content-type-options x-frame-options; do
    echo "$h" | grep -qi "^$k:" || { echo "  نبود $k"; ok=0; }; done
  exp="$(echo | openssl s_client -servername "$DOMAIN" -connect "$DOMAIN:443" 2>/dev/null | openssl x509 -noout -enddate 2>/dev/null)"
  echo "  گواهی: ${exp:-نامعلوم}"
  [ $ok = 1 ] && [ -n "$exp" ] && res https PASS || res https FAIL
else
  res https "SKIP: DOMAIN در .env نیست"
fi

step "۵.۱ سلامت سرویس‌ها و سؤال امنیتی از نشانی عمومی (موارد گزارش تشخیصی ۲۹ آبان ۱۴۰۵)"
ok=1
# v8.3.7: beat و caddy هم healthcheck دارند (گزارش سرور ۲: «beat و caddy فقط Up»)
for s in db redis api worker beat budget web caddy; do
  cid="$($C ps -q "$s" 2>/dev/null | head -1)"
  for _ in $(seq 1 18); do   # تا ۹۰ ثانیه برای سرویسی که تازه بالا آمده (starting)
    hs="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$cid" 2>/dev/null)"
    [ "$hs" = starting ] || break; sleep 5
  done
  rc="$(docker inspect -f '{{.RestartCount}}' "$cid" 2>/dev/null)"
  echo "  $s: سلامت=${hs:-نامعلوم} · ری‌استارت=${rc:-?}"
  [ "$hs" = healthy ] || ok=0
  [ "${rc:-0}" -le 3 ] 2>/dev/null || { echo "  ⚠ $s بیش از ۳ بار ری‌استارت شده — $C logs --tail 60 $s"; ok=0; }
done
if [ -n "$DOMAIN" ]; then
  # همان درخواستی که صفحهٔ ثبت‌نام می‌فرستد: باید ۲۰۰ و JSON با سؤالِ رقم‌دار باشد (نه ۵۰۲ و نه صفحهٔ HTML)
  cap="$(curl -s --max-time 30 -o "$OUT/captcha.json" -w '%{http_code} %{content_type}' "https://$DOMAIN/api/v1/auth/captcha")"
  echo "  سؤال امنیتی: $cap · $(head -c 160 "$OUT/captcha.json" 2>/dev/null)"
  python3 - "$OUT/captcha.json" <<'PY' || ok=0
import json, re, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
assert d.get("token") and re.search(r"[0-9۰-۹]", d.get("question", "")), d
PY
  case "$cap" in "200 application/json"*) ;; *) echo "  ✗ پاسخ سؤال امنیتی باید 200 و JSON باشد"; ok=0;; esac
else
  echo "  DOMAIN در .env نیست — سؤال امنیتی از داخل کانتینر سنجیده می‌شود"
  $C exec -T api python -c "import json,urllib.request as u; d=json.load(u.urlopen('http://127.0.0.1:8000/api/v1/auth/captcha')); assert d['token'] and d['question']; print('  ', d['question'])" || ok=0
fi
[ $ok = 1 ] && res services-captcha PASS || res services-captcha FAIL

step "۵.۲ نسخه و مهاجرت‌ها (گزارش سرور ۱۳ آذر ۱۴۰۵: نسخهٔ 1.5.3 و مهاجرت 031 روی سرور)"
qx_check_versions "$(qx_ready api || true)" "$(qx_ready budget || true)" 2>&1 | tee "$OUT/versions.log"
[ "${PIPESTATUS[0]}" = 0 ] && res versions PASS || { echo "  ← کد تازه روی سرور اجرا نمی‌شود: sudo bash update.sh"; res versions FAIL; }

step "۵.۳ پشتیبان‌ها (گزارش سرور ۱۳ آذر ۱۴۰۵: یک نسخه، ۱۷۲ ساعت، ۴ کیلوبایت)"
bash infra/scripts/backup/check-backup.sh 2>&1 | tee "$OUT/backup.log"
[ "${PIPESTATUS[0]}" = 0 ] && res backup PASS || res backup FAIL

step "۶ آزمون زندهٔ امنیت، جداسازی سازمان‌ها، نقش‌ها و جریان اکسل"
cp apps/api/tests_predeploy/out/*.xlsx "$OUT/" 2>/dev/null || true
python3 apps/api/tests_predeploy/live/live_security_test.py --base "https://${DOMAIN:-localhost}" \
  ${QX_SA_EMAIL:+--sa-email "$QX_SA_EMAIL"} ${QX_SA_PASSWORD:+--sa-password "$QX_SA_PASSWORD"} ${QX_SA_TOTP:+--sa-totp "$QX_SA_TOTP"} \
  $([ -z "$DOMAIN" ] && echo --insecure) --out "$OUT" \
  --plan-file "$(ls apps/api/tests_predeploy/out/*پرشده*.xlsx 2>/dev/null | grep -v بودجه | head -1)" \
  --budget-file "$(ls apps/api/tests_predeploy/out/*بودجه*پرشده*.xlsx 2>/dev/null | head -1)" \
  2>&1 | tee "$OUT/live.log"
[ "${PIPESTATUS[0]}" = 0 ] && res live PASS || res live FAIL

step "۷ اسکرین‌شات صفحه‌ها (Playwright در Docker؛ اختیاری)"
# تصویر Playwright از mcr.microsoft.com؛ اگر از ایران در دسترس نیست، آینه را در PW_IMAGE بدهید یا
# همین اسکریپت را روی لپ‌تاپ خودتان اجرا کنید (راهنما در سرِ tools/predeploy/ui_screenshots.py).
# ui_screenshots.py: ۰ = همه گرفته شد و بی‌خطا · ۱ = خطای صفحه/جاوااسکریپت/۵xx · ۳ = بخش‌های واردشده اجرا نشد
#   (QX_SA_* یا QX_ORG_* داده نشده) — که SKIP است، نه PASS.
PW_IMAGE="${PW_IMAGE:-mcr.microsoft.com/playwright/python:v1.49.0-noble}"
SHOT_ARGS=(--base "https://${DOMAIN:-localhost}" $([ -z "$DOMAIN" ] && echo --insecure))
shots_rc=""
if [ "${QX_SKIP_SCREENSHOTS:-0}" = 1 ]; then
  res screens "SKIP: QX_SKIP_SCREENSHOTS=1"
elif docker image inspect "$PW_IMAGE" >/dev/null 2>&1 || docker pull -q "$PW_IMAGE" >/dev/null 2>&1; then
  docker run --rm --network host -v "$PWD/tools/predeploy:/w:ro" -v "$PWD/$OUT:/out" \
    -e QX_SA_EMAIL -e QX_SA_PASSWORD -e QX_SA_TOTP -e QX_ORG_EMAIL -e QX_ORG_PASSWORD "$PW_IMAGE" \
    python /w/ui_screenshots.py "${SHOT_ARGS[@]}" --out /out/screens > "$OUT/screens.log" 2>&1; shots_rc=$?
elif python3 -c 'import playwright' 2>/dev/null; then
  # تصویر Docker در دسترس نیست (مثلاً از ایران) ولی Playwright روی خود سرور نصب است
  python3 tools/predeploy/ui_screenshots.py "${SHOT_ARGS[@]}" --out "$OUT/screens" > "$OUT/screens.log" 2>&1; shots_rc=$?
else
  res screens "SKIP: نه تصویر $PW_IMAGE دریافت شد نه playwright روی سرور نصب است"
fi
case "$shots_rc" in
  0) res screens PASS ;;
  3) tail -5 "$OUT/screens.log"; res screens "SKIP: فقط صفحه‌های عمومی (QX_SA_EMAIL/QX_ORG_EMAIL را بدهید)" ;;
  "") ;;
  *) tail -15 "$OUT/screens.log"; res screens FAIL ;;
esac

step "خلاصه"
{ for k in config secrets unit pip-core pip-budget npm-audit https services-captcha versions backup live screens; do printf '%-11s %s\n' "$k" "${R[$k]:-—}"; done; } | tee "$OUT/summary.txt"
echo "گزارش کامل: $OUT"
if grep -q FAIL "$OUT/summary.txt"; then
  echo "✗ دست‌کم یک گام شکست خورد."; exit 1
fi
skips="$(grep -c SKIP "$OUT/summary.txt" || true)"
if [ "${skips:-0}" -gt 0 ] && [ "${QX_ALLOW_SKIP:-0}" != 1 ]; then
  echo "⚠ $skips گام اجرا نشد (SKIP) — نتیجه «کامل» نیست. اگر آگاهانه است: QX_ALLOW_SKIP=1"; exit 2
fi
if [ "${skips:-0}" -gt 0 ]; then echo "✓ بدون شکست؛ $skips گام آگاهانه SKIP شد (QX_ALLOW_SKIP=1)"; else echo "✓ همهٔ گام‌ها PASS"; fi
exit 0
