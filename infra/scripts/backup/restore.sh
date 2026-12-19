#!/usr/bin/env bash
# بازیابی سامانه از پشتیبان — v8.3.8 (ممیزی: QX-DR-01)
#
#   sudo bash infra/scripts/backup/restore.sh                                   پیش‌نمایش تازه‌ترین پشتیبان (هیچ چیزی عوض نمی‌شود)
#   sudo bash infra/scripts/backup/restore.sh backups/qortex-….tar.gz.enc       پیش‌نمایش یک پشتیبان مشخص
#   sudo bash infra/scripts/backup/restore.sh [FILE] --yes-replace-live-data    بازیابی واقعی
#        --skip-storage   پرونده‌های بارگذاری‌شده را بازنگردان
#
# تا پیش از v8.3.8 پشتیبان بود ولی راهِ برگرداندنش نبود: در روز حادثه، بازیابی دستی و زیر فشار انجام می‌شد.
# ترتیب کار در بازیابی واقعی:
#   ۱. باز کردن رمز و بررسی پشتیبان — پیش از دست زدن به هر چیز (رمز نادرست یا فایل خراب ← توقف)
#   ۲. یک پشتیبانِ ایمنی از وضعیت فعلی (اگر نشد ← توقف)
#   ۳. توقف api، worker، beat و budget
#   ۴. هر پایگاه اول روی یک پایگاه موقت بازیابی می‌شود (یک تراکنش: یا کامل یا هیچ)؛ اگر موفق بود جای پایگاه فعلی
#      می‌نشیند و پایگاه فعلی با نام «…_pre_restore_<زمان>» نگه داشته می‌شود تا برگشت ممکن باشد
#   ۵. دسترسی نقش برنامه (qortex_app) دوباره داده می‌شود
#   ۶. پرونده‌های بارگذاری‌شده
#   ۷. اگر SECRET_KEY پشتیبان با فعلی فرق دارد، به PREVIOUS_SECRET_KEYS افزوده می‌شود (رمز ۲FA و تنظیمات درگاه‌ها خوانا بماند)
#   ۸. روشن کردن سرویس‌ها، صبر تا آمادگی و سنجش شمارش‌ها با مانیفست
# مهاجرت‌های تازه‌تر از پشتیبان هنگام راه‌اندازی api خودکار اجرا می‌شوند.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
# shellcheck source=../lib/qx-env.sh
. infra/scripts/lib/qx-env.sh

ok()   { printf '  ✓ %s\n' "$1"; }
warn() { printf '  ⚠ %s\n' "$1"; }
die()  { printf '✗ %s\n' "$1"; exit 1; }

FILE=""; CONFIRM=0; SKIP_STORAGE=0
for a in "$@"; do
  case "$a" in
    --yes-replace-live-data) CONFIRM=1 ;;
    --skip-storage) SKIP_STORAGE=1 ;;
    -h|--help) sed -n '2,7p' "$0"; exit 0 ;;
    -*) die "گزینهٔ ناشناخته: $a" ;;
    *) FILE="$a" ;;
  esac
done
if [ -z "$FILE" ]; then
  FILE="$({ ls -1t backups/qortex-*.tar.gz* 2>/dev/null || true; } | grep -E '\.tar\.gz(\.enc)?$' | head -1)"
fi
[ -n "$FILE" ] && [ -f "$FILE" ] || die "پشتیبانی پیدا نشد (backups/qortex-*.tar.gz[.enc])"

PU="$(qx_core_user)"; PD="$(qx_core_db)"; BD="$(qx_budget_db)"
WAIT="${QX_RESTORE_WAIT:-240}"; STEP="${QX_RESTORE_STEP:-5}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
sql() { qx_compose exec -T db psql -U "$PU" -d "$1" -tAc "$2" 2>/dev/null | tr -d '[:space:]'; }

echo "▶ ۱. بررسی پشتیبان: $FILE"
ARCH="$FILE"
if [[ "$FILE" == *.enc ]]; then
  BP="${BACKUP_PASSPHRASE:-$(qx_get .env BACKUP_PASSPHRASE)}"
  [ -n "$BP" ] || die "پشتیبان رمزنگاری شده و BACKUP_PASSPHRASE در .env نیست"
  BACKUP_PASSPHRASE="$BP" openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass env:BACKUP_PASSPHRASE \
    -in "$FILE" -out "$TMP/b.tar.gz" 2>/dev/null \
    || die "باز کردن رمز ناموفق (BACKUP_PASSPHRASE با این پشتیبان نمی‌خواند یا فایل خراب است) — چیزی عوض نشد"
  ARCH="$TMP/b.tar.gz"
