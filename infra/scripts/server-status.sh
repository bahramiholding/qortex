#!/usr/bin/env bash
# گزارش وضعیت سرور با یک دستور — v8.3.7 (همان بخش‌های «گزارش وضعیت سرور» ۱۳ آذر ۱۴۰۵)
#
#   sudo bash infra/scripts/server-status.sh                 گزارش کامل
#   QX_LOG_SINCE=6h sudo bash infra/scripts/server-status.sh  پنجرهٔ خطاها (پیش‌فرض ۱ ساعت)
#
# فقط می‌خواند؛ هیچ چیزی را تغییر نمی‌دهد. خروج ۰ = بدون ✗ · ۱ = دست‌کم یک مورد ✗.
# تفاوت با گزارش دستیِ پیشین:
#   • نسخهٔ مهاجرت بودجه از جدول خودش (budget_alembic_version) خوانده می‌شود؛ جدول پیش‌فرض در پایگاه بودجه نیست
#     و برای همین گزارش آن را «خالی» دیده بود.
#   • نسخه و مهاجرتِ در حال اجرا با کدِ همین پوشه مقایسه می‌شود (سرورِ گزارش هنوز 1.5.3 و 031 بود).
#   • برای سرویس‌هایی که در یک ساعت اخیر خطا داشته‌اند، چند خطِ آخرِ خطا هم چاپ می‌شود.
set -uo pipefail
cd "$(dirname "$0")/../.."
# shellcheck source=lib/qx-env.sh
. infra/scripts/lib/qx-env.sh

