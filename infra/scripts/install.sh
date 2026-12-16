#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."   # ریشهٔ مخزن (از v8.4.2+: اسکریپت در infra/scripts است)
# shellcheck source=infra/scripts/lib/qx-env.sh
. infra/scripts/lib/qx-env.sh

DOMAIN="${1:-}"
IRAN=false
for a in "$@"; do [ "$a" = "--iran" ] && IRAN=true; done
C="docker compose --project-directory . -f infra/compose/docker-compose.prod.yml"

say()  { printf '\n\033[1;36m▶ %s\033[0m\n' "$*"; }
ok()   { printf '  \033[32m✓\033[0m %s\n' "$*"; }
die()  { printf '\n\033[31m✗ %s\033[0m\n' "$*"; exit 1; }

[ "$(id -u)" -eq 0 ] || die "با sudo اجرا کنید:  sudo bash install.sh <دامنه>"
[ -n "$DOMAIN" ] && [[ "$DOMAIN" != -* ]] || die "دامنه را بدهید:  sudo bash install.sh example.com"
[[ "$DOMAIN" =~ ^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ]] || die "دامنهٔ «$DOMAIN» معتبر نیست (بدون https:// و بدون / بنویسید)"

say "۱/۷ Docker"
if ! command -v docker >/dev/null 2>&1; then
  apt-get update -y
  apt-get install -y ca-certificates curl python3
  if ! curl -fsSL --max-time 20 https://get.docker.com -o /tmp/get-docker.sh || ! sh /tmp/get-docker.sh; then
    echo "  نصب از get.docker.com نشد؛ از مخزن سیستم‌عامل نصب می‌شود"
    apt-get install -y docker.io
    apt-get install -y docker-compose-v2 2>/dev/null || apt-get install -y docker-compose-plugin
  fi
  systemctl enable --now docker
fi
docker compose version >/dev/null 2>&1 || die "Docker Compose v2 نصب نیست (apt-get install docker-compose-plugin)"
command -v python3 >/dev/null || apt-get install -y python3
ok "$(docker --version)"

if $IRAN; then
  say "۲/۷ میرورهای ایران"
  mkdir -p /etc/docker
  if [ ! -f /etc/docker/daemon.json ] || ! grep -q registry-mirrors /etc/docker/daemon.json; then
    cat > /etc/docker/daemon.json <<'JSON'
{ "registry-mirrors": ["https://docker.arvancloud.ir"] }
JSON
    systemctl restart docker
    ok "میرور Docker Hub تنظیم شد (/etc/docker/daemon.json)"
  else
    ok "میرور Docker از قبل تنظیم شده است"
  fi
else
  say "۲/۷ میرورها — رد شد (برای سرور داخل ایران --iran بدهید)"
fi

say "۳/۷ فایل‌های تنظیمات"
bash infra/scripts/setup-env.sh "$DOMAIN"
chmod 600 .env backend/.env services/budget/.env
ok "رمزها فقط برای root خواندنی‌اند"

say "۴/۷ ساخت تصویرها و اجرای سرویس‌ها (بار اول ۱۰ تا ۲۵ دقیقه)"
$C build
$C up -d
get() { grep -E "^$2=" "$1" 2>/dev/null | head -1 | cut -d= -f2- ; }
PU="$(get .env POSTGRES_USER)"; PU="${PU:-qortex}"
PD="$(get .env POSTGRES_DB)"; PD="${PD:-qortex}"
wait_healthy() {   # wait_healthy <سرویس> <ثانیه>
  local s="$1" t="${2:-300}" i=0 st
  while [ $i -lt "$t" ]; do
    st="$($C ps --format '{{.Service}} {{.Health}}' 2>/dev/null | awk -v s="$s" '$1==s{print $2}')"
    [ "$st" = "healthy" ] && { ok "$s سالم است"; return 0; }
    sleep 5; i=$((i+5))
  done
  $C logs --tail 60 "$s" || true
  die "سرویس $s در $t ثانیه سالم نشد — خروجی بالا را ببینید (راهنما، بخش «مشکلات»)"
}
wait_healthy db 120
wait_healthy redis 60
wait_healthy api 300
wait_healthy budget 300

