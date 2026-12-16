#!/usr/bin/env bash
# پوشش دورهٔ گذار (نصب): اسکریپت اصلی در infra/scripts/install.sh است. این فایل می‌ماند تا cron شبانه،
# استقرار خودکار (deploy.yml) و دستورهای راهنما بی‌تغییر کار کنند. تصمیم کارفرما، ۲۶ آذر ۱۴۰۵.
exec bash "$(dirname "$0")/infra/scripts/install.sh" "$@"
