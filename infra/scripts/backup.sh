#!/usr/bin/env bash
# پشتیبان کامل سرور: پایگاه اصلی، پایگاه بودجه، پرونده‌های بارگذاری‌شده و فایل‌های .env — v8.3.7
#
#   bash backup.sh            پشتیبان می‌گیرد (update.sh و زمان‌بندی روزانه همین را اجرا می‌کنند)
#
# گزارش سرور ۱۳ آذر ۱۴۰۵: «یک نسخه، ۱۷۲ ساعت قدمت، ۴ کیلوبایت». v8.3.7 چه چیزهایی را عوض کرد:
#   • نام پایگاه بودجه از apps/budget/.env خوانده می‌شود. پیش‌تر «qortex_budget» ثابت بود و اگر نبود، بی‌صدا رد می‌شد.
#   • محتوای هر dump شمرده می‌شود (جدول و ردیف) و پیام ⚠ می‌دهد. پشتیبانِ پایگاهِ خالی دیگر «✓» نمی‌گیرد.
#   • کنار هر پشتیبان یک فایل .meta (بی‌رمز) نوشته می‌شود. run-all.sh و server-status.sh سن و محتوا را از آن می‌خوانند.
#   • زمان‌بندی روزانه با infra/scripts/backup/schedule.sh نصب می‌شود (install.sh و update.sh خودکار).
#   • قفل: اجرای هم‌زمانِ زمان‌بندی و update.sh روی هم نمی‌افتد.
# بازیابی‌پذیری: bash infra/scripts/backup/verify-backup.sh (روی پایگاه موقت بازیابی و شمارش می‌کند).
set -euo pipefail
umask 077   # فایل‌های پشتیبان (حاوی دادهٔ کامل و رمزها) فقط برای مالک خوانا
cd "$(dirname "$0")/../.."   # ریشهٔ مخزن (از v8.4.2+: اسکریپت در infra/scripts است)
# shellcheck source=infra/scripts/lib/qx-env.sh
. infra/scripts/lib/qx-env.sh

mkdir -p backups
exec 9>backups/.lock
if command -v flock >/dev/null 2>&1 && ! flock -n 9; then
  echo "⚠ پشتیبان دیگری در حال اجراست — این اجرا رد شد"; exit 0
fi

PU="$(qx_core_user)"; PD="$(qx_core_db)"; BD="$(qx_budget_db)"
TS="$(date +%Y%m%d-%H%M%S)"; OUT="backups/tmp-$TS"; mkdir -p "$OUT"
trap 'rm -rf "$OUT"' EXIT
WARN=()
sql() { qx_compose exec -T db psql -U "$PU" -d "$1" -tAq -c "$2" 2>/dev/null | tr -d '[:space:]'; }
toc_tables() { qx_compose exec -T db pg_restore -l < "$1" 2>/dev/null | grep -c " TABLE DATA " || true; }
fsize() { stat -c%s "$1" 2>/dev/null || stat -f%z "$1" 2>/dev/null || echo 0; }

echo "پشتیبان $TS — پایگاه اصلی «$PD»، پایگاه بودجه «$BD»"

# ۱) پایگاه اصلی — شکستش یعنی پشتیبان نداریم: خروج با خطا
qx_compose exec -T db pg_dump -U "$PU" -Fc "$PD" > "$OUT/core.dump"
CORE_TABLES="$(toc_tables "$OUT/core.dump")"
CORE_MIG="$(sql "$PD" "SELECT version_num FROM $QX_CORE_VERSION_TABLE" || true)"
USERS="$(sql "$PD" "SELECT count(*) FROM users" || true)"
ORGS="$(sql "$PD" "SELECT count(*) FROM organizations" || true)"
PROPOSALS="$(sql "$PD" "SELECT count(*) FROM proposals" || true)"
if [ "${CORE_TABLES:-0}" -lt 5 ]; then
  WARN+=("پایگاه اصلی تقریباً خالی است (${CORE_TABLES:-0} جدول) — شاید مهاجرت‌ها هنوز اجرا نشده‌اند")
fi

# ۲) پایگاه بودجه — نامش از apps/budget/.env؛ نبودنش پنهان نمی‌ماند
BUDGET_TABLES=""; BUDGET_MIG=""
if [ "$(sql postgres "SELECT 1 FROM pg_database WHERE datname = '$BD'")" = "1" ]; then
  qx_compose exec -T db pg_dump -U "$PU" -Fc "$BD" > "$OUT/budget.dump"
  BUDGET_TABLES="$(toc_tables "$OUT/budget.dump")"
  BUDGET_MIG="$(sql "$BD" "SELECT version_num FROM $QX_BUDGET_VERSION_TABLE" || true)"
  [ -n "$BUDGET_MIG" ] || WARN+=("پایگاه بودجه «$BD» نسخهٔ مهاجرت ندارد ($QX_BUDGET_VERSION_TABLE)")
else
  WARN+=("پایگاه بودجه «$BD» پیدا نشد — بودجه پشتیبان گرفته نشد (BUDGET_DATABASE_URL در apps/budget/.env)")
fi

# ۳) پرونده‌های بارگذاری‌شده
if qx_compose exec -T api tar -C /app -czf - storage > "$OUT/storage.tar.gz" 2>/dev/null; then :; else
  WARN+=("پرونده‌های بارگذاری‌شده (storage) خوانده نشد — api در حال اجراست؟")
  rm -f "$OUT/storage.tar.gz"
fi

