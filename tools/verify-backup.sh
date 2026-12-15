#!/usr/bin/env bash
# جابه‌جا شد: tools/backup/verify-backup.sh (v8.3.7). نسخهٔ قدیمی فقط .sql.gz می‌شناخت و پشتیبانِ backup.sh را باز نمی‌کرد.
exec bash "$(dirname "$0")/backup/verify-backup.sh" "$@"