fi
tar -xzf "$ARCH" -C "$TMP" 2>/dev/null || die "بایگانی خراب است — چیزی عوض نشد"
DIR="$(find "$TMP" -maxdepth 1 -type d -name 'tmp-*' | head -1)"
[ -n "$DIR" ] && [ -s "$DIR/core.dump" ] || die "پشتیبان پایگاه اصلی (core.dump) ندارد — چیزی عوض نشد"
man() { grep -E "^$1=" "$DIR/manifest.txt" 2>/dev/null | head -1 | cut -d= -f2- || true; }
toc() { qx_compose exec -T db pg_restore -l < "$1" 2>/dev/null | grep -c " TABLE DATA " || true; }
CT="$(toc "$DIR/core.dump")"
[ "${CT:-0}" -ge 5 ] || die "پایگاه اصلیِ این پشتیبان تقریباً خالی است ($CT جدول) — بازیابی‌اش داده‌ها را پاک می‌کند؛ پشتیبان دیگری انتخاب کنید"
ok "پایگاه اصلی: $CT جدول · ساخته‌شده $(man created_at) · نسخهٔ $(man release) · کاربر $(man users) · سازمان $(man organizations) · طرح $(man proposals)"
HAS_BUDGET=0
if [ -s "$DIR/budget.dump" ]; then HAS_BUDGET=1; ok "پایگاه بودجه: $(toc "$DIR/budget.dump") جدول"; else warn "پشتیبان پایگاه بودجه ندارد — بودجه دست نمی‌خورد"; fi
HAS_STORAGE=0
if [ "$SKIP_STORAGE" = 0 ] && [ -s "$DIR/storage.tar.gz" ]; then HAS_STORAGE=1; ok "پرونده‌های بارگذاری‌شده: $(tar -tzf "$DIR/storage.tar.gz" | grep -vc '/$' || true) فایل"; fi
echo "  الان روی سرور: کاربر $(sql "$PD" "select count(*) from users") · سازمان $(sql "$PD" "select count(*) from organizations") · طرح $(sql "$PD" "select count(*) from proposals")"

if [ "$CONFIRM" != 1 ]; then
  echo
  echo "پیش‌نمایش بود؛ چیزی عوض نشد. برای جایگزین کردن دادهٔ فعلی با این پشتیبان:"
  echo "  sudo bash infra/scripts/backup/restore.sh $FILE --yes-replace-live-data"
  exit 0
fi

echo "▶ ۲. پشتیبانِ ایمنی از وضعیت فعلی"
bash backup.sh || die "پشتیبانِ ایمنی گرفته نشد — بازیابی انجام نشد"

echo "▶ ۳. توقف سرویس‌های برنامه"
qx_compose stop api worker beat budget
restart_app() { qx_compose up -d >/dev/null 2>&1 || true; }

grant_app() {  # نقش برنامه (RLS) روی پایگاهِ تازه دسترسی‌اش را دوباره بگیرد (همان infra/scripts/db/create_app_role.sql، بی تغییر رمز)
  [ "$(sql "$1" "select 1 from pg_roles where rolname='qortex_app'")" = 1 ] || return 0
  qx_compose exec -T db psql -v ON_ERROR_STOP=1 -U "$PU" -d "$1" -q >/dev/null <<SQL
GRANT CONNECT ON DATABASE "$1" TO qortex_app;
GRANT USAGE ON SCHEMA public TO qortex_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO qortex_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO qortex_app;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO qortex_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO qortex_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO qortex_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT EXECUTE ON FUNCTIONS TO qortex_app;
SQL
}

STAMP="$(date +%Y%m%d%H%M%S)"
KEPT=()
restore_db() {  # restore_db DB DUMP — اول روی پایگاه موقت، بعد جابه‌جایی نام؛ پایگاه فعلی با نام دیگر می‌ماند
  local live="$1" dump="$2" tmpdb="qx_restore_${STAMP}_$$" old="${1}_pre_restore_${STAMP}_$$"
  qx_compose exec -T db createdb -U "$PU" "$tmpdb"
  if ! qx_compose exec -T db pg_restore -U "$PU" -d "$tmpdb" --no-owner --no-privileges --single-transaction \
       < "$dump" > "$TMP/restore-$live.log" 2>&1; then
    tail -5 "$TMP/restore-$live.log" | sed 's/^/    /'
    qx_compose exec -T db dropdb -U "$PU" --if-exists "$tmpdb" >/dev/null 2>&1 || true
    restart_app
    die "بازیابی «$live» ناموفق بود؛ پایگاه فعلی دست نخورد و سرویس‌ها دوباره روشن شدند"
  fi
  sql postgres "select count(pg_terminate_backend(pid)) from pg_stat_activity where datname='$live' and pid<>pg_backend_pid()" >/dev/null || true
  rename() { qx_compose exec -T db psql -v ON_ERROR_STOP=1 -U "$PU" -d postgres -q -c "ALTER DATABASE \"$1\" RENAME TO \"$2\"" >/dev/null 2>&1; }
  if [ "$(sql postgres "select 1 from pg_database where datname='$live'")" = 1 ]; then
    if ! rename "$live" "$old"; then
      qx_compose exec -T db dropdb -U "$PU" --if-exists "$tmpdb" >/dev/null 2>&1 || true
      restart_app
      die "پایگاه «$live» هنوز اتصال باز دارد و جابه‌جا نشد؛ پایگاه فعلی دست نخورد و سرویس‌ها دوباره روشن شدند"
    fi
    KEPT+=("$old")
  fi
  if ! rename "$tmpdb" "$live"; then
    rename "$old" "$live" || true
    restart_app
    die "جابه‌جایی پایگاه بازیابی‌شده ناموفق بود؛ پایگاه پیشین سر جایش برگشت"
  fi
  grant_app "$live"
  ok "«$live» بازیابی شد (پایگاه پیشین با نام «$old» نگه داشته شد)"
}

