#!/usr/bin/env bash
# Phase 0 official baseline run inside qx-baseline-runner (Linux).
# Source = the delivered zip itself, extracted with the unix modes it carries (git export lost them on Windows).
set -uo pipefail
ZIP="${1:-/host/qortex-plus-v8.4.2.zip}"
OUT_HOST="${2:-/host/qx-run}"
mkdir -p /work && cd /work
if [[ "$ZIP" == *.tar ]]; then tar -xf "$ZIP" -C /work; else python3 - "$ZIP" <<'PY'
import sys, zipfile, os
z = zipfile.ZipFile(sys.argv[1])
for i in z.infolist():
    p = z.extract(i, "/work")
    m = (i.external_attr >> 16) & 0o777
    if m and not i.is_dir():
        os.chmod(p, m)
print("extracted", len(z.infolist()), "entries")
PY
fi
cd /work/qortex-plus
echo "python: $(python3 --version)  node: $(node --version)  tsc: $(tsc --version)  pg: $(ls /usr/lib/postgresql)"
export QX_RUN_OUT=/tmp/qx-run
finish() { rm -rf "$OUT_HOST"; mkdir -p "$OUT_HOST"; cp -r /tmp/qx-run/. "$OUT_HOST/" 2>/dev/null; echo "copied results to $OUT_HOST"; }
trap finish EXIT
bash tools/predeploy/local/full-run.sh
echo "full-run exit=$?"
