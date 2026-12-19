#!/usr/bin/env bash
# Restructure phase 3 - verify the in-process budget before the Caddy switch (local only, throwaway containers).
#   bash tools/predeploy/local/inprocess-check.sh <api image> <reference runner image> <baseline probe>
# Starts the smoke.sh stack (api + separate budget service), adds a second api with QX_BUDGET_INPROCESS=1 and
# probes all 383 routes (core and budget) through that second api only, then compares with the baseline probe.
set -uo pipefail
export MSYS_NO_PATHCONV=1   # Git Bash on Windows would rewrite container paths such as /repo into Windows paths
hp() { if command -v cygpath >/dev/null; then cygpath -m "$1"; else printf '%s' "$1"; fi; }   # host path for -v
IMG="${1:?api image}"; RUNNER="${2:-qx-baseline-runner:3}"; BASE="${3:-tests/contract/snapshots/probe.anon.json}"
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"
N=qx-smoke
KEEP=1 bash "$HERE/smoke.sh" "$IMG" >/tmp/qx-inproc-smoke.log 2>&1 || { tail -20 /tmp/qx-inproc-smoke.log; exit 1; }
PW="$(docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' $N-db | sed -n 's/^POSTGRES_PASSWORD=//p')"
envs() { docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' $N-api | grep -E '^(SECRET_KEY|REDIS_URL|BUDGET_SERVICE_KEY|APP_ENV|DATABASE_URL)='; }
args=(); while IFS= read -r e; do args+=(-e "$e"); done < <(envs)
docker rm -f $N-api2 >/dev/null 2>&1
docker run -d --name $N-api2 --network $N "${args[@]}" -e API_WORKERS=1 -e QX_BUDGET_INPROCESS=1 \
  -e BUDGET_APP_ENV=development -e BUDGET_DATABASE_URL="postgresql+asyncpg://qortex:$PW@$N-db:5432/qortex_budget" \
  -e QORTEX_CORE_URL=http://127.0.0.1:8000 -e BUDGET_WORKERS=1 "$IMG" >/dev/null
ok=0
for i in $(seq 1 60); do
  s=$(docker run --rm --network $N qx-smoke-redis:7-alpine sh -c "wget -q -S -O - http://$N-api2:8000/api/v1/budget/health/ready 2>&1 | head -1")
  case "$s" in *"200 OK"*) ok=1; break;; esac; sleep 3
done
echo "== api2 (in-process) ready: $ok"
[ $ok = 1 ] || { docker logs --tail 40 $N-api2; exit 1; }
# Probe into a fresh file inside a throwaway copy, so the baseline snapshot is never touched and a failed probe
# can never be compared as if it were a result.
OUT="$(mktemp -d)"
docker run --rm --network $N -v "$(hp "$ROOT"):/repo:ro" -v "$(hp "$OUT"):/out" "$RUNNER" sh -c \
  "cp -a /repo /tmp/r && cd /tmp/r && rm -f tests/contract/snapshots/probe.anon.json && python3 tests/contract/snapshot.py probe http://$N-api2:8000 http://$N-api2:8000 | tail -1 \
   && cp tests/contract/snapshots/probe.anon.json /out/qx-probe-inproc.json"
[ -s "$OUT/qx-probe-inproc.json" ] || { echo "probe failed: no result to compare"; exit 1; }
"$(command -v python3 >/dev/null && python3 -c "" 2>/dev/null && echo python3 || echo python)" "$(hp "$ROOT")/tests/contract/compare_probe.py" "$(hp "$BASE")" "$(hp "$OUT")/qx-probe-inproc.json"
rc=$?
[ "${KEEP:-0}" = 1 ] || { docker rm -f $N-api2 $N-api $N-budget $N-db $N-redis >/dev/null 2>&1; docker network rm $N >/dev/null 2>&1; }
exit $rc
