#!/usr/bin/env bash
# بررسی فقط‌خواندنیِ وضعیت پشتیبان‌ها — v8.3.7 (پاسخ به گزارش سرور ۱۳ آذر ۱۴۰۵)
#
#   bash infra/scripts/backup/check-backup.sh        خروج ۰ = همه درست · ۱ = مشکلی هست (✗ چاپ می‌شود)
#
# می‌سنجد (همان شاخص‌های گزارش سرور):
#   • تازه‌ترین پشتیبان هست و قدمتش از BACKUP_MAX_AGE_HOURS (پیش‌فرض ۴۸ ساعت) کمتر است
#   • چند نسخه نگه داشته شده و حجمشان
#   • محتوای تازه‌ترین پشتیبان از .meta: پایگاه اصلی جدول دارد (نه پشتیبانِ ۴ کیلوبایتیِ پایگاهِ خالی)،
#     پایگاه بودجه هم گرفته شده، رمزنگاری شده و هشدار ندارد
#   • زمان‌بندی روزانه نصب است
# هیچ چیزی را تغییر نمی‌دهد و به docker نیاز ندارد.
set -uo pipefail
cd "$(dirname "$0")/../../.."
# shellcheck source=../lib/qx-env.sh
. infra/scripts/lib/qx-env.sh

MAX_H="$(qx_get .env BACKUP_MAX_AGE_HOURS)"; MAX_H="${MAX_H:-48}"
NOW="${QX_NOW:-$(date +%s)}"
bad=0
okl()  { echo "  ✓ $*"; }
badl() { echo "  ✗ $*"; bad=1; }
warnl(){ echo "  ⚠ $*"; }
human() { awk -v b="${1:-0}" 'BEGIN{ if (b>=1048576) printf "%.1f مگابایت", b/1048576; else if (b>=1024) printf "%d کیلوبایت", b/1024; else printf "%d بایت", b }'; }
mget() { grep -E "^$2=" "$1" 2>/dev/null | head -1 | cut -d= -f2-; }

mapfile -t files < <(ls -1t backups/qortex-*.tar.gz backups/qortex-*.tar.gz.enc 2>/dev/null)
if [ "${#files[@]}" -eq 0 ]; then
  badl "هیچ پشتیبانی در backups/ نیست — اجرا کنید: sudo bash backup.sh"
else
  f="${files[0]}"
  mt="$(stat -c %Y "$f")"; age=$(( (NOW - mt) / 3600 ))
  total=0; for x in "${files[@]}"; do total=$(( total + $(stat -c %s "$x") )); done
  line="تازه‌ترین: $(basename "$f") · $(human "$(stat -c %s "$f")") · $age ساعت پیش"
  if [ "$age" -le "$MAX_H" ]; then okl "$line"; else badl "$line — بیش از $MAX_H ساعت (زمان‌بندی روزانه کار نمی‌کند؟)"; fi
  if [ "${#files[@]}" -ge 2 ]; then okl "${#files[@]} نسخه نگه داشته شده · روی هم $(human "$total")"
  else warnl "فقط یک نسخه هست — با زمان‌بندی روزانه تا ۱۴ نسخه نگه داشته می‌شود"; fi

  m="${f%.tar.gz*}.meta"
  if [ ! -f "$m" ]; then
    badl "مانیفست (.meta) کنار تازه‌ترین پشتیبان نیست — با backup.sh نسخهٔ قدیمی گرفته شده؛ محتوایش نامعلوم است. یک پشتیبان تازه بگیرید"
  else
    ct="$(mget "$m" core_tables)"; ct="${ct:-0}"
    if [ "$ct" -ge 5 ] 2>/dev/null; then
      okl "پایگاه اصلی «$(mget "$m" core_db)»: $ct جدول · $(human "$(mget "$m" core_bytes)") · مهاجرت $(mget "$m" core_migration) · کاربر $(mget "$m" users) · سازمان $(mget "$m" organizations)"
    else
      badl "پایگاه اصلی در پشتیبان تقریباً خالی است ($ct جدول) — همان حالت پشتیبانِ ۴ کیلوبایتی گزارش"
    fi
    bt="$(mget "$m" budget_tables)"; bt="${bt:-0}"
    if [ "$bt" -ge 1 ] 2>/dev/null; then
      okl "پایگاه بودجه «$(mget "$m" budget_db)»: $bt جدول · $(human "$(mget "$m" budget_bytes)") · مهاجرت $(mget "$m" budget_migration)"
    else
      badl "پایگاه بودجه «$(mget "$m" budget_db)» در پشتیبان نیست"
    fi
    if [ "$(mget "$m" encrypted)" = yes ]; then okl "رمزنگاری‌شده (AES-256)"
    else badl "رمزنگاری نشده — BACKUP_PASSPHRASE را در .env بگذارید"; fi
    case "$(mget "$m" offsite)" in
      ok) okl "نسخهٔ بیرون از سرور فرستاده شد" ;;
      failed) badl "نسخهٔ بیرون از سرور فرستاده نشد — BACKUP_OFFSITE_CMD و backups/backup.log را ببینید" ;;
      *) warnl "نسخهٔ بیرون از سرور تنظیم نشده (BACKUP_OFFSITE_CMD در .env) — با از دست رفتن سرور، پشتیبان‌ها هم از دست می‌روند" ;;
    esac
    sb="$(mget "$m" storage_bytes)"
    [ "${sb:-0}" -gt 0 ] 2>/dev/null && okl "پرونده‌های بارگذاری‌شده: $(human "$sb")" || warnl "پرونده‌های بارگذاری‌شده در پشتیبان نیستند"
    w="$(mget "$m" warnings)"
    if [ "${w:-0}" != 0 ]; then
      grep -E '^warning=' "$m" | cut -d= -f2- | while read -r x; do warnl "$x"; done
    fi
  fi
fi

if out="$(bash infra/scripts/backup/schedule.sh --status 2>&1)"; then okl "${out#✓ }"
else badl "زمان‌بندی روزانه نصب نیست — اجرا کنید: sudo bash infra/scripts/backup/schedule.sh"; fi
if command -v systemctl >/dev/null 2>&1 && [ -z "${QX_CRONTAB:-}" ]; then
  systemctl is-active --quiet cron 2>/dev/null || systemctl is-active --quiet crond 2>/dev/null \
    || warnl "سرویس cron فعال نیست (sudo systemctl enable --now cron)"
fi
exit "$bad"
