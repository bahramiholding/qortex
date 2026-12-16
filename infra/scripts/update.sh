#!/usr/bin/env bash
# به‌روزرسانی سرور (v8.3.7):
#   پشتیبان ← ساخت ← اجرا ← صبر تا آماده شدن api و بودجه ← بررسی نسخه و مهاجرت هر دو پایگاه ← زمان‌بندی پشتیبانِ روزانه
#
# گزارش سرور ۱۳ آذر: سرور هنوز کد v8.2 را اجرا می‌کرد (نسخهٔ 1.5.3، مهاجرت 031) و کسی متوجه نشده بود،
# چون update.sh فقط ۲۰ ثانیه صبر می‌کرد و یک عدد چاپ می‌کرد. حالا اگر نسخه یا مهاجرت با کد یکی نباشد، با خطا تمام می‌شود.
set -euo pipefail
cd "$(dirname "$0")/../.."   # ریشهٔ مخزن (از v8.4.2+: اسکریپت در infra/scripts است)
# shellcheck source=infra/scripts/lib/qx-env.sh
. infra/scripts/lib/qx-env.sh
qx_migrate_env_layout || exit 1   # restructure phase 1: each app's .env to its new folder (once)
[ -f .env ] && [ -f apps/api/.env ] && [ -f apps/budget/.env ] || { echo "✗ فایل‌های .env نیستند — اول install.sh"; exit 1; }

WAIT="${QX_UPDATE_WAIT:-240}"     # بیشترین صبر برای آماده شدن (ثانیه)
STEP="${QX_UPDATE_STEP:-5}"

# v8.3.9: Redis با رمز — روی سرورهای قدیمی‌تر یک بار ساخته می‌شود. پیش از گام ۱، چون infra/compose/docker-compose.prod.yml تازه
# بی این رمز حتی برای پشتیبان‌گیری (exec) خوانده نمی‌شود.
qx_ensure_redis_password

echo "▶ ۱. پشتیبان پیش از به‌روزرسانی"
bash backup.sh

echo "▶ ۲. ساخت و اجرای نسخهٔ تازه"
qx_compose build
# v8.3.9: Caddyfile پیش از اجرا سنجیده می‌شود؛ اگر نادرست باشد، کانتینرهای در حال اجرا دست نمی‌خورند
if ! cv="$(qx_compose run --rm --no-deps -T caddy caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile 2>&1)"; then
  echo "✗ Caddyfile معتبر نیست — به‌روزرسانی متوقف شد و نسخهٔ در حال اجرا دست نخورد:"
  printf '%s\n' "$cv" | tail -8 | sed 's/^/    /'
  exit 1
fi
echo "✓ پیکربندی Caddy معتبر است"
qx_compose up -d

echo "▶ ۳. صبر تا آماده شدن api و بودجه (مهاجرت‌ها هنگام راه‌اندازی اجرا می‌شوند)"
API=""; BUD=""; t=0
while :; do
  API="$(qx_ready api || true)"; BUD="$(qx_ready budget || true)"
  case "$API $BUD" in ready\ *\ *\ ready\ *) break ;; esac
  if [ "$t" -ge "$WAIT" ]; then
    echo "✗ پس از $WAIT ثانیه آماده نشد — api: «${API:-پاسخی نداد}»، بودجه: «${BUD:-پاسخی نداد}»"
    echo "  برای دیدن علت:  docker compose --project-directory . -f infra/compose/docker-compose.prod.yml logs --tail 60 api budget"
    qx_compose ps || true
    exit 1
  fi
  sleep "$STEP"; t=$((t + STEP))
done

echo "▶ ۴. نسخه و مهاجرت‌ها"
bad=0
qx_check_versions "$API" "$BUD" || bad=1

echo "▶ ۵. زمان‌بندی پشتیبان روزانه"
bash infra/scripts/backup/schedule.sh || echo "  ⚠ زمان‌بندی نصب نشد — دستی اجرا کنید: bash infra/scripts/backup/schedule.sh"

echo "▶ ۶. وضعیت سرویس‌ها"
qx_compose ps || true

if [ "$bad" = 1 ]; then
  echo "✗ به‌روزرسانی کامل نشد: نسخه یا مهاجرتِ سرور با کد یکی نیست (بالا ✗ خورده)."
  exit 1
fi
echo "✓ به‌روزرسانی انجام شد — نسخهٔ $(tr -d ' \r\n' < VERSION)"
