# shellcheck shell=bash
# توابع مشترک اسکریپت‌های سرور (v8.3.7). از ریشهٔ پروژه source شود.
#
# نام پایگاه‌داده‌ها از خود فایل‌های .env خوانده می‌شود، نه نوشته‌شده در اسکریپت. پیش‌تر backup.sh و install.sh همیشه
# «qortex_budget» را به کار می‌بردند؛ اگر نام دیگری در apps/budget/.env بود، پشتیبان بودجه بی‌صدا جا می‌افتاد.

# مقدار یک کلید از فایل env (بی‌کوتیشن)
qx_get() {  # qx_get FILE KEY
  local v
  v="$(grep -E "^$2=" "$1" 2>/dev/null | tail -1 | cut -d= -f2-)" || true
  v="${v%\"}"; v="${v#\"}"; v="${v%\'}"; v="${v#\'}"
  printf '%s' "$v"
}

# Restructure phase 1 (2026-12-16): server .env files move to each app's new folder. "old:new", space separated.
# These files are not in git, so after "git pull" they stay at the old path until update.sh runs.
QX_ENV_MOVES="backend/.env:apps/api/.env services/budget/.env:apps/budget/.env"

# Readable path of an env file: the new path, or the old one if it has not moved yet (e.g. nightly backup before update.sh)
qx_env_path() {  # qx_env_path NEW
  local pair
  for pair in $QX_ENV_MOVES; do
    if [ "${pair#*:}" = "$1" ] && [ ! -f "$1" ] && [ -f "${pair%%:*}" ]; then printf '%s' "${pair%%:*}"; return 0; fi
  done
  printf '%s' "$1"
}

# One-time move of the env files to their new path (client decision 2026-12-16). A move, not a copy (secrets never
# live in two places); mode 600 is kept; running again does nothing. If both paths exist and differ, nothing moves
# and it fails (the message is operator-facing, in Persian like the rest of the server scripts).
qx_migrate_env_layout() {
  local pair old new
  for pair in $QX_ENV_MOVES; do
    old="${pair%%:*}"; new="${pair#*:}"
    [ -f "$old" ] || continue
    if [ -f "$new" ]; then
      cmp -s "$old" "$new" && continue
      echo "✗ هر دو فایل «$old» و «$new» هستند و یکی نیستند — یکی را دستی کنار بگذارید؛ چیزی جابه‌جا نشد" >&2
      return 1
    fi
    mkdir -p "$(dirname "$new")"
    mv "$old" "$new" && chmod 600 "$new" && echo "✓ $old به $new منتقل شد"
  done
}

