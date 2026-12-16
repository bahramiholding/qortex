#!/usr/bin/env bash
# پلن بازسازی، فاز ۳ — سنجش «بودجه درون‌فرایندی» پیش از جابه‌جایی Caddy (فقط محیط محلی، کانتینرهای دورریختنی).
#   bash tools/predeploy/local/inprocess-check.sh <ایمیج api> <کانتینر آزمون مرجع> <probe خط پایه>
# پشتهٔ smoke.sh (api + سرویس جدای budget) را بالا می‌آورد، یک api دوم با QX_BUDGET_INPROCESS=1 کنارش روشن می‌کند و
# همهٔ ۳۸۳ مسیر (هسته و بودجه) را فقط از راه همان api دوم probe می‌کند؛ سپس با probe خط پایه مقایسه می‌کند.
set -uo pipefail
IMG="${1:?ایمیج api}"; RUNNER="${2:-qx-baseline-runner:3}"; BASE="${3:-tests/contract/snapshots/probe.anon.json}"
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
echo "== api2 (درون‌فرایندی) آماده: $ok"
[ $ok = 1 ] || { docker logs --tail 40 $N-api2; exit 1; }
cp "$ROOT/tests/contract/snapshots/probe.anon.json" /tmp/qx-probe-before.json 2>/dev/null || true
docker run --rm --network $N -v "$ROOT:/repo" -w /repo "$RUNNER" \
  python3 tests/contract/snapshot.py probe "http://$N-api2:8000" "http://$N-api2:8000" | tail -1
cp "$ROOT/tests/contract/snapshots/probe.anon.json" /tmp/qx-probe-inproc.json
cp /tmp/qx-probe-before.json "$ROOT/tests/contract/snapshots/probe.anon.json" 2>/dev/null || true   # اسنپ‌شات خط پایه دست نخورد
"$(command -v python3 >/dev/null && python3 -c "" 2>/dev/null && echo python3 || echo python)" "$ROOT/tests/contract/compare_probe.py" "$BASE" /tmp/qx-probe-inproc.json
rc=$?
[ "${KEEP:-0}" = 1 ] || { docker rm -f $N-api2 $N-api $N-budget $N-db $N-redis >/dev/null 2>&1; docker network rm $N >/dev/null 2>&1; }
exit $rc