say "۵/۷ جداسازی ردیفی پایگاه داده (RLS)"
if [[ "$(get backend/.env DATABASE_URL)" != *qortex_app* ]]; then
  APP_PW="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
  # v8.3.7: نام پایگاه بودجه از services/budget/.env، نه نوشته‌شده در اسکریپت (اگر نام دیگری تنظیم شده باشد، نصب نمی‌افتد)
  for db in "$PD" "$(qx_budget_db)"; do
    $C exec -T db psql -v ON_ERROR_STOP=1 -U "$PU" -d "$db" -v app_password="'$APP_PW'" -f - < infra/scripts/db/create_app_role.sql >/dev/null
  done
  OWNER_CORE="$(get backend/.env DATABASE_URL)"
  OWNER_BUDGET="$(get services/budget/.env BUDGET_DATABASE_URL)"
  python3 - "$OWNER_CORE" "$OWNER_BUDGET" "$APP_PW" <<'PY'
import re, sys
core, budget, pw = sys.argv[1:]
def app(url):  # همان نشانی، با کاربر qortex_app
    return re.sub(r"//[^:/@]+:[^@]*@", f"//qortex_app:{pw}@", url, count=1)
def put(path, key, val):
    s = open(path, encoding="utf-8").read()
    if re.search(rf"^{key}=", s, re.M):
        s = re.sub(rf"^{key}=.*$", lambda m: f"{key}={val}", s, count=1, flags=re.M)
    else:
        s = s.rstrip("\n") + f"\n{key}={val}\n"
    open(path, "w", encoding="utf-8").write(s)
put("backend/.env", "MIGRATION_DATABASE_URL", core)
put("backend/.env", "DATABASE_URL", app(core))
put("services/budget/.env", "BUDGET_MIGRATION_DATABASE_URL", budget)
put("services/budget/.env", "BUDGET_DATABASE_URL", app(budget))
PY
  $C up -d api budget worker beat
  wait_healthy api 180
  wait_healthy budget 180
  ok "برنامه با نقش qortex_app (زیر RLS) کار می‌کند؛ مهاجرت با نقش مالک"
else
  ok "از قبل فعال است"
fi

say "۶/۷ حساب مدیر پلتفرم (سوپرادمین)"
if [ "$($C exec -T db psql -U "$PU" -d "$PD" -tAc "select count(*) from users where role='super_admin'" 2>/dev/null | tr -d '[:space:]')" = "0" ]; then
  echo "  ایمیل و رمز مدیر را وارد کنید (رمز: حداقل ۱۰ نویسه با حرف بزرگ، کوچک، رقم و نماد)"
  $C exec api python -m app.tools.create_admin
else
  ok "مدیر پلتفرم از قبل وجود دارد"
fi

say "۷/۷ بررسی نهایی"
$C ps
code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 "https://$DOMAIN/api/v1/health" || true)"
if [ "$code" = "200" ]; then
  ok "https://$DOMAIN/api/v1/health → 200 (گواهی HTTPS گرفته شد)"
else
  echo "  ⚠ https://$DOMAIN هنوز پاسخ نمی‌دهد (کد: ${code:-—}). اگر DNS تازه تنظیم شده چند دقیقه صبر کنید؛"
  echo "    گزارش Caddy:  $C logs --tail 50 caddy"
fi
say "پشتیبان‌گیری خودکار روزانه"
# v8.3.7 (گزارش سرور ۲: آخرین پشتیبان ۱۷۲ ساعت پیش بود و فقط یک نسخه داشت — هیچ زمان‌بندی‌ای نصب نشده بود)
if bash infra/scripts/backup/schedule.sh; then ok "هر روز خودکار پشتیبان گرفته می‌شود (۱۴ نسخهٔ آخر نگه داشته می‌شود)"
else echo "  ⚠ زمان‌بندی نصب نشد — دستی اجرا کنید: sudo bash infra/scripts/backup/schedule.sh"; fi

cat <<EOF

════════════════════════════════════════════════════════════
  کورتکس پلاس نصب شد
  سایت:        https://$DOMAIN
  پنل:          https://$DOMAIN/login
  به‌روزرسانی:   sudo bash update.sh
  پشتیبان:       sudo bash backup.sh   (خودکار: هر روز؛ وضعیت: sudo bash infra/scripts/backup/schedule.sh --status)
  آزمون پشتیبان:  sudo bash infra/scripts/backup/verify-backup.sh
  وضعیت سرور:    sudo bash infra/scripts/server-status.sh

  ⚠ از backend/.env (به‌ویژه SECRET_KEY) یک نسخه بیرون از سرور نگه دارید.
    راز ورود دومرحله‌ای، توکن گوگل‌درایو و تنظیمات درگاه با همین کلید رمزنگاری شده‌اند؛
    بدون آن، کاربران ۲FA فقط با «کد بازیابی» وارد می‌شوند. بررسی:
      docker compose --project-directory . -f infra/compose/docker-compose.prod.yml exec api python -m app.tools.check_keys
════════════════════════════════════════════════════════════
EOF
