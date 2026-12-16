#!/usr/bin/env bash
# آیا پشتیبان واقعاً بازیابی می‌شود؟ — v8.3.7
#
#   bash infra/scripts/backup/verify-backup.sh                      تازه‌ترین پشتیبان
#   bash infra/scripts/backup/verify-backup.sh backups/qortex-….tar.gz.enc
#
# کار این اسکریپت:
#   ۱. پشتیبان را با BACKUP_PASSPHRASE (از .env) باز می‌کند.
#   ۲. هر dump را روی یک پایگاه‌دادهٔ موقت در همان کانتینر db بازیابی می‌کند.
#   ۳. جدول‌ها، ردیف‌های کلیدی و نسخهٔ مهاجرت را می‌شمارد و با مانیفستِ همان پشتیبان می‌سنجد.
#   ۴. پایگاه‌های موقت را پاک می‌کند.
# به پایگاه‌دادهٔ اصلی دست نمی‌زند.
#
# گزارش سرور ۱۳ آذر خواسته بود «محتوا و قابلیت بازیابی فایل بررسی شود». ابزار قبلی (tools/verify-backup.sh) فقط
# فایل‌های .sql.gz می‌شناخت و قالب پشتیبانِ backup.sh (tar + pg_dump -Fc + رمزنگاری) را اصلاً باز نمی‌کرد.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
# shellcheck source=../lib/qx-env.sh
. infra/scripts/lib/qx-env.sh

ok()   { printf '  ✓ %s\n' "$1"; }
warn() { printf '  ⚠ %s\n' "$1"; WARNS=$((WARNS + 1)); }
die()  { printf '  ✗ %s\n' "$1"; FAILS=$((FAILS + 1)); }
WARNS=0; FAILS=0
PU="$(qx_core_user)"

FILE="${1:-}"
if [ -z "$FILE" ]; then
  FILE="$({ ls -1t backups/qortex-*.tar.gz* 2>/dev/null || true; } | grep -E '\.tar\.gz(\.enc)?$' | head -1)"
fi
[ -n "$FILE" ] && [ -f "$FILE" ] || { echo "✗ پشتیبانی پیدا نشد (backups/qortex-*.tar.gz[.enc])"; exit 1; }
echo "بررسی پشتیبان: $FILE ($(( $(stat -c%s "$FILE" 2>/dev/null || stat -f%z "$FILE") / 1024 )) کیلوبایت)"

TMP="$(mktemp -d)"; TDBS=()
cleanup() {
  for d in ${TDBS[@]+"${TDBS[@]}"}; do qx_compose exec -T db dropdb -U "$PU" --if-exists "$d" >/dev/null 2>&1 || true; done
  rm -rf "$TMP"
}
trap cleanup EXIT

ARCH="$FILE"
if [[ "$FILE" == *.enc ]]; then
  BP="${BACKUP_PASSPHRASE:-$(qx_get .env BACKUP_PASSPHRASE)}"
  [ -n "$BP" ] || { echo "✗ پشتیبان رمزنگاری شده و BACKUP_PASSPHRASE در .env نیست"; exit 1; }
  if ! BACKUP_PASSPHRASE="$BP" openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass env:BACKUP_PASSPHRASE \
       -in "$FILE" -out "$TMP/b.tar.gz" 2>/dev/null; then
    echo "✗ باز کردن رمز ناموفق: BACKUP_PASSPHRASE با رمز این پشتیبان یکی نیست، یا فایل خراب است"; exit 1
  fi
  ARCH="$TMP/b.tar.gz"; ok "رمزگشایی"
fi
tar -xzf "$ARCH" -C "$TMP" 2>/dev/null || { echo "✗ بایگانی خراب است"; exit 1; }
DIR="$(find "$TMP" -maxdepth 1 -type d -name 'tmp-*' | head -1)"
[ -n "$DIR" ] || { echo "✗ ساختار بایگانی ناشناخته است"; exit 1; }
ok "بایگانی سالم: $(ls "$DIR" | tr '\n' ' ')"

