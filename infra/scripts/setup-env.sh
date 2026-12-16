#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
DOMAIN="${1:-}"
rand() { python3 -c "import secrets; print(secrets.token_urlsafe($1))"; }

get() { grep -E "^$2=" "$1" 2>/dev/null | head -1 | cut -d= -f2- ; }
put() {   # put FILE KEY VALUE — جایگزین یا افزودن
  if grep -qE "^$2=" "$1"; then
    python3 - "$1" "$2" "$3" <<'PY'
import sys, re
f, k, v = sys.argv[1:]
s = open(f, encoding="utf-8").read()
s = re.sub(rf"^{re.escape(k)}=.*$", lambda m: f"{k}={v}", s, count=1, flags=re.M)
open(f, "w", encoding="utf-8").write(s)
PY
  else
    printf '%s=%s\n' "$2" "$3" >> "$1"
  fi
}

# shellcheck source=lib/qx-env.sh
. infra/scripts/lib/qx-env.sh
qx_migrate_env_layout          # پلن بازسازی، فاز ۱: پیش از ساختن فایل تازه، فایل مسیر قدیم جابه‌جا شود
[ -f apps/api/.env ] || { cp apps/api/.env.example apps/api/.env; echo "✓ apps/api/.env ساخته شد"; }
[ -f apps/budget/.env ] || { cp apps/budget/.env.example apps/budget/.env; echo "✓ apps/budget/.env ساخته شد"; }
[ -f .env ] || { cp .env.example .env; echo "✓ .env ریشه ساخته شد"; }
qx_ensure_redis_password      # v8.3.9

sk="$(get apps/api/.env SECRET_KEY)"
if [ -z "$sk" ] || echo "$sk" | grep -qi "change" || [[ "$sk" == dev-* ]] || [ "${#sk}" -lt 64 ]; then  # تولید ≥۶۴ می‌خواهد (config.py › _production_guard)؛ کوتاه‌تر = کرش API و ۵۰۲
  put apps/api/.env SECRET_KEY "$(rand 48)"; echo "✓ SECRET_KEY تازه"
fi

bk="$(get apps/api/.env BUDGET_SERVICE_KEY)"
[ -n "$bk" ] && [[ "$bk" != dev-* ]] || bk="$(get apps/budget/.env BUDGET_SERVICE_KEY)"
if [ -z "$bk" ] || [[ "$bk" == dev-* ]]; then bk="$(rand 48)"; echo "✓ BUDGET_SERVICE_KEY تازه"; fi
put apps/api/.env BUDGET_SERVICE_KEY "$bk"
put apps/budget/.env BUDGET_SERVICE_KEY "$bk"

db="$(get apps/api/.env DATABASE_URL)"
bdb="$(get apps/budget/.env BUDGET_DATABASE_URL)"
if [ -n "$db" ] && { [ -z "$bdb" ] || [[ "$bdb" == *CHANGE_ME* ]]; }; then
  put apps/budget/.env BUDGET_DATABASE_URL "${db%/*}/qortex_budget"
  echo "✓ BUDGET_DATABASE_URL از DATABASE_URL هسته"
fi

if [ -n "$DOMAIN" ]; then
  put apps/api/.env ALLOWED_ORIGINS "https://$DOMAIN"
  put .env DOMAIN "$DOMAIN"
  echo "✓ دامنه: $DOMAIN"
  put apps/api/.env FRONTEND_URL "https://$DOMAIN"
  put apps/api/.env PLATFORM_DOMAIN "$DOMAIN"
  put apps/api/.env APP_ENV production
  put apps/api/.env DEBUG false
  put apps/api/.env APP_NAME "Qortex Plus"
  put apps/api/.env REDIS_URL "redis://redis:6379/0"
  [ "$(get apps/api/.env OPENAI_API_KEY)" = "sk-..." ] && put apps/api/.env OPENAI_API_KEY ""
  pg="$(get .env POSTGRES_PASSWORD)"
  if [ -z "$pg" ] || echo "$pg" | grep -q "رمز" || [ "${#pg}" -lt 16 ]; then
    pg="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
    put .env POSTGRES_PASSWORD "$pg"; echo "✓ رمز تصادفی پایگاه داده"
  fi
  if [ -z "$(get .env BACKUP_PASSPHRASE)" ]; then
    put .env BACKUP_PASSPHRASE "$(rand 24)"; echo "✓ رمز پشتیبان ساخته شد (BACKUP_PASSPHRASE در .env — یک نسخه بیرون از سرور نگه دارید)"
  fi
  pu="$(get .env POSTGRES_USER)"; pu="${pu:-qortex}"
  pd="$(get .env POSTGRES_DB)"; pd="${pd:-qortex}"
  cur="$(get apps/api/.env DATABASE_URL)"
  if [[ "$cur" == *localhost* ]] || [[ "$cur" == *bizplan* ]] || [[ "$cur" == *CHANGE_ME* ]] || [ -z "$cur" ]; then
    put apps/api/.env DATABASE_URL "postgresql+asyncpg://$pu:$pg@db:5432/$pd"
    put apps/budget/.env BUDGET_DATABASE_URL "postgresql+asyncpg://$pu:$pg@db:5432/qortex_budget"
    echo "✓ نشانی پایگاه داده (سرویس db داخل Docker)"
  fi
fi

[ "$(get apps/api/.env BUDGET_SERVICE_KEY)" = "$(get apps/budget/.env BUDGET_SERVICE_KEY)" ] \
  && echo "✓ کلید سرویس بودجه در دو فایل یکسان است" \
  || { echo "✗ کلید سرویس بودجه یکسان نیست"; exit 1; }
echo
if [ -z "$DOMAIN" ]; then
  echo "حالا رمز پایگاه داده را در apps/api/.env (DATABASE_URL) و .env ریشه (POSTGRES_PASSWORD) بگذارید."
fi
