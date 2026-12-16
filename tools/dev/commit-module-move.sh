#!/usr/bin/env bash
# پلن بازسازی، فاز ۴ — دو کامیت برای حفظ تاریخچه: (۱) جابه‌جایی خالص (git mv، بی نام مستعار) و (۲) نام‌های مستعار مسیر قدیم.
#   bash tools/dev/commit-module-move.sh <ماژول> "<پیام کامیت جابه‌جایی>"
# پیش‌فرض: tools/dev/modularize.py اجرا شده و همه‌چیز stage شده است. نام‌های مستعار = فایل‌هایی که هم در HEAD هستند و هم
# حالا فقط «نام مستعار (پلن بازسازی، فاز ۴)» را دارند.
set -euo pipefail
cd "$(dirname "$0")/../.."
MOD="$1"; MSG="$2"
TMP="$(mktemp -d)"
mapfile -t ALIASES < <(git diff --cached --name-only --diff-filter=M | while read -r f; do
  grep -q 'نام مستعار (پلن بازسازی، فاز ۴)' "$f" 2>/dev/null && echo "$f"; done)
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
