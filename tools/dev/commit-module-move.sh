#!/usr/bin/env bash
# Restructure phase 4 - two commits so git keeps file history:
#   (1) the pure move (git mv, old paths absent), (2) the module aliases at the old paths.
#   bash tools/dev/commit-module-move.sh <module> "<message of the move commit>"
# Expects tools/dev/modularize.py to have run and everything to be staged. Aliases are the staged files that
# existed in HEAD and now only carry the module-alias marker.
set -euo pipefail
cd "$(dirname "$0")/../.."
MOD="$1"; MSG="$2"
MARK="Module alias (restructure phase 4)"
TMP="$(mktemp -d)"
mapfile -t ALIASES < <(git diff --cached --name-only --diff-filter=M | while read -r f; do
  grep -q "$MARK" "$f" 2>/dev/null && [ "$(wc -c < "$f")" -lt 1200 ] && echo "$f"; done)
for f in "${ALIASES[@]}"; do mkdir -p "$TMP/$(dirname "$f")"; cp "$f" "$TMP/$f"; git rm -q --cached "$f"; rm "$f"; done
find apps/api/app/routers apps/api/app/services apps/api/app/models apps/api/app/schemas -type d -empty -delete 2>/dev/null || true
git commit -q -m "$MSG"
for f in "${ALIASES[@]}"; do mkdir -p "$(dirname "$f")"; cp "$TMP/$f" "$f"; git add "$f"; done
git commit -q -m "refactor($MOD): keep the old import paths as module aliases

Each old path now holds sys.modules[__name__] = the moved module (packages
also alias every submodule), so existing imports, private names and
monkeypatches on the old path all reach the same module object.
Separate commit so git records the previous commit as pure renames
(git log --follow keeps the history)."
rm -rf "$TMP"
git log --oneline -2
