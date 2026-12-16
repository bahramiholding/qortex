#!/usr/bin/env bash
# بررسی و پاک‌سازی دادهٔ نمونه/آزمایشی پایگاه‌داده — v8.3.1
#
#   bash infra/scripts/db-clean/demo-data.sh check     فقط گزارش؛ هیچ چیزی تغییر نمی‌کند
#   bash infra/scripts/db-clean/demo-data.sh purge     اول پشتیبان کامل، بعد پاک‌سازی، بعد بررسی دوباره
#
# گزینه‌های purge:
#   --disable-sample-admin   حساب نمونهٔ admin@qortex.ir غیرفعال و رمزش باطل شود (فقط اگر سوپرادمین دیگری دارید)
#   --keep-plans             پلن‌های نمونه (پایه/حرفه‌ای/کورتکس پلاس/سازمانی با قیمت‌های اسکریپت نمونه) پاک نشوند
#   --yes                    بی‌پرسش (برای اجرای خودکار)
#
# پاک‌سازی فقط وقتی انجام می‌شود که هیچ ردیفی از حساب یا سازمان واقعی درگیر نشود؛ وگرنه هیچ تغییری نمی‌دهد.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
HERE="$ROOT/infra/scripts/db-clean"
cd "$ROOT"

C="docker compose --project-directory . -f infra/compose/docker-compose.prod.yml"
get() { { grep -E "^$1=" .env 2>/dev/null || true; } | head -1 | cut -d= -f2- ; }
PU="$(get POSTGRES_USER)"; PU="${PU:-qortex}"
PD="${QX_CORE_DB:-$(get POSTGRES_DB)}"; PD="${PD:-qortex}"
# v8.3.7: نام پایگاه بودجه از services/budget/.env (پیش‌تر ثابت qortex_budget بود)
# shellcheck source=../lib/qx-env.sh
. "$ROOT/infra/scripts/lib/qx-env.sh"
[ -n "${QX_PSQL:-}" ] || qx_ensure_redis_password >&2   # v8.3.9: بی آن infra/compose/docker-compose.prod.yml خوانده نمی‌شود
BD="${QX_BUDGET_DB:-$(qx_budget_db)}"
# برای آزمون محلی: QX_PSQL و QX_PWCHECK و QX_SKIP_BACKUP جایگزین docker می‌شوند
PSQL="${QX_PSQL:-$C exec -T db psql -U $PU}"

ACTION="${1:-check}"; shift || true
ADMIN=0; KEEP=0; YES=0
for a in "$@"; do
  case "$a" in
    --disable-sample-admin) ADMIN=1 ;;
    --keep-plans) KEEP=1 ;;
    --yes) YES=1 ;;
    *) echo "گزینهٔ ناشناخته: $a"; exit 64 ;;
  esac
done
case "$ACTION" in check|purge) ;; *) echo "به‌کارگیری: bash infra/scripts/db-clean/demo-data.sh check|purge [--disable-sample-admin] [--keep-plans] [--yes]"; exit 64 ;; esac

# run <db> <core|budget> <check|apply> <orgs>
run() {
  local commit=off
  [ "$3" = apply ] && commit=on
  cat "$HERE/qx_prelude.sql" "$HERE/qx_engine.sql" "$HERE/qx_$2.sql" "$HERE/qx_finish.sql" |
    $PSQL -X -q -d "$1" -v mode="$3" -v commit="$commit" -v admin="$ADMIN" -v keep_plans="$KEEP" -v orgs="$4"
}
val() { printf '%s\n' "$OUT" | sed -n "s/^##$1=//p" | tail -1; }
show() {   # خط @@PW@@ جای نتیجهٔ سنجش رمز پیش‌فرض admin@qortex.ir است
  local line
  printf '%s\n' "$OUT" | grep -v '^##' | while IFS= read -r line; do
    if [ "$line" = "@@PW@@" ]; then printf '%s\n' "$PWNOTE"; else printf '%s\n' "$line"; fi
  done || true
}
budget_exists() { [ "$($PSQL -X -q -d "$PD" -Atc "select 1 from pg_database where datname='$BD'" 2>/dev/null | tr -d '[:space:]')" = "1" ]; }

