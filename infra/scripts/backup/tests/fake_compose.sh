#!/usr/bin/env bash
# جانشینِ «docker compose --project-directory . -f infra/compose/docker-compose.prod.yml» برای آزمون محلیِ اسکریپت‌های پشتیبان (v8.3.7).
# فقط همان شکل‌هایی را که backup.sh و verify-backup.sh به کار می‌برند می‌فهمد:
#   exec -T db <pg_dump|pg_restore|psql|createdb|dropdb> …  ← همان ابزار روی PostgreSQL محلی (PGHOST/PGPORT)
#   exec -T api tar -C /app …                                ← tar روی پوشهٔ QX_FAKE_APP
#   exec -T api|budget python -c …                           ← python3 محلی؛ localhost:8000/8100 ← QX_FAKE_API_HTTP/QX_FAKE_BUDGET_HTTP
#   build | up | ps | logs                                   ← فقط چاپ (برای update.sh)
# QX_FAKE_API_DOWN=1: کانتینر api در دسترس نیست (مثل ری‌استارت پیاپی).
set -euo pipefail
case "${1:-}" in
  ps)
    if [ "${2:-}" = -q ]; then
      case " ${QX_FAKE_MISSING:-} " in *" ${3:-} "*) exit 0 ;; esac
      echo "fakecid-${3:-}"; exit 0
    fi
    echo "fake_compose: $*"; exit 0 ;;
  logs)
    svc="${!#}"; f="${QX_FAKE_LOGS:-/nonexistent}/$svc.log"
    [ -f "$f" ] && cat "$f"; exit 0 ;;
  build|up|stop|start|restart) echo "fake_compose: $*"; exit 0 ;;
  run)
    # run --rm --no-deps -T --entrypoint tar api -C /app … ← tar روی QX_FAKE_APP
    shift; ep=""; while [ "$#" -gt 0 ]; do
      case "$1" in --rm|--no-deps|-T) shift ;; --entrypoint) ep="$2"; shift 2 ;; *) break ;; esac; done
    svc="$1"; shift
    if [ "$svc" = caddy ] && [ "${1:-}" = caddy ] && [ "${2:-}" = validate ]; then   # v8.3.9: update.sh
      [ "${QX_FAKE_CADDY_INVALID:-0}" = 1 ] && { echo "Error: adapting config using caddyfile: unrecognized directive" >&2; exit 1; }
      echo "Valid configuration"; exit 0
    fi
    [ "$svc" = api ] || { echo "fake_compose run: فقط api" >&2; exit 2; }
    args=(); for a in "$@"; do [ "$a" = /app ] && a="${QX_FAKE_APP:-/nonexistent}"; args+=("$a"); done
    exec "$ep" "${args[@]}" ;;
esac
[ "${1:-}" = exec ] || { echo "fake_compose: فرمان پشتیبانی نمی‌شود ($*)" >&2; exit 2; }
shift; [ "${1:-}" = -T ] && shift
svc="$1"; shift
case "$svc" in
  db)  exec "$@" ;;
  redis)
    [ -n "${QX_FAKE_REDIS_PORT:-}" ] || { echo "redis is not running" >&2; exit 1; }
    [ "${1:-}" = redis-cli ] && shift
    exec redis-cli -p "$QX_FAKE_REDIS_PORT" "$@" ;;
  api|budget)
    [ "$svc" = api ] && [ "${QX_FAKE_API_DOWN:-0}" = 1 ] && { echo "service \"api\" is not running" >&2; exit 1; }
    if [ "${1:-}" = python ]; then
      args=(python3)
      for a in "${@:2}"; do
        a="${a//http:\/\/localhost:8000/${QX_FAKE_API_HTTP:-http://127.0.0.1:9}}"
        a="${a//http:\/\/localhost:8100/${QX_FAKE_BUDGET_HTTP:-http://127.0.0.1:9}}"
        args+=("$a")
      done
      exec "${args[@]}"
    fi
    args=(); for a in "$@"; do [ "$a" = /app ] && a="$QX_FAKE_APP"; args+=("$a"); done
    exec "${args[@]}" ;;
  *) echo "fake_compose: سرویس ناشناخته $svc" >&2; exit 2 ;;
esac
