"""مقایسهٔ دو probe بی‌توکن (tests/contract/snapshots/probe.anon.json) — معیار پذیرش هر گام پلن بازسازی.

  python tests/contract/compare_probe.py <قبلی.json> <تازه.json>

هر مسیر: کد وضعیت باید برابر باشد. بدنه هم باید عیناً برابر باشد، جز چند مسیر که ذاتاً در هر درخواست عوض می‌شوند؛
برای آن‌ها فقط شکل JSON (کلیدها، تودرتو) سنجیده می‌شود:
  GET /api/v1/auth/captcha   ← توکن و تصویر تصادفی
  GET /api/v1/public/rates   ← نرخ‌های پشتیبان بر پایهٔ زمان
  GET /api/v1/site/content   ← updated_at زمان ساخت ردیف
  GET /metrics               ← سنجه‌های زمان اجرا
خروجی ۰ یعنی بی‌اختلاف.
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
        if text.lstrip().startswith("{"):        # JSON بریده‌شده (probe فقط ۶۰۰ بایت نگه می‌دارد): ترتیب کلیدها
            return re.findall(r'"([A-Za-z_][\w]*)":', text)
        return text.split("\n", 1)[0][:40]   # متن غیر JSON (مثلاً /metrics): فقط خط اول


def compare(a: dict, b: dict) -> list[str]:
    out = []
    for svc in sorted(set(a) | set(b)):
        ka = {(r["method"], r["path"]): r for r in a.get(svc, [])}
        kb = {(r["method"], r["path"]): r for r in b.get(svc, [])}
        for k in sorted(set(ka) | set(kb)):
            x, y = ka.get(k), kb.get(k)
            if x is None or y is None:
                out.append(f"{svc} {k}: فقط در {'تازه' if x is None else 'قبلی'}")
            elif x["status"] != y["status"]:
                out.append(f"{svc} {k}: وضعیت {x['status']} ← {y['status']}")
            elif k in VOLATILE:
                if body_shape(x["body"]) != body_shape(y["body"]):
                    out.append(f"{svc} {k}: شکل بدنه عوض شد")
            elif x["body"] != y["body"]:
                out.append(f"{svc} {k}: بدنه عوض شد")
    return out


if __name__ == "__main__":
    a, b = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:3])
    diffs = compare(a, b)
    print("\n".join(diffs))
    print(f"probe: {sum(len(v) for v in b.values())} مسیر · {len(diffs)} اختلاف")
    sys.exit(1 if diffs else 0)