admin_pw_note() {
  [ "$(val ADMIN)" = active ] || return 0
  local h r
  h="$($PSQL -X -q -d "$PD" -Atc "select hashed_password from users where lower(email)='admin@qortex.ir'" | tr -d '[:space:]')"
  if [ -n "${QX_PWCHECK:-}" ]; then
    r="$(printf '%s' "$h" | sh -c "$QX_PWCHECK" 2>/dev/null || echo '?')"
  else
    # v8.4.2: هش تازه «bsha256$…» (bcrypt روی SHA-256 رمز کامل؛ app/core/security.py) هم سنجیده می‌شود
    r="$(printf '%s' "$h" | $C exec -T api python -c 'import sys,bcrypt,hashlib,base64
h=sys.stdin.read().strip()
pw=b"Admin@1404"
if h.startswith("bsha256$"):
    ok=bcrypt.checkpw(base64.b64encode(hashlib.sha256(pw).digest()), h[8:].encode())
else:
    ok=h.startswith("$2") and bcrypt.checkpw(pw, h.encode())
print(1 if ok else 0)' 2>/dev/null || echo '?')"
  fi
  case "$r" in
    1) echo "     🔴 بحرانی: رمز این حساب هنوز همان رمز پیش‌فرض اسکریپت نمونه است — همین حالا با «purge --disable-sample-admin» غیرفعالش کنید یا رمزش را عوض کنید." ;;
    0) echo "     رمز پیش‌فرض اسکریپت نمونه روی این حساب کار نمی‌کند (عوض شده است)." ;;
    *) echo "     (سنجش رمز پیش‌فرض ممکن نشد — کانتینر api در حال اجرا نیست)" ;;
  esac
}

check_all() {   # خروجی: CORE_FOUND, CORE_VIOL, CORE_DEL, ORGS, B_FOUND, B_VIOL, B_DEL
  OUT="$(run "$PD" core check "")"
  PWNOTE="$(admin_pw_note)"
  show
  CORE_FOUND="$(val FOUND)"; CORE_VIOL="$(val VIOL)"; CORE_DEL="$(val DEL)"; ORGS="$(val ORGS)"; ADMIN_STATE="$(val ADMIN)"
  B_FOUND=0; B_VIOL=0; B_DEL=0
  echo
  if budget_exists; then
    OUT="$(run "$BD" budget check "$ORGS")"
    show
    B_FOUND="$(val FOUND)"; B_VIOL="$(val VIOL)"; B_DEL="$(val DEL)"
  else
    echo "بررسی پایگاه بودجه: هنوز ساخته نشده است."
  fi
}

echo "════════ دادهٔ نمونه و آزمایشی — $(date '+%Y-%m-%d %H:%M') ════════"
check_all
echo
if [ "$CORE_VIOL" != 0 ] || [ "$B_VIOL" != 0 ]; then
  echo "✗ پاک‌سازی خودکار امن نیست (بالا را ببینید). هیچ تغییری داده نشد."
  exit 2
fi
if [ "$CORE_FOUND" = 0 ] && [ "$B_FOUND" = 0 ]; then
  echo "✓ هیچ دادهٔ نمونه یا آزمایشی در پایگاه‌داده پیدا نشد."
  exit 0
fi
if [ "$ACTION" = check ]; then
  echo "این فقط گزارش بود و چیزی تغییر نکرد."
  if [ $((CORE_DEL + B_DEL)) -gt 0 ]; then
    echo "برای پاک‌سازی:  bash infra/scripts/db-clean/demo-data.sh purge"
  else
    echo "موردی برای پاک‌سازی خودکار نیست؛ موارد بالا فقط گزارشی‌اند و تصمیمشان با شماست."
  fi
  if [ "$ADMIN_STATE" = active ]; then
    echo "برای غیرفعال‌کردن admin@qortex.ir:  bash infra/scripts/db-clean/demo-data.sh purge --disable-sample-admin"
  fi
  exit 1
fi
if [ $((CORE_DEL + B_DEL)) -eq 0 ]; then
  echo "موردی برای پاک‌سازی خودکار نیست؛ موارد بالا فقط گزارشی‌اند و تصمیمشان با شماست. چیزی تغییر نکرد."
  exit 1
fi

# ── purge ──
if [ "$YES" != 1 ]; then
  printf 'موارد بالا پاک می‌شوند (پیش از آن پشتیبان کامل گرفته می‌شود). برای ادامه بنویسید «بله»: '
  read -r ans </dev/tty || ans=""
  case "$ans" in بله|yes|YES) ;; *) echo "لغو شد؛ چیزی تغییر نکرد."; exit 1 ;; esac
fi
if [ "${QX_SKIP_BACKUP:-0}" != 1 ]; then
  echo "▶ پشتیبان‌گیری…"
  bash "$ROOT/backup.sh" || { echo "✗ پشتیبان‌گیری ناموفق بود؛ پاک‌سازی انجام نشد."; exit 3; }
fi
if [ "$B_FOUND" != 0 ]; then
  echo "▶ پاک‌سازی پایگاه بودجه…"
  OUT="$(run "$BD" budget apply "$ORGS")"; show
fi
echo "▶ پاک‌سازی پایگاه اصلی…"
OUT="$(run "$PD" core apply "")"; PWNOTE=""; show
echo
echo "════════ بررسی دوباره پس از پاک‌سازی ════════"
ADMIN=0
check_all
echo
if [ "$CORE_FOUND" = 0 ] && [ "$B_FOUND" = 0 ]; then
  echo "✓ پاک‌سازی کامل شد؛ دادهٔ نمونه یا آزمایشی دیگری نماند."
  exit 0
fi
echo "موارد بالا باقی مانده‌اند (فقط گزارشی‌اند یا نیاز به تصمیم شما دارند)."
exit 1
