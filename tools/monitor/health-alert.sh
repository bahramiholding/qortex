#!/usr/bin/env bash
# پوشش دورهٔ گذار: اسکریپت اصلی در infra/monitoring/health-alert.sh است. خط cron هشدار سلامت که پیش‌تر
# با --install نصب شده، به همین مسیر اشاره می‌کند.
exec bash "$(dirname "$0")/../../infra/monitoring/health-alert.sh" "$@"
