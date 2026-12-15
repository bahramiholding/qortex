#!/bin/sh
set -e
cd "$(dirname "$0")"
# v8.2: ریشهٔ سرویس (/app) در مسیر import پایتون — alembic/env.py و مهاجرت ۰۲۲ به پکیج budget_svc نیاز دارند.
# پیش‌تر «alembic upgrade head» با ModuleNotFoundError: No module named 'budget_svc' می‌افتاد و کانتینر ری‌استارت می‌شد.
case ":${PYTHONPATH:-}:" in
  *":$PWD:"*) ;;
  *) PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"; export PYTHONPATH ;;
esac
python -m budget_svc.tools.ensure_db
alembic upgrade head
exec uvicorn budget_svc.main:app --host 0.0.0.0 --port 8100 --workers "${BUDGET_WORKERS:-2}" --proxy-headers --forwarded-allow-ips='*'