man() { grep -E "^$1=" "$DIR/manifest.txt" 2>/dev/null | head -1 | cut -d= -f2- || true; }
[ -f "$DIR/manifest.txt" ] && ok "مانیفست: نسخهٔ $(man release)، ساخته‌شده $(man created_at)" \
  || warn "مانیفست ندارد (پشتیبانِ پیش از v8.3.7) — فقط بازیابی سنجیده می‌شود"

q() { qx_compose exec -T db psql -U "$PU" -d "$1" -tAq -c "$2" 2>/dev/null | tr -d '[:space:]'; }

restore() {  # restore KIND DUMP VERSION_TABLE
  local kind="$1" dump="$2" vt="$3" tdb tables mig want
  tdb="qx_verify_${kind}_$$"; TDBS+=("$tdb")
  qx_compose exec -T db createdb -U "$PU" "$tdb" >/dev/null
  # --no-owner/--no-privileges: نقش‌ها و مجوزها مالِ پایگاه اصلی‌اند؛ این‌جا فقط داده و ساختار سنجیده می‌شود
  qx_compose exec -T db pg_restore -U "$PU" -d "$tdb" --no-owner --no-privileges < "$dump" > "$TMP/$kind.log" 2>&1 || true
  tables="$(q "$tdb" "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'")"
  mig="$(q "$tdb" "SELECT version_num FROM $vt")" || true
  if [ "${tables:-0}" -lt 1 ]; then die "$kind: بازیابی هیچ جدولی نساخت"; return; fi
  ok "$kind: بازیابی شد — ${tables} جدول، مهاجرت ${mig:-؟}"
  want="$(man "${kind}_migration")"
  [ -z "$want" ] || [ "$want" = "$mig" ] || die "$kind: مهاجرت بازیابی‌شده ($mig) با مانیفست ($want) یکی نیست"
  if grep -qiE "error" "$TMP/$kind.log"; then
    warn "$kind: pg_restore $(grep -ciE 'error' "$TMP/$kind.log") پیام خطا داد (نمونه: $(grep -iE 'error' "$TMP/$kind.log" | head -1 | cut -c1-140))"
  fi
  if [ "$kind" = core ]; then
    local k n w
    for k in users organizations proposals; do
      n="$(q "$tdb" "SELECT count(*) FROM $k")" || true
      w="$(man "$k")"
      if [ -z "$n" ]; then die "core: جدول $k نیست"
      elif [ -n "$w" ] && [ "$n" != "$w" ]; then die "core: $k بازیابی‌شده $n ردیف، مانیفست $w"
      else ok "core: $k = $n"; fi
    done
    [ "${tables:-0}" -ge 5 ] || warn "core: پایگاهِ پشتیبان‌گرفته تقریباً خالی بود (${tables} جدول)"
  fi
}

if [ -f "$DIR/core.dump" ]; then restore core "$DIR/core.dump" "$QX_CORE_VERSION_TABLE"
else die "پایگاه اصلی (core.dump) در پشتیبان نیست"; fi
if [ -f "$DIR/budget.dump" ]; then restore budget "$DIR/budget.dump" "$QX_BUDGET_VERSION_TABLE"
else warn "پایگاه بودجه (budget.dump) در پشتیبان نیست"; fi
if [ -f "$DIR/storage.tar.gz" ]; then
  ok "پرونده‌های بارگذاری‌شده: $(tar -tzf "$DIR/storage.tar.gz" 2>/dev/null | grep -vc '/$' || true) فایل"
else warn "پرونده‌های بارگذاری‌شده (storage) در پشتیبان نیست"; fi
for e in root.env backend.env budget.env; do
  [ -f "$DIR/$e" ] && continue
  # پشتیبان‌های پیش از v8.3.7 هر دو .env را با یک نام کپی می‌کردند و .env ریشه زیرِ apps/api/.env می‌ماند
  warn "$e در پشتیبان نیست$( [ -f "$DIR/.env" ] && echo ' (پشتیبان قدیمی: فقط یک .env دارد)')"
done

echo
if [ "$FAILS" -gt 0 ]; then echo "✗ بازیابی این پشتیبان کامل نیست ($FAILS خطا، $WARNS هشدار)"; exit 1; fi
echo "✓ این پشتیبان بازیابی‌پذیر است ($WARNS هشدار)"
