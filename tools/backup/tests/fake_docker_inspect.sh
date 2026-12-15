#!/usr/bin/env bash
# جانشینِ «docker inspect -f …» برای server-status.sh: وضعیت از QX_FAKE_STATE خوانده می‌شود
# هر خط: «سرویس وضعیت سلامت ری‌استارت» — نبودِ سرویس در فایل یعنی «running healthy 0»
set -euo pipefail
[ "${1:-}" = inspect ] || exit 2
cid="${!#}"; svc="${cid#fakecid-}"
line="$(grep -E "^$svc " "${QX_FAKE_STATE:-/dev/null}" 2>/dev/null | tail -1 || true)"
if [ -n "$line" ]; then echo "${line#* }"; else echo "running healthy 0"; fi
