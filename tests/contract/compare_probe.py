"""Compare two tokenless probes (tests/contract/snapshots/probe.anon.json) - acceptance check of every restructure step.

  python tests/contract/compare_probe.py <before.json> <after.json>

Every route: the status code must match. The body must match exactly too, except for a few routes that change on
every request by nature; for those only the JSON shape (keys, nesting) is compared:
  GET /api/v1/auth/captcha   <- random token and image
  GET /api/v1/public/rates   <- time-based fallback rates
  GET /api/v1/site/content   <- updated_at of the row
  GET /metrics               <- runtime metrics
Exit code 0 means no differences.
"""
from __future__ import annotations

import json
import re
import sys

VOLATILE = {("GET", "/api/v1/auth/captcha"), ("GET", "/api/v1/public/rates"), ("GET", "/api/v1/site/content"), ("GET", "/metrics")}


def shape(v):
    if isinstance(v, dict):
        return {k: shape(x) for k, x in sorted(v.items())}
    if isinstance(v, list):
        return [shape(v[0])] if v else []
    return type(v).__name__


def body_shape(text: str):
    try:
        return shape(json.loads(text))
    except ValueError:
        if text.lstrip().startswith("{"):        # truncated JSON (the probe keeps 600 bytes): compare key order
            return re.findall(r'"([A-Za-z_][\w]*)":', text)
        return text.split("\n", 1)[0][:40]   # non-JSON text (e.g. /metrics): first line only


def compare(a: dict, b: dict) -> list[str]:
    out = []
    for svc in sorted(set(a) | set(b)):
        ka = {(r["method"], r["path"]): r for r in a.get(svc, [])}
        kb = {(r["method"], r["path"]): r for r in b.get(svc, [])}
        for k in sorted(set(ka) | set(kb)):
            x, y = ka.get(k), kb.get(k)
            if x is None or y is None:
                out.append(f"{svc} {k}: only in {'after' if x is None else 'before'}")
            elif x["status"] != y["status"]:
                out.append(f"{svc} {k}: status {x['status']} -> {y['status']}")
            elif k in VOLATILE:
                if body_shape(x["body"]) != body_shape(y["body"]):
                    out.append(f"{svc} {k}: body shape changed")
            elif x["body"] != y["body"]:
                out.append(f"{svc} {k}: body changed")
    return out


if __name__ == "__main__":
    a, b = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:3])
    diffs = compare(a, b)
    print("\n".join(diffs))
    print(f"probe: {sum(len(v) for v in b.values())} routes, {len(diffs)} difference(s)")
    sys.exit(1 if diffs else 0)