# نام پایگاه‌داده از یک نشانی SQLAlchemy/PostgreSQL (…/name?…)
qx_db_from_url() {
  local u="${1%%\?*}"
  [ -n "$u" ] && [[ "$u" == */* ]] && printf '%s' "${u##*/}"
}

qx_core_user() { local v; v="$(qx_get .env POSTGRES_USER)"; printf '%s' "${v:-qortex}"; }
qx_core_db()   { local v; v="$(qx_get .env POSTGRES_DB)"; printf '%s' "${v:-qortex}"; }
qx_budget_db() {
  local v
  v="$(qx_db_from_url "$(qx_get "$(qx_env_path apps/budget/.env)" BUDGET_DATABASE_URL)")"
  printf '%s' "${v:-qortex_budget}"
}

# v8.3.9: رمز Redis — اگر در .env ریشه نیست (یا نویسهٔ ناسازگار با نشانی redis://… دارد) ساخته می‌شود.
# فقط حروف و رقم هگز، تا در REDIS_URL نیازی به کدگذاری نباشد. مقدار موجودِ درست هرگز عوض نمی‌شود.
qx_redis_password_ok() { [[ "$(qx_get .env REDIS_PASSWORD)" =~ ^[A-Za-z0-9_-]{16,}$ ]]; }
qx_ensure_redis_password() {
  [ -f .env ] || return 0
  qx_redis_password_ok && return 0
  python3 - <<'PY'
import re, secrets
p = ".env"
s = open(p, encoding="utf-8").read()
line = "REDIS_PASSWORD=" + secrets.token_hex(24)
if re.search(r"^REDIS_PASSWORD=.*$", s, flags=re.M):
    s = re.sub(r"^REDIS_PASSWORD=.*$", lambda m: line, s, count=1, flags=re.M)
else:
    s = s.rstrip("\n") + "\n\n# Redis با رمز (v8.3.9) — خودکار ساخته شد\n" + line + "\n"
open(p, "w", encoding="utf-8").write(s)
PY
  chmod 600 .env 2>/dev/null || true
  echo "✓ رمز Redis ساخته شد (REDIS_PASSWORD در .env)"
}

# فرمان compose (برای آزمون می‌توان QX_COMPOSE را عوض کرد)
# v8.3.9: infra/compose/docker-compose.prod.yml بی REDIS_PASSWORD هیچ فرمانی (حتی exec) را اجرا نمی‌کند. پس اگر کد تازه پیش از
# update.sh به کار رود (پشتیبان شبانهٔ cron، server-status، restore)، رمز همین‌جا ساخته می‌شود. پیام به stderr می‌رود
# تا خروجیِ گرفته‌شده با $(…) دست نخورد. سرویس‌های در حال اجرا تا «up -d» بعدی همان پیکربندی پیشین را دارند.
qx_compose() {
  if [ -z "${QX_COMPOSE:-}" ] && [ -f .env ] && ! qx_redis_password_ok; then
    qx_ensure_redis_password >&2
  fi
  ${QX_COMPOSE:-docker compose --project-directory . -f infra/compose/docker-compose.prod.yml} "$@"
}

# سر جدول نسخهٔ مهاجرت هر پایگاه (هر کدام جدول خودش را دارد)
QX_CORE_VERSION_TABLE=alembic_version
QX_BUDGET_VERSION_TABLE=budget_alembic_version

# تازه‌ترین مهاجرتِ کد: شناسهٔ revision درون تازه‌ترین فایل NNN_*.py (نام فایل اگر revision خوانده نشد)
qx_code_head() {  # qx_code_head DIR
  local f r
  f="$(ls "$1"/*.py 2>/dev/null | sed 's#.*/##' | grep -E '^[0-9]{3}_' | sort | tail -1)" || true
  [ -n "$f" ] || return 0
  r="$(sed -nE 's/^revision[[:space:]]*(:[^=]*)?=[[:space:]]*["\x27]([^"\x27]+)["\x27].*/\2/p' "$1/$f" | head -1)" || true
  printf '%s' "${r:-${f%.py}}"
}

# پاسخ readiness یک سرویس از داخل کانتینرش: «وضعیت نسخه مهاجرت» (یا خروج ناصفر)
qx_ready() {  # qx_ready api|budget
  local url
  case "$1" in
    api)    url=http://localhost:8000/health/ready ;;
    budget) url=http://localhost:8100/health/ready ;;
    *) return 2 ;;
  esac
  qx_compose exec -T "$1" python -c "
import json, urllib.request as u, urllib.error as e
try:
    b = u.urlopen('$url', timeout=8).read()
except e.HTTPError as x:
    b = x.read()
d = json.loads(b)
print(d.get('status') or '-', d.get('version') or '-', d.get('migration') or '-')
" 2>/dev/null
}

# مقایسهٔ نسخه و مهاجرتِ در حال اجرا با کد — update.sh، run-all.sh و server-status.sh
# qx_check_versions "<پاسخ qx_ready api>" "<پاسخ qx_ready budget>"   خروج ۱ اگر چیزی یکی نباشد
qx_check_versions() {
  local want core_head bud_head av am bv bm bad=0 _s
  want="$(tr -d ' \r\n' < VERSION 2>/dev/null || true)"
  core_head="$(qx_code_head apps/api/alembic/versions)"
  bud_head="$(qx_code_head apps/api/budget_alembic/versions)"
  read -r _s av am <<<"${1:-- - -}"
  read -r _s bv bm <<<"${2:-- - -}"
  _qx_row() {
    if [ -n "$2" ] && [ "$2" = "$3" ]; then printf '  ✓ %s: %s\n' "$1" "$2"
    else printf '  ✗ %s — سرور: %s · کد: %s\n' "$1" "${2:--}" "${3:--}"; return 1; fi
  }
  _qx_row "نسخهٔ api"     "${av:--}" "$want"      || bad=1
  _qx_row "نسخهٔ بودجه"   "${bv:--}" "$want"      || bad=1
  _qx_row "مهاجرت هسته"   "${am:--}" "$core_head" || bad=1
  _qx_row "مهاجرت بودجه"  "${bm:--}" "$bud_head"  || bad=1
  echo "  (نسخهٔ مهاجرت بودجه در جدول $QX_BUDGET_VERSION_TABLE در پایگاه بودجه است، نه $QX_CORE_VERSION_TABLE)"
  return "$bad"
}