echo "▶ ۴. بازیابی پایگاه‌ها"
restore_db "$PD" "$DIR/core.dump"
[ "$HAS_BUDGET" = 1 ] && restore_db "$BD" "$DIR/budget.dump"

if [ "$HAS_STORAGE" = 1 ]; then
  echo "▶ ۵. پرونده‌های بارگذاری‌شده"
  if qx_compose run --rm --no-deps -T --entrypoint tar api -C /app -xzf - < "$DIR/storage.tar.gz" >/dev/null 2>&1; then
    ok "بازگردانده شد"
  else
    warn "بازگردانده نشد — دستی: پروندهٔ storage.tar.gz درون پشتیبان"
  fi
fi

echo "▶ ۶. کلید رمزنگاری"
AENV="$(qx_env_path apps/api/.env)"   # before update.sh it may still be at the old path (backend/.env)
OLD_SK="$(qx_get "$DIR/backend.env" SECRET_KEY)"; CUR_SK="$(qx_get "$AENV" SECRET_KEY)"
if [ -n "$OLD_SK" ] && [ -n "$CUR_SK" ] && [ "$OLD_SK" != "$CUR_SK" ]; then
  PREV="$(qx_get "$AENV" PREVIOUS_SECRET_KEYS)"
  case ",$PREV," in
    *",$OLD_SK,"*) ok "SECRET_KEY پشتیبان از پیش در PREVIOUS_SECRET_KEYS هست" ;;
    *) python3 - "$OLD_SK" "$AENV" <<'PY'
import re, sys
old, p = sys.argv[1], sys.argv[2]; s = open(p, encoding="utf-8").read()
m = re.search(r"^PREVIOUS_SECRET_KEYS=(.*)$", s, re.M)
if m:
    cur = m.group(1).strip().strip('"').strip("'")
    val = ",".join(x for x in [cur, old] if x)
    s = s[:m.start()] + f"PREVIOUS_SECRET_KEYS={val}" + s[m.end():]
else:
    s = s.rstrip("\n") + f"\nPREVIOUS_SECRET_KEYS={old}\n"
open(p, "w", encoding="utf-8").write(s)
PY
       ok "SECRET_KEY پشتیبان به PREVIOUS_SECRET_KEYS افزوده شد (۲FA و تنظیمات درگاه‌ها خوانا می‌مانند)" ;;
  esac
else
  ok "همان کلید فعلی"
fi

echo "▶ ۷. روشن کردن سرویس‌ها"
qx_compose up -d >/dev/null
t=0
while :; do
  A="$(qx_ready api || true)"; B="$(qx_ready budget || true)"
  case "$A $B" in ready\ *\ *\ ready\ *) break ;; esac
  [ "$t" -ge "$WAIT" ] && die "سرویس‌ها پس از $WAIT ثانیه آماده نشدند — docker compose --project-directory . -f infra/compose/docker-compose.prod.yml logs --tail 60 api budget"
  sleep "$STEP"; t=$((t + STEP))
done
ok "api و بودجه آماده‌اند"

echo "▶ ۸. سنجش"
bad=0
for k in users organizations proposals; do
  want="$(man "$k")"; got="$(sql "$PD" "select count(*) from $k")"
  if [ -z "$want" ]; then ok "$k: $got"
  elif [ "$want" = "$got" ]; then ok "$k: $got (همان پشتیبان)"
  else printf '  ✗ %s: %s · پشتیبان: %s\n' "$k" "$got" "$want"; bad=1; fi
done
[ "$bad" = 0 ] || die "شمارش‌ها با پشتیبان نمی‌خوانند — پایگاه‌های پیشین (${KEPT[*]:-}) و پشتیبانِ ایمنیِ گام ۲ هستند"
echo "✓ بازیابی انجام شد — پشتیبانِ ایمنیِ وضعیت پیشین در backups/ هست."
if [ "${#KEPT[@]}" -gt 0 ]; then
  echo "  پایگاه‌های پیشین هم نگه داشته شدند: ${KEPT[*]}"
  echo "  پس از اطمینان از درستی سامانه پاکشان کنید، مثلاً:"
  for k in "${KEPT[@]}"; do echo "    docker compose --project-directory . -f infra/compose/docker-compose.prod.yml exec -T db dropdb -U $PU \"$k\""; done
fi
