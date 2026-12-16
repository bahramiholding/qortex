#!/usr/bin/env bash
# پایش اختیاری کورتکس پلاس (v8.3.10): Prometheus + Alertmanager + Grafana — راهنما: infra/monitoring/README-FA.md
#
#   sudo bash infra/monitoring/up.sh            روشن کردن یا به‌روز کردن پایش
#   sudo bash infra/monitoring/up.sh --status   وضعیت کانتینرهای پایش
#   sudo bash infra/monitoring/up.sh --stop     خاموش کردن پایش (داده‌های پایش می‌ماند)
#
# به سامانهٔ اصلی دست نمی‌زند: هیچ کانتینری از infra/compose/docker-compose.prod.yml ساخته، عوض یا ری‌استارت نمی‌شود.
# تنها تغییرِ بیرون از پایش: نقش فقط‌خواندنیِ «qortex_monitor» در PostgreSQL (عضو pg_monitor، بی دسترسی به جدول‌ها)
# که postgres-exporter با آن آمار پایگاه را می‌خواند. اگر دریافت تصویرها شکست بخورد، پیش از همین تغییر متوقف می‌شود.
set -euo pipefail
cd "$(dirname "$0")/../.."
# shellcheck source=../../lib/qx-env.sh
. infra/scripts/lib/qx-env.sh

DIR=infra/monitoring
ENVF="$DIR/.env"
DOCKER="${QX_DOCKER:-docker}"
mon() { $DOCKER compose --env-file "$ENVF" -f "$DIR/docker-compose.monitoring.yml" "$@"; }
die() { echo "✗ $*" >&2; exit 1; }

# مقدار «KEY='value'» در فایل env پایش (تک‌کوتیشن ← docker compose هیچ «$» را جایگزین نمی‌کند)
put() {  # put KEY VALUE
  local k="$1" v="$2"
  case "$v" in *"'"*|*$'\n'*) die "مقدار $k نویسهٔ ناسازگار (' یا خط تازه) دارد؛ آن را در فایل env اصلی عوض کنید." ;; esac
  python3 - "$ENVF" "$k" "$v" <<'PY'
import re, sys
p, k, v = sys.argv[1:]
try:
    s = open(p, encoding="utf-8").read()
except FileNotFoundError:
    s = "# پایش اختیاری (infra/monitoring/up.sh) — خودکار ساخته می‌شود؛ رمزها را جایی منتشر نکنید\n"
line = f"{k}='{v}'"
if re.search(rf"^{re.escape(k)}=.*$", s, flags=re.M):
    s = re.sub(rf"^{re.escape(k)}=.*$", lambda m: line, s, count=1, flags=re.M)
else:
    s = s.rstrip("\n") + "\n" + line + "\n"
open(p, "w", encoding="utf-8").write(s)
PY
}
gen() { python3 -c 'import secrets; print(secrets.token_hex(20))'; }

case "${1:-}" in
  --status)
    [ -f "$ENVF" ] || die "پایش هنوز راه‌اندازی نشده است."
    mon ps
    exit 0 ;;
  --stop)
    [ -f "$ENVF" ] || { echo "پایش راه‌اندازی نشده است؛ کاری لازم نیست."; exit 0; }
    mon down
    echo "✓ پایش خاموش شد (داده‌هایش در volumeهای qortex-monitoring می‌ماند). سامانهٔ اصلی دست نخورد."
    exit 0 ;;
  "") ;;
  *) die "گزینهٔ ناشناخته: $1 (بی گزینه، --status یا --stop)" ;;
esac

[ -f .env ] && [ -f "$(qx_env_path apps/api/.env)" ] && [ -f "$(qx_env_path apps/budget/.env)" ] || die "فایل‌های .env سامانه نیستند — اول install.sh"

echo "▶ ۱. یافتن سامانهٔ اصلی"
cid="$(qx_compose ps -q api 2>/dev/null | head -1)" || true
[ -n "$cid" ] || die "کانتینر api در حال اجرا نیست؛ اول سامانه را با update.sh بالا بیاورید."
net="$($DOCKER inspect -f '{{range $k, $v := .NetworkSettings.Networks}}{{println $k}}{{end}}' "$cid" | sed '/^$/d' | head -1)"
[ -n "$net" ] || die "شبکهٔ کانتینر api پیدا نشد."
echo "✓ شبکهٔ سامانه: $net"

echo "▶ ۲. فایل تنظیمات پایش ($ENVF)"
umask 077
[ -f "$ENVF" ] || : > "$ENVF"
chmod 600 "$ENVF"
[ -n "$(qx_get "$ENVF" GRAFANA_ADMIN_PASSWORD)" ] || put GRAFANA_ADMIN_PASSWORD "$(gen)"
[ -n "$(qx_get "$ENVF" QX_PG_MONITOR_PASSWORD)" ] || put QX_PG_MONITOR_PASSWORD "$(gen)"
put QX_APP_NETWORK "$net"
put QX_PG_DB "$(qx_core_db)"
put QX_REDIS_PASSWORD "$(qx_get .env REDIS_PASSWORD)"
put QX_CORE_METRICS_TOKEN "$(qx_get "$(qx_env_path apps/api/.env)" METRICS_TOKEN)"
put QX_BUDGET_METRICS_TOKEN "$(qx_get "$(qx_env_path apps/budget/.env)" METRICS_TOKEN)"
[ -n "$(qx_get "$(qx_env_path apps/api/.env)" METRICS_TOKEN)" ] || \
  echo "  ⚠ METRICS_TOKEN در apps/api/.env خالی است؛ /metrics فقط درون شبکهٔ Docker باز است (بیرون نمی‌رود). README-FA را ببینید."
mon config -q || die "پیکربندی پایش نامعتبر است."
echo "✓ آماده"

echo "▶ ۳. دریافت تصویرهای پایش"
if ! mon pull; then
  die "تصویرها دریافت نشدند (رجیستری Docker در دسترس نیست؟). هیچ تغییری روی سرور داده نشد."
fi

echo "▶ ۴. نقش فقط‌خواندنیِ qortex_monitor در PostgreSQL (فقط آمار؛ بی دسترسی به جدول‌ها)"
{
  printf '\\set pw %s\n' "'$(qx_get "$ENVF" QX_PG_MONITOR_PASSWORD)'"
  cat <<'SQL'
SELECT 'CREATE ROLE qortex_monitor' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'qortex_monitor') \gexec
ALTER ROLE qortex_monitor WITH LOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 3 PASSWORD :'pw';
GRANT pg_monitor TO qortex_monitor;
SQL
} | qx_compose exec -T db psql -q -v ON_ERROR_STOP=1 -U "$(qx_core_user)" -d "$(qx_core_db)" >/dev/null \
  || die "ساخت نقش پایش ناموفق بود؛ پایش روشن نشد."
echo "✓ نقش آماده است"

echo "▶ ۵. روشن کردن پایش (پروژهٔ جدای qortex-monitoring)"
mon up -d
mon ps
cat <<EOF

✓ پایش روشن است. سامانهٔ اصلی دست نخورد.
  دیدن داشبورد (Grafana فقط روی خود سرور باز است) — روی رایانهٔ خودتان:
      ssh -L 3001:127.0.0.1:3001 <کاربر>@<سرور>
  سپس در مرورگر:  http://localhost:3001   (کاربر: admin)
  رمز Grafana روی سرور:  sudo grep GRAFANA_ADMIN_PASSWORD $ENVF
  فرستادن هشدار با ایمیل یا وب‌هوک: $DIR/alertmanager/alertmanager.yml (پیش‌فرض: بی پیام)
EOF
