#!/bin/sh
set -e
if [ "${MIGRATE_ON_START:-true}" = "true" ]; then
  alembic upgrade head
fi
# پلن بازسازی، فاز ۳: ماژول بودجه درون همین فرایند — پایگاه و زنجیرهٔ مهاجرت جدای خودش (qortex_budget)،
# همان دو گامی که entrypoint سرویس بودجه همیشه اجرا می‌کرد (budget-entrypoint.sh).
if [ "${QX_BUDGET_INPROCESS:-}" = "1" ]; then
  python -m budget_svc.tools.ensure_db
  ALEMBIC_CONFIG=budget_alembic.ini alembic upgrade head
fi
# پشت Caddy: بدون این، scheme همیشه http دیده می‌شد و نشانی بازگشت درگاه پرداخت http:// ساخته می‌شد.
# پورت api بیرون باز نیست (infra/compose/docker-compose.prod.yml)، پس فقط Caddy می‌تواند این سرآیندها را بفرستد.
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers "${API_WORKERS:-2}" \
  --proxy-headers --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-*}" \
  --loop uvloop --http httptools --access-log --log-level info
