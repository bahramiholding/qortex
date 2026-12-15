#!/usr/bin/env bash
# PostgreSQL 16 محلی برای آزمون‌های زنده (RLS، مهاجرت، پشتیبان، پایش) — v8.3.12
#
#   bash tools/predeploy/local/pg-up.sh            # اگر نیست می‌سازد، اگر خاموش است روشن می‌کند
#   eval "$(bash tools/predeploy/local/pg-up.sh --env)"   # PGHOST/PGPORT/PGUSER را در همین پوسته می‌گذارد
#   bash tools/predeploy/local/pg-up.sh --stop
#
# فقط برای محیط آزمون است: سوپریوزر postgres با احراز «trust» روی سوکت /tmp/pg و 127.0.0.1:5433.
# هرگز روی سرور واقعی اجرا نشود (روی سرور، PostgreSQL داخل Docker است و این اسکریپت به آن کاری ندارد).
set -euo pipefail
PGROOT="${QX_PG_ROOT:-/tmp/pg}"
PGPORT_="${QX_PG_PORT:-5433}"
DATA="$PGROOT/data"
BIN="$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | sort -V | tail -1)"

if [[ "${1:-}" == "--env" ]]; then
  echo "export PGHOST=$PGROOT PGPORT=$PGPORT_ PGUSER=postgres"
  exit 0
fi
[[ -n "$BIN" && -x "$BIN/pg_ctl" ]] || { echo "✗ PostgreSQL پیدا نشد (/usr/lib/postgresql/*/bin/pg_ctl)؛ آزمون‌های زنده «—» می‌شوند." >&2; exit 2; }

# initdb و pg_ctl با کاربر root اجرا نمی‌شوند
RUNAS=()
if [[ "$(id -u)" == "0" ]]; then
  id postgres >/dev/null 2>&1 || useradd -r -m postgres
  RUNAS=(runuser -u postgres --)
fi

if [[ "${1:-}" == "--stop" ]]; then
  [[ -f "$DATA/postmaster.pid" ]] && "${RUNAS[@]}" "$BIN/pg_ctl" -D "$DATA" -m fast stop >/dev/null || true
  echo "PostgreSQL محلی خاموش شد"; exit 0
fi

mkdir -p "$PGROOT"
[[ "$(id -u)" == "0" ]] && chown postgres "$PGROOT"
if [[ ! -s "$DATA/PG_VERSION" ]]; then
  "${RUNAS[@]}" "$BIN/initdb" -D "$DATA" -U postgres --auth=trust -E UTF8 --locale=C.UTF-8 >/dev/null
  cat >> "$DATA/postgresql.conf" <<CONF
port = $PGPORT_
listen_addresses = '127.0.0.1'
unix_socket_directories = '$PGROOT'
fsync = off
synchronous_commit = off
full_page_writes = off
max_connections = 200
CONF
fi
if ! "${RUNAS[@]}" "$BIN/pg_ctl" -D "$DATA" status >/dev/null 2>&1; then
  "${RUNAS[@]}" "$BIN/pg_ctl" -D "$DATA" -l "$PGROOT/server.log" -w start >/dev/null
fi
PATH="$BIN:$PATH" psql -h "$PGROOT" -p "$PGPORT_" -U postgres -d postgres -XAtqc "select version()" | head -1
echo "✓ PostgreSQL محلی آماده: PGHOST=$PGROOT PGPORT=$PGPORT_ PGUSER=postgres"
