#!/usr/bin/env bash
# زمان‌بندی روزانهٔ پشتیبان (cron) — v8.3.7
#
#   bash infra/scripts/backup/schedule.sh            نصب یا به‌روزرسانی (install.sh و update.sh خودکار اجرا می‌کنند)
#   bash infra/scripts/backup/schedule.sh --status   نشان می‌دهد زمان‌بندی هست یا نه
#   bash infra/scripts/backup/schedule.sh --remove   برداشتن
#
# گزارش سرور ۱۳ آذر ۱۴۰۵: تازه‌ترین پشتیبان ۱۷۲ ساعت قدمت داشت و فقط یک نسخه بود. backup.sh فقط پیش از
# هر به‌روزرسانی اجرا می‌شد و هیچ زمان‌بندی‌ای نصب نشده بود.
# زمان پیش‌فرض: هر روز ۰۳:۳۰ به وقت سرور. با BACKUP_SCHEDULE در .env قابل تغییر است (قالب cron، مثلاً «0 2 * * *»).
# خروجی هر اجرا در backups/backup.log نوشته می‌شود.
set -euo pipefail
cd "$(dirname "$0")/../../.."
# shellcheck source=../lib/qx-env.sh
. infra/scripts/lib/qx-env.sh
ROOT="$(pwd)"
MARK="# qortex-backup"
CRONTAB="${QX_CRONTAB:-crontab}"

if ! command -v "$CRONTAB" >/dev/null 2>&1; then
  echo "✗ crontab روی سرور نیست (sudo apt install cron) — پشتیبان روزانه زمان‌بندی نشد"; exit 1
fi
current() { "$CRONTAB" -l 2>/dev/null || true; }

case "${1:-}" in
  --status)
    line="$(current | grep -F "$MARK" || true)"
    if [ -n "$line" ]; then echo "✓ زمان‌بندی پشتیبان: ${line%%cd *}"; exit 0; fi
    echo "✗ زمان‌بندی پشتیبان نصب نیست"; exit 1 ;;
  --remove)
    cur="$(current)"; { printf '%s\n' "$cur" | grep -vF "$MARK" | grep -v '^$' || true; } | "$CRONTAB" -
    echo "✓ زمان‌بندی پشتیبان برداشته شد"; exit 0 ;;
  "") ;;
  *) echo "کاربرد: $0 [--status|--remove]"; exit 2 ;;
esac

WHEN="$(qx_get .env BACKUP_SCHEDULE)"; WHEN="${WHEN:-30 3 * * *}"
if ! [[ "$WHEN" =~ ^[0-9*/,-]+\ [0-9*/,-]+\ [0-9*/,-]+\ [0-9*/,-]+\ [0-9*/,-]+$ ]]; then
  echo "✗ BACKUP_SCHEDULE نادرست است («$WHEN») — قالب cron پنج‌بخشی، مثلاً «30 3 * * *»"; exit 1
fi
mkdir -p "$ROOT/backups"
JOB="$WHEN cd '$ROOT' && /usr/bin/env bash backup.sh >> '$ROOT/backups/backup.log' 2>&1 $MARK"
# «|| true»: اگر crontab خالی باشد grep چیزی نمی‌یابد؛ بی‌آن، با pipefail خطِ تازه هم نوشته نمی‌شد و crontab خالی می‌ماند
# crontab فعلی پیش از نوشتن کامل خوانده می‌شود تا کارهای دیگرِ کاربر هرگز پاک نشوند
cur="$(current)"
{ printf '%s\n' "$cur" | grep -vF "$MARK" | grep -v '^$' || true; echo "$JOB"; } | "$CRONTAB" -
echo "✓ پشتیبان روزانه زمان‌بندی شد: «$WHEN» (کاربر $(id -un)) — گزارش در backups/backup.log"
