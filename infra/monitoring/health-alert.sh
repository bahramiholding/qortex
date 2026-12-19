#!/usr/bin/env bash
# هشدار خودکار سلامت سرور (v8.3.9، ممیزی QX-ARCH-03 — گام نخستِ پایش، بی‌نیاز به سرویس تازه)
#
# هر چند دقیقه همان بررسی‌های «infra/scripts/server-status.sh» (سرویس‌ها، نسخه، مهاجرت، پشتیبان، گواهی، دیسک، ۲FA مدیر)
# اجرا می‌شود؛ اگر وضعیت از سالم به ناسالم رفت (یا تا ALERT_REPEAT_HOURS ساعت ناسالم ماند)، فرمان ALERT_CMD
# از .env اجرا می‌شود. با برگشتن به سالم یک پیام «رفع شد» هم می‌فرستد.
#
#   sudo bash infra/monitoring/health-alert.sh            یک بار بررسی (برای آزمون)
#   sudo bash infra/monitoring/health-alert.sh --install  زمان‌بندی هر ۱۵ دقیقه (cron)
#   sudo bash infra/monitoring/health-alert.sh --remove   برداشتن زمان‌بندی
#
# ALERT_CMD در .env ریشه: فرمانی که متن هشدار را از ورودی استاندارد (stdin) می‌خواند؛ همان متن در متغیر محیطی
# QX_ALERT_TEXT هم هست. متن هرگز درون خود فرمان جایگزین نمی‌شود، پس نویسه‌های گزارش نمی‌توانند فرمان را عوض کنند.
# در .env از «$» استفاده نکنید (docker compose آن را متغیر خودش می‌پندارد و هشدار می‌دهد). نمونه‌ها:
#   ALERT_CMD=mail -s Qortex admin@example.ir
#   ALERT_CMD=curl -fsS -m 20 -X POST -H 'Content-Type: text/plain' --data-binary @- https://hooks.example.ir/qortex
set -euo pipefail
cd "$(dirname "$0")/../.."
# shellcheck source=../lib/qx-env.sh
. infra/scripts/lib/qx-env.sh
ROOT="$(pwd)"
MARK="# qortex-health-alert"
CRONTAB="${QX_CRONTAB:-crontab}"
STATE="${QX_HEALTH_STATE:-$ROOT/backups/.health-state}"
STATUS_CMD="${QX_STATUS_CMD:-bash infra/scripts/server-status.sh}"

case "${1:-}" in
  --install)
    command -v "$CRONTAB" >/dev/null 2>&1 || { echo "✗ crontab روی سرور نیست (sudo apt install cron)"; exit 1; }
    [ -n "$(qx_get .env ALERT_CMD)" ] || echo "⚠ ALERT_CMD در .env خالی است؛ بررسی اجرا می‌شود ولی پیامی فرستاده نمی‌شود"
    mkdir -p "$ROOT/backups"
    JOB="*/15 * * * * cd '$ROOT' && /usr/bin/env bash infra/monitoring/health-alert.sh >> '$ROOT/backups/health-alert.log' 2>&1 $MARK"
    cur="$("$CRONTAB" -l 2>/dev/null || true)"
    { printf '%s\n' "$cur" | grep -vF "$MARK" | grep -v '^$' || true; echo "$JOB"; } | "$CRONTAB" -
    echo "✓ بررسی سلامت هر ۱۵ دقیقه زمان‌بندی شد — گزارش در backups/health-alert.log"; exit 0 ;;
  --remove)
    cur="$("$CRONTAB" -l 2>/dev/null || true)"
    { printf '%s\n' "$cur" | grep -vF "$MARK" | grep -v '^$' || true; } | "$CRONTAB" -
    echo "✓ زمان‌بندی بررسی سلامت برداشته شد"; exit 0 ;;
  "") ;;
  *) echo "کاربرد: $0 [--install|--remove]"; exit 2 ;;
esac

mkdir -p "$(dirname "$STATE")"
now="$(date +%s)"
set +e
report="$($STATUS_CMD 2>&1)"; rc=$?
set -e
problems="$(printf '%s\n' "$report" | grep -E '^\s*✗' | grep -vF 'دست‌کم یک مورد' | sed 's/^\s*//' | head -12 || true)"
host="$(hostname 2>/dev/null || echo server)"

prev="ok"; last=0
if [ -f "$STATE" ]; then read -r prev last < "$STATE" || true; fi
repeat_h="$(qx_get .env ALERT_REPEAT_HOURS)"; [[ "$repeat_h" =~ ^[0-9]+$ ]] || repeat_h=6

# خروجی ۱ فقط وقتی فرمانِ تنظیم‌شده ناموفق بود؛ آن‌گاه وضعیت ذخیره نمی‌شود تا اجرای بعدی (۱۵ دقیقه) دوباره بفرستد.
send() {
  local text="$1" cmd
  cmd="$(qx_get .env ALERT_CMD)"
  if [ -z "$cmd" ]; then echo "  (ALERT_CMD خالی است — پیامی فرستاده نشد)"; return 0; fi
  if printf '%s\n' "$text" | QX_ALERT_TEXT="$text" timeout "${QX_ALERT_TIMEOUT:-60}" bash -c "$cmd" >/dev/null 2>&1; then
    echo "  ✓ هشدار فرستاده شد"
  else
    echo "  ✗ فرمان ALERT_CMD ناموفق بود — اجرای بعدی دوباره می‌فرستد"
    return 1
  fi
}

stamp="$(date '+%Y-%m-%d %H:%M')"
if [ "$rc" -ne 0 ]; then
  if [ "$prev" != "bad" ] || [ $((now - ${last:-0})) -ge $((repeat_h * 3600)) ]; then
    echo "$stamp ✗ ناسالم — هشدار"
    if send "⚠ کورتکس پلاس ($host): بررسی سلامت ناموفق
$problems
جزئیات: sudo bash infra/scripts/server-status.sh"; then
      printf 'bad %s\n' "$now" > "$STATE"
    fi
  else
    echo "$stamp ✗ ناسالم (هشدار پیش‌تر فرستاده شده)"
  fi
  exit 1
fi
if [ "$prev" = "bad" ]; then
  echo "$stamp ✓ سالم — پیام رفع"
  send "✓ کورتکس پلاس ($host): مشکل رفع شد و همه‌چیز سالم است" || exit 0
else
  echo "$stamp ✓ سالم"
fi
printf 'ok %s\n' "$now" > "$STATE"