DOCKER="${QX_DOCKER:-docker}"
SINCE="${QX_LOG_SINCE:-1h}"
SERVICES=(db redis api worker beat budget web caddy)
PU="$(qx_core_user)"; PD="$(qx_core_db)"; BD="$(qx_budget_db)"
DOMAIN="$(qx_get .env DOMAIN)"
bad=0
sec()  { printf '\n▶ %s\n' "$*"; }
okl()  { echo "  ✓ $*"; }
badl() { echo "  ✗ $*"; bad=1; }
warnl(){ echo "  ⚠ $*"; }
# در خطوط لاگ: ایمیل، شمارهٔ تلفن و توکن‌های بلند پوشانده می‌شوند (خروجی ممکن است برای دیگری فرستاده شود)
mask() { sed -E 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/***@***/g; s/(\+?98|0)?9[0-9]{9}/09*********/g; s/[A-Za-z0-9_-]{32,}/***/g'; }
psql_db() { qx_compose exec -T db psql -U "$PU" -d "$1" -tAc "$2" 2>/dev/null | tr -d '[:space:]'; }

echo "گزارش وضعیت سرور کورتکس پلاس — $(date '+%Y-%m-%d %H:%M:%S %Z') — کد این پوشه: $(cat VERSION 2>/dev/null || echo '?')"

sec "۱. منابع سرور"
if [ -r /proc/uptime ]; then
  up="$(cut -d. -f1 /proc/uptime)"; echo "  روشن: $((up / 86400)) روز و $((up % 86400 / 3600)) ساعت · بار: $(cut -d' ' -f1-3 /proc/loadavg 2>/dev/null)"
fi
if command -v free >/dev/null 2>&1; then
  free -m | awk '/^Mem:/{printf "  حافظه: %d از %d مگابایت (%d٪)\n",$3,$2,($2?$3*100/$2:0)} /^Swap:/{printf "  Swap: %d از %d مگابایت\n",$3,$2}'
fi
dl="$(df -P . 2>/dev/null | awk 'NR==2{print $5+0, int($3/1048576), int($2/1048576)}')"
if [ -n "$dl" ]; then
  read -r pct used size <<<"$dl"
  if [ "$pct" -lt 85 ]; then okl "دیسک: $used از $size گیگابایت ($pct٪)"; else badl "دیسک: $pct٪ پر — پشتیبان‌ها و تصویرهای Docker را بررسی کنید"; fi
fi

sec "۲. کانتینرها"
for s in "${SERVICES[@]}"; do
  cid="$(qx_compose ps -q "$s" 2>/dev/null | head -1)"
  if [ -z "$cid" ]; then badl "$s: کانتینری در حال اجرا نیست"; continue; fi
  read -r st hs rc <<<"$($DOCKER inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}} {{.RestartCount}}' "$cid" 2>/dev/null)"
  msg="$s: ${st:-?} · سلامت=${hs:-?} · ری‌استارت=${rc:-?}"
  if [ "$st" = running ] && [ "$hs" = healthy ] && [ "${rc:-0}" -le 3 ] 2>/dev/null; then okl "$msg"
  elif [ "$st" = running ] && [ "$hs" = starting ]; then warnl "$msg (در حال راه‌اندازی)"
  elif [ "$hs" = none ]; then badl "$msg — healthcheck ندارد (infra/compose/docker-compose.prod.yml به‌روز نیست؟)"
  else badl "$msg"; fi
done

sec "۳. نسخه و مهاجرت (در حال اجرا ← در برابر کد این پوشه)"
qx_check_versions "$(qx_ready api || true)" "$(qx_ready budget || true)" || {
  bad=1; echo "  ← کد تازه روی سرور اجرا نمی‌شود یا مهاجرت کامل نشده: sudo bash update.sh"; }

sec "۴. پایگاه داده و Redis"
if [ "$(psql_db "$PD" "select 1")" = 1 ]; then
  okl "PostgreSQL پاسخ می‌دهد"
  for trip in "$PD:$QX_CORE_VERSION_TABLE:apps/api/alembic/versions" "$BD:$QX_BUDGET_VERSION_TABLE:apps/api/budget_alembic/versions"; do
    IFS=: read -r db tbl vdir <<<"$trip"
    if [ "$(psql_db "$db" "select 1")" != 1 ]; then badl "پایگاه «$db» پیدا نشد"; continue; fi
    sz="$(psql_db "$db" "select pg_database_size(current_database())/1024/1024")"
    mig="$(psql_db "$db" "select version_num from $tbl")"
    head="$(qx_code_head "$vdir")"
    if [ -z "$mig" ]; then badl "$db: ${sz:-?} مگابایت · جدول $tbl خالی است یا نیست"
    elif [ "$mig" = "$head" ]; then okl "$db: ${sz:-?} مگابایت · مهاجرت $mig (جدول $tbl)"
    else badl "$db: ${sz:-?} مگابایت · مهاجرت $mig (جدول $tbl) — کد: $head"; fi
  done
  # v8.3.8 (ممیزی QX-SEC-02): مدیر پلتفرمِ بی ورود دومرحله‌ای = با یک رمزِ لو رفته، کل سامانه و درگاه پرداخت
  n2fa="$(psql_db "$PD" "select count(*) from users where role='super_admin' and is_active and (totp_secret is null or totp_secret='')")"
  if [ "${n2fa:-0}" = 0 ]; then okl "همهٔ مدیران پلتفرم ورود دومرحله‌ای دارند"
  else badl "$n2fa مدیر پلتفرم ورود دومرحله‌ای ندارد — پروفایل ← امنیت ← ورود دومرحله‌ای (تا روشن نشود، تغییر درگاه پرداخت و پیامک بسته است)"; fi
  # v8.3.12: پیش از این نسخه «کاربران و دسترسی‌ها» فقط نقش حساب را عوض می‌کرد و نقش عضویت (پشتیبان، لینک دعوت، دپارتمان)
  # همان می‌ماند. کاربرانی که آن زمان جابه‌جا شده‌اند اینجا شمرده می‌شوند (فقط هشدار؛ چیزی عوض نمی‌شود).
  nmix="$(psql_db "$PD" "select count(*) from users u join organization_memberships m on m.user_id=u.id and m.org_id=u.org_id and m.status='active' where u.role<>'super_admin' and (u.role='org_admin')<>(m.org_role='org_admin')")"
  if [ "${nmix:-0}" = 0 ]; then okl "نقش حساب و نقش عضویتِ مدیران سازمان هم‌خوان است"
  else warnl "$nmix کاربر در سازمان اصلی‌اش نقش حساب و نقش عضویتِ ناهم‌خوان دارد (مدیر/غیرمدیر) — نقش درستش را یک بار دیگر ذخیره کنید («کاربران و دسترسی‌ها» یا «تیکت ← تنظیمات»)"; fi
  conn="$(psql_db "$PD" "select count(*) from pg_stat_activity")"; mx="$(psql_db "$PD" "show max_connections")"
  stuck="$(psql_db "$PD" "select count(*) from pg_stat_activity where state<>'idle' and now()-query_start > interval '5 minutes'")"
  if [ "${stuck:-0}" = 0 ]; then okl "اتصال‌ها: ${conn:-?} از ${mx:-?} · پرس‌وجوی گیرکرده: ندارد"
  else warnl "اتصال‌ها: ${conn:-?} از ${mx:-?} · $stuck پرس‌وجو بیش از ۵ دقیقه در حال اجراست"; fi
else
  badl "PostgreSQL پاسخ نمی‌دهد"
fi
if [ "$(qx_compose exec -T redis redis-cli ping 2>/dev/null | tr -d '[:space:]')" = PONG ]; then
  mem="$(qx_compose exec -T redis redis-cli info memory 2>/dev/null | tr -d '\r' | awk -F: '/^used_memory_human:/{print $2}')"
  cl="$(qx_compose exec -T redis redis-cli info clients 2>/dev/null | tr -d '\r' | awk -F: '/^connected_clients:/{print $2}')"
  okl "Redis: PONG · حافظه ${mem:-?} · ${cl:-?} کلاینت"
else
  badl "Redis پاسخ نمی‌دهد"
fi

sec "۵. پشتیبان‌گیری"
bash infra/scripts/backup/check-backup.sh || bad=1

sec "۶. گواهی HTTPS"
TLS="${QX_TLS_CONNECT:-${DOMAIN:+$DOMAIN:443}}"
if [ -z "$TLS" ]; then
  warnl "DOMAIN در .env نیست — گواهی سنجیده نشد"
elif end="$(echo | timeout 15 openssl s_client -connect "$TLS" -servername "${DOMAIN:-localhost}" 2>/dev/null | openssl x509 -noout -enddate 2>/dev/null | cut -d= -f2)" && [ -n "$end" ]; then
  days=$(( ($(date -d "$end" +%s) - $(date +%s)) / 86400 ))
  if [ "$days" -ge 21 ]; then okl "$days روز تا انقضا ($end) — Caddy خودکار تمدید می‌کند"
  elif [ "$days" -ge 0 ]; then badl "فقط $days روز تا انقضا — تمدید خودکار Caddy کار نمی‌کند؟ docker compose --project-directory . -f infra/compose/docker-compose.prod.yml logs caddy"
  else badl "گواهی منقضی شده ($end)"; fi
else
  badl "گواهی از $TLS خوانده نشد"
fi

sec "۷. خطاهای $SINCE اخیر"
# سطح ERROR/CRITICAL (لاگ JSON برنامه و Celery)، Traceback و نام استثناها (ValueError:، TypeError:)،
# لاگ JSON کدی (level: error) و پاسخ‌های 5xx در لاگ دسترسی
ERR_RE='ERROR|CRITICAL|Traceback|[A-Za-z]*(Error|Exception)[:"]|"level": ?"(error|fatal|panic)"|" 5[0-9]{2} '
for s in api budget worker beat web caddy; do
  lines="$(qx_compose logs --since "$SINCE" --no-color "$s" 2>/dev/null | grep -E "$ERR_RE" || true)"
  n="$(printf '%s' "$lines" | grep -c . || true)"
  if [ "${n:-0}" -eq 0 ]; then okl "$s: 0 خطا"
  else
    warnl "$s: $n خط خطا — چند خطِ آخر:"
    printf '%s\n' "$lines" | tail -5 | cut -c1-220 | mask | sed 's/^/      /'
  fi
done

echo
if [ "$bad" = 0 ]; then echo "✓ همه‌چیز درست است"; else echo "✗ دست‌کم یک مورد نیاز به بررسی دارد (✗ بالا)"; fi
exit "$bad"
