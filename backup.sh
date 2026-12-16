#!/usr/bin/env bash
# پوشش دورهٔ گذار (پشتیبان): اسکریپت اصلی در infra/scripts/backup.sh است. این فایل می‌ماند تا cron شبانه،
# استقرار خودکار (deploy.yml) و دستورهای راهنما بی‌تغییر کار کنند. تصمیم کارفرما، ۲۶ آذر ۱۴۰۵.
exec bash "$(dirname "$0")/infra/scripts/backup.sh" "$@"
