#!/bin/sh
set -e
cd "$(dirname "$0")"
# ریشهٔ ایمیج api (/app) در مسیر import پایتون (v8.2؛ از فاز ۳ ایمیج مشترک هسته و بودجه) — alembic/env.py و مهاجرت ۰۲۲ به پکیج budget_svc نیاز دارند.
# پیش‌تر «alembic upgrade head» با ModuleNotFoundError: No module named 'budget_svc' می‌افتاد و کانتینر ری‌استارت می‌شد.
case ":${PYTHONPATH:-}:" in
  *":$PWD:"*) ;;
  *) PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"; export PYTHONPATH ;;
esac
python -m budget_svc.tools.ensure_db
# پلن بازسازی، فاز ۳: زنجیرهٔ بودجه درون ایمیج api، روی qortex_budget (ALEMBIC_CONFIG = پیکربندی همین زنجیره)
ALEMBIC_CONFIG=budget_alembic.ini alembic upgrade head
exec uvicorn budget_svc.main:app --host 0.0.0.0 --port 8100 --workers "${BUDGET_WORKERS:-2}" --proxy-headers --forwarded-allow-ips='*'