# ۴) تنظیمات
cp .env "$OUT/root.env" 2>/dev/null || WARN+=(".env ریشه نیست")
AENV="$(qx_env_path apps/api/.env)"
cp "$AENV" "$OUT/backend.env" 2>/dev/null || WARN+=("$AENV نیست")
BENV="$(qx_env_path apps/budget/.env)"
cp "$BENV" "$OUT/budget.env" 2>/dev/null || WARN+=("$BENV نیست")

BP="$(qx_get .env BACKUP_PASSPHRASE)"
[ -n "$BP" ] || WARN+=("BACKUP_PASSPHRASE در .env نیست — پشتیبان (همراه رمزهای .env) رمزنگاری نشد")

# ۵) مانیفست (داخل بایگانی) و .meta (کنار بایگانی، بی‌رمز و بی‌داده)
META="backups/qortex-$TS.meta"
{
  echo "created_at=$(date -Iseconds)"
  echo "release=$(cat VERSION 2>/dev/null || echo '?')"
  echo "core_db=$PD"
  echo "core_bytes=$(fsize "$OUT/core.dump")"
  echo "core_tables=${CORE_TABLES:-0}"
  echo "core_migration=${CORE_MIG:-}"
  echo "users=${USERS:-}"
  echo "organizations=${ORGS:-}"
  echo "proposals=${PROPOSALS:-}"
  echo "budget_db=$BD"
  echo "budget_bytes=$( [ -f "$OUT/budget.dump" ] && fsize "$OUT/budget.dump" || echo 0)"
  echo "budget_tables=${BUDGET_TABLES:-0}"
  echo "budget_migration=${BUDGET_MIG:-}"
  echo "storage_bytes=$( [ -f "$OUT/storage.tar.gz" ] && fsize "$OUT/storage.tar.gz" || echo 0)"
  echo "encrypted=$( [ -n "$BP" ] && echo yes || echo no)"
  echo "warnings=${#WARN[@]}"
  for w in ${WARN[@]+"${WARN[@]}"}; do echo "warning=$w"; done
} > "$OUT/manifest.txt"

tar -C backups -czf "backups/qortex-$TS.tar.gz" "tmp-$TS"
FILE="backups/qortex-$TS.tar.gz"
if [ -n "$BP" ]; then
  BACKUP_PASSPHRASE="$BP" openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass env:BACKUP_PASSPHRASE \
    -in "$FILE" -out "$FILE.enc"
  rm -f "$FILE"; FILE="$FILE.enc"
fi
chmod 600 "$FILE"
# ۵.۵) نسخهٔ بیرون از سرور — v8.3.8 (ممیزی QX-DR-02): پشتیبانی که فقط روی همان دیسک است، با از دست رفتن
# سرور همراهش از بین می‌رود. BACKUP_OFFSITE_CMD در .env (اختیاری) پس از هر پشتیبان اجرا می‌شود؛
# {file} و {meta} جای مسیر فایل‌ها می‌نشینند. نمونه‌ها:
#   BACKUP_OFFSITE_CMD=rclone copy {file} offsite:qortex-backups
#   BACKUP_OFFSITE_CMD=scp -q {file} {meta} backup@10.0.0.5:/srv/qortex/
OFFSITE="off"
OCMD="$(qx_get .env BACKUP_OFFSITE_CMD)"
{ cat "$OUT/manifest.txt"; echo "file=$(basename "$FILE")"; echo "file_bytes=$(fsize "$FILE")"; } > "$META"
chmod 600 "$META"
if [ -n "$OCMD" ]; then
  OCMD="${OCMD//\{file\}/$FILE}"; OCMD="${OCMD//\{meta\}/$META}"
  if timeout "${BACKUP_OFFSITE_TIMEOUT:-900}" bash -c "$OCMD" > "$OUT/offsite.log" 2>&1; then
    OFFSITE="ok"
  else
    OFFSITE="failed"; WARN+=("نسخهٔ بیرون از سرور فرستاده نشد: $(tail -1 "$OUT/offsite.log" | cut -c1-160)")
  fi
fi
echo "offsite=$OFFSITE" >> "$META"

# ۶) نگه‌داری: تازه‌ترین BACKUP_KEEP نسخه (پیش‌فرض ۱۴)
KEEP="$(qx_get .env BACKUP_KEEP)"; KEEP="${KEEP:-14}"
{ ls -1t backups/qortex-*.tar.gz* 2>/dev/null || true; } | grep -E '\.tar\.gz(\.enc)?$' | tail -n +"$((KEEP + 1))" | while read -r f; do
  rm -f "$f" "${f%.tar.gz*}.meta"
done || true

echo "  پایگاه اصلی: $(( $(fsize "$OUT/core.dump") / 1024 )) کیلوبایت · ${CORE_TABLES:-0} جدول · مهاجرت ${CORE_MIG:-؟} · کاربر ${USERS:-؟}"
[ -f "$OUT/budget.dump" ] && echo "  پایگاه بودجه: $(( $(fsize "$OUT/budget.dump") / 1024 )) کیلوبایت · ${BUDGET_TABLES:-0} جدول · مهاجرت ${BUDGET_MIG:-؟}"
for w in ${WARN[@]+"${WARN[@]}"}; do echo "  ⚠ $w"; done
if [ "${#WARN[@]}" -gt 0 ]; then
  # پیش‌تر پشتیبانِ پایگاهِ خالی هم «✓» می‌گرفت (گزارش سرور ۲: ۴ کیلوبایت)
  echo "⚠ $FILE ($(( $(fsize "$FILE") / 1024 )) کیلوبایت) — با ${#WARN[@]} هشدار؛ بالا را بخوانید"
else
  echo "✓ $FILE ($(( $(fsize "$FILE") / 1024 )) کیلوبایت)"
fi
