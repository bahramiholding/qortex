#!/usr/bin/env bash
# Needs postgres:16-alpine and redis:7-alpine tagged qx-smoke-postgres:16-alpine and qx-smoke-redis:7-alpine (from public.ecr.aws/docker/library).
# Local smoke start of the fixed api and budget images (development mode, throwaway containers, no host ports).
# Proves the real entrypoints run: migrations on PostgreSQL 16 + uvicorn + health endpoints answer.
set -u
N=qx-smoke
API_IMG="${1:-qx-api:fix}"; BUD_IMG="${2:-$API_IMG}"   # phase 3: the budget runs from the api image
BUD_EP=()
[ "$BUD_IMG" = "$API_IMG" ] && BUD_EP=(--entrypoint sh)   # budget service command in the api image
PW=smoke-only-pw-$(date +%s)
SK=$(python3 -c "print('s'*64)" 2>/dev/null || printf 's%.0s' $(seq 1 64))
SVC=$(printf 'k%.0s' $(seq 1 48))
cleanup() { docker rm -f $N-api $N-budget $N-db $N-redis >/dev/null 2>&1; docker network rm $N >/dev/null 2>&1; }
cleanup; docker network create $N >/dev/null
docker run -d --name $N-db --network $N -e POSTGRES_USER=qortex -e POSTGRES_PASSWORD=$PW -e POSTGRES_DB=qortex qx-smoke-postgres:16-alpine >/dev/null
docker run -d --name $N-redis --network $N qx-smoke-redis:7-alpine >/dev/null
for i in $(seq 1 30); do docker exec $N-db pg_isready -U qortex >/dev/null 2>&1 && break; sleep 2; done
COMMON=(-e SECRET_KEY=$SK -e REDIS_URL=redis://$N-redis:6379/0 -e BUDGET_SERVICE_KEY=$SVC)
docker run -d --name $N-api --network $N --network-alias api "${COMMON[@]}" -e APP_ENV=development \
  -e DATABASE_URL=postgresql+asyncpg://qortex:$PW@$N-db:5432/qortex -e API_WORKERS=1 "$API_IMG" >/dev/null
docker run -d --name $N-budget --network $N --network-alias budget "${COMMON[@]}" -e BUDGET_APP_ENV=development \
  -e BUDGET_DATABASE_URL=postgresql+asyncpg://qortex:$PW@$N-db:5432/qortex_budget -e QORTEX_CORE_URL=http://api:8000 \
  -e BUDGET_WORKERS=1 "${BUD_EP[@]}" "$BUD_IMG" ${BUD_EP:+./budget-entrypoint.sh} >/dev/null
probe() { docker run --rm --network $N qx-smoke-redis:7-alpine sh -c "wget -q -S -O - $1 2>&1 | head -c 400"; }
ok=0
for i in $(seq 1 60); do
  a=$(probe http://api:8000/health/ready); b=$(probe http://budget:8100/api/v1/budget/health/ready)
  case "$a$b" in *"200 OK"*"200 OK"*) ok=1; break;; esac
  sleep 3
done
echo "== ready: $ok (after ~$((i*3))s)"
for u in http://api:8000/health http://api:8000/health/ready http://api:8000/api/v1/health http://budget:8100/api/v1/budget/health http://budget:8100/api/v1/budget/health/ready; do
  echo "-- $u"; probe $u | grep -E 'HTTP/|^\{' | head -3
done
echo "== migrations"
docker exec $N-db psql -U qortex -d qortex -Atc "select version_num from alembic_version"
docker exec $N-db psql -U qortex -d qortex_budget -Atc "select version_num from budget_alembic_version"
echo "== api log tail"; docker logs --tail 8 $N-api 2>&1 | grep -v SMTP
echo "== budget log tail"; docker logs --tail 8 $N-budget 2>&1
if [ "${KEEP:-0}" = 1 ]; then echo "kept running (network $N)"; else cleanup; fi
[ $ok = 1 ]
