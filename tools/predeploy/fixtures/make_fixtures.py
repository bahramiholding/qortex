#!/usr/bin/env python3
"""ساخت دو فایل دادهٔ آزمون مرورگر از روی خود کد — v8.3.12.

  python3 tools/predeploy/fixtures/make_fixtures.py [پوشهٔ خروجی=همین پوشه]

  draft.json   : طرح تجاری نمونهٔ آزمون سرتاسری (e2e_full.py) — عیناً apps/api/tests_predeploy/data/business_plan_draft.py
  needles.json : رشته‌های دادهٔ نمونهٔ فرانت (apps/panel/src/lib/generated/seed.ts) که در حالت واقعی (api) هرگز نباید روی
                 صفحه دیده شوند (api_demo_sweep.py). فقط رشته‌هایی که جای دیگری از apps/panel/src نیامده‌اند (یعنی متن
                 رابط نیستند) و به اندازهٔ کافی خاص‌اند (نام، ایمیل، شماره، عنوان طرح و تیکت، …).
خروجی قطعی است (مرتب‌شده)؛ با هر تغییر seed.ts دوباره ساخته شود.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE


def draft() -> dict:
    sys.path.insert(0, str(ROOT / "apps/api/tests_predeploy"))
    from data.business_plan_draft import DRAFT  # noqa: E402
    return DRAFT


def seed() -> dict:
    src = (ROOT / "apps/panel/src/lib/generated/seed.ts").read_text(encoding="utf-8")
    body = src[src.index("export const SEED = ") + len("export const SEED = "): src.index("\n} as const;") + 2]
    return json.loads(body)


def strings(o, out: set[str]) -> None:
    if isinstance(o, dict):
        for v in o.values():
            strings(v, out)
    elif isinstance(o, list):
        for v in o:
            strings(v, out)
    elif isinstance(o, str):
        out.add(o.strip())


FA = re.compile(r"[؀-ۿ]")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")


def sample_keys() -> tuple[list[str], list[str]]:
    """همان فهرست‌هایی که خود برنامه در حالت واقعی دور می‌ریزد (apps/panel/src/lib/store/db.ts › SAMPLE_LISTS/MAPS).
    فهرست‌های مرجع (قوانین اعتبارسنجی، متن قوانین، نرخ افزونه، ظاهر) عمداً در حالت واقعی می‌مانند و سوزن نیستند."""
    src = (ROOT / "apps/panel/src/lib/store/db.ts").read_text(encoding="utf-8")
    def grab(name: str) -> list[str]:
        block = src[src.index(f"export const {name} = ["):]
        return re.findall(r"'(\w+)'", block[:block.index("] as const")])
    return grab("SAMPLE_LISTS"), grab("SAMPLE_MAPS")


def needles() -> list[str]:
    cand: set[str] = set()
    s = seed()
    lists, maps = sample_keys()
    for k in lists + maps:
        strings(s.get(k), cand)
    keep = set()
    for s in cand:
        if len(s) < 6 or "\n" in s or len(s) > 80 or DATE.match(s):
            continue
        if "@" in s or re.fullmatch(r"09\d{9}", s) or re.fullmatch(r"[A-Z]{2,4}-\d{5,}", s) \
                or (FA.search(s) and " " in s):
            keep.add(s)
    # متن رابط نیست: هیچ فایل دیگری از apps/panel/src (جز خود seed) آن را ندارد
    others = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in (ROOT / "apps/panel/src").rglob("*")
                       if p.is_file() and p.suffix in (".ts", ".tsx", ".json", ".css") and p.name != "seed.ts")
    return sorted(s for s in keep if s not in others)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "draft.json").write_text(json.dumps(draft(), ensure_ascii=False, indent=1), encoding="utf-8")
    n = needles()
    (OUT / "needles.json").write_text(json.dumps(n, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"draft.json و needles.json ({len(n)} رشته) در {OUT}")
