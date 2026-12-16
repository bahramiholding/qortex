"""اسنپ‌شات قرارداد API — فاز ۰ پلن الف (خط پایهٔ v8.4.2). هیچ کد برنامه را تغییر نمی‌دهد.

  python tests/contract/snapshot.py static            # بی نصب: جدول مسیرها و مجوز (ایستا، AST) ← snapshots/routes.static.json
  python tests/contract/snapshot.py openapi           # با FastAPI واقعی: openapi هسته و بودجه ← snapshots/openapi.*.json
  python tests/contract/snapshot.py probe BASE_CORE BASE_BUDGET   # روی سامانهٔ بالا: پاسخ هر مسیر بی توکن ← snapshots/probe.anon.json
  python tests/contract/snapshot.py check             # مقایسهٔ static و openapi فعلی با اسنپ‌شات؛ هر اختلاف = کد خروج ۱

مسیرهای واقعی هر سرویس از app.routes خوانده می‌شود (پیشوند /api/v1 هم‌راه)، نه فقط از دکوراتورها.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SNAP = Path(__file__).with_name("snapshots")
BACKEND = ROOT / "apps" / "api"
BUDGET = ROOT / "apps" / "api"   # budget_svc درون ایمیج api (پلن بازسازی، فاز ۳)


def _dump(name: str, data) -> Path:
    SNAP.mkdir(parents=True, exist_ok=True)
    p = SNAP / name
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return p


def static_routes() -> dict:
    sys.path.insert(0, str(BACKEND / "tests_predeploy"))
    from _authmatrix import matrix  # noqa: PLC0415
    import shutil  # noqa: PLC0415
    import tempfile  # noqa: PLC0415
    core = matrix(BACKEND / "app")
    # matrix فقط فایل‌های زیر پوشهٔ routers/ را می‌خواند؛ بودجه یک فایل routers.py دارد. یک کپی موقت با همان محتوا
    # و routers/routers.py ساخته می‌شود تا همان منطق مجوز بی تغییر روی بودجه هم اجرا شود.
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "budget_svc"
        shutil.copytree(BUDGET / "budget_svc", tmp, ignore=shutil.ignore_patterns("__pycache__", "assets"))
        (tmp / "routers").mkdir()
        (tmp / "routers.py").rename(tmp / "routers" / "routers.py")
        import _authmatrix  # noqa: PLC0415
        saved = _authmatrix.BASE_USER
        _authmatrix.BASE_USER = {"get_principal"}   # وابستگی ورود در بودجه (budget_svc/auth.py) — فقط برای همین فراخوانی
        try:
            budget = matrix(tmp)
        finally:
            _authmatrix.BASE_USER = saved
    for r in budget:
        r["file"] = r["file"].replace("routers/routers.py", "routers.py")
    # مسیرهایی که روی شیئی جز «router» ثبت شده‌اند (مثل backup.public_router) در matrix نیستند
    extra = []
    for p in sorted((BACKEND / "app").rglob("*.py")):
        for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            m = re.match(r"\s*@(\w+)\.(get|post|put|patch|delete)\(\s*[\"']([^\"']*)", line)
            if m and m.group(1) not in ("router", "app"):
                extra.append({"file": p.relative_to(BACKEND / "app").as_posix(), "line": i, "object": m.group(1),
                              "method": m.group(2).upper(), "path": m.group(3)})
    return {"core": sorted(core, key=lambda r: (r["file"], r["path"], r["method"])),
            "core_other_routers": extra,
            "budget": sorted(budget, key=lambda r: (r["file"], r["path"], r["method"])),
            "counts": {"core": len(core), "core_other_routers": len(extra), "budget": len(budget),
                       "total_router": len(core) + len(budget),
                       "total_all": len(core) + len(extra) + len(budget)}}


def _env_for_import() -> None:
    os.environ.setdefault("APP_ENV", "development")
    os.environ.setdefault("SECRET_KEY", "contract-snapshot-only-" + "x" * 64)
    os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://snap:snap@127.0.0.1:1/snap")
    os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:1/0")
    os.environ.setdefault("SERVICE_KEY", "contract-snapshot-only-service-key-" + "y" * 32)
    os.environ.setdefault("CORE_SERVICE_KEY", os.environ["SERVICE_KEY"])


def _routes_of(app) -> list[dict]:
    """همهٔ مسیرهای اجرایی با پیشوند کامل.

    FastAPI 0.141 روترهای include‌شده را به شکل _IncludedRouter نگه می‌دارد (app.routes فقط سطح بالا را دارد)؛
    fastapi.routing.iter_route_contexts همان فهرستی است که خود FastAPI برای تطبیق و OpenAPI می‌سازد."""
    try:
        from fastapi.routing import iter_route_contexts  # noqa: PLC0415
        items = [(c.path, c.methods, c.name, c.route) for c in iter_route_contexts(app.router.routes)]
    except ImportError:
        items = [(r.path, getattr(r, "methods", None), getattr(r, "name", ""), r) for r in app.routes]
    out = []
    for path, methods, name, r in items:
        for m in sorted(x for x in (methods or []) if x not in ("HEAD", "OPTIONS")):
            out.append({"method": m, "path": path, "name": name or "",
                        "status_code": getattr(r, "status_code", None),
                        "include_in_schema": getattr(r, "include_in_schema", True)})
    return sorted(out, key=lambda x: (x["path"], x["method"]))


def openapi() -> dict:
    _env_for_import()
    res = {}
    sys.path.insert(0, str(BACKEND))
    from app.main import app as core  # noqa: PLC0415
    res["core"] = {"openapi": core.openapi(), "routes": _routes_of(core)}
    sys.path.remove(str(BACKEND))
    for m in [k for k in sys.modules if k == "app" or k.startswith("app.")]:
        del sys.modules[m]
    sys.path.insert(0, str(BUDGET))
    res["shims"] = _budget_shims()
    from budget_svc.main import app as budget  # noqa: PLC0415
    res["budget"] = {"openapi": budget.openapi(), "routes": _routes_of(budget)}
    return res


def _budget_shims() -> list[str]:
    """فقط برای استخراج قرارداد، فقط با QX_SNAPSHOT_SHIMS=1، و هرگز در کد برنامه.

    v8.4.2 (zip): budget_svc/services/saved_report_service.py:11 نام ACTING_PREFIX_TOKEN را از budget_svc.auth
    می‌خواهد که هیچ‌جا تعریف نشده است؛ پس budget_svc.main در ایمیج خودش هم import نمی‌شود (docs/baseline.md).
    مقدار این ثابت فقط در زمان اجرا (ساخت توکن) به کار می‌رود و در طرح OpenAPI اثری ندارد. شیم مقدار
    core_client.ACTING_PREFIX را می‌گذارد و نامش در خروجی ثبت می‌شود تا پنهان نماند."""
    if os.environ.get("QX_SNAPSHOT_SHIMS") != "1":
        return []
    import budget_svc.auth as auth  # noqa: PLC0415
    if hasattr(auth, "ACTING_PREFIX_TOKEN"):
        return []
    from budget_svc.core_client import ACTING_PREFIX  # noqa: PLC0415
    auth.ACTING_PREFIX_TOKEN = ACTING_PREFIX
    print("⚠ شیم آزمون: budget_svc.auth.ACTING_PREFIX_TOKEN = core_client.ACTING_PREFIX (فقط برای استخراج OpenAPI)")
    return ["budget_svc.auth.ACTING_PREFIX_TOKEN=core_client.ACTING_PREFIX"]


_PARAM = re.compile(r"\{[^}/]+\}")


def _fill(path: str) -> str:
    def rep(m):
        n = m.group(0)[1:-1].split(":")[0]
        return "00000000-0000-0000-0000-000000000000" if n.endswith("id") else "x"
    return _PARAM.sub(rep, path)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):   # 3xx خودش ثبت شود، نه مقصدش
        return None


def probe(base_core: str, base_budget: str) -> dict:
    """هر مسیر یک بار بی توکن: کد وضعیت و بدنهٔ پاسخ (کوتاه‌شده). فقط محیط محلی/staging؛ هرگز تولید.

    سقف سراسری هسته (GlobalThrottleMiddleware: ۶۰ نوشتن و ۳۰۰ خواندن در دقیقه برای هر IP) دست نمی‌خورد؛
    به‌جایش میان درخواست‌ها QX_PROBE_DELAY ثانیه (پیش‌فرض ۱٫۱) صبر می‌شود تا پاسخ ۴۲۹ جای پاسخ واقعی را نگیرد."""
    import time  # noqa: PLC0415
    delay = float(os.environ.get("QX_PROBE_DELAY", "1.1"))
    opener = urllib.request.build_opener(_NoRedirect)
    rows = json.loads((SNAP / "routes.runtime.json").read_text(encoding="utf-8"))
    out = {}
    for svc, base in (("core", base_core), ("budget", base_budget)):
        res = []
        for r in rows[svc]:
            url = base.rstrip("/") + _fill(r["path"])
            body = b"{}" if r["method"] in ("POST", "PUT", "PATCH") else None
            req = urllib.request.Request(url, data=body, method=r["method"],
                                         headers={"Content-Type": "application/json", "Accept": "application/json",
                                                  "Accept-Language": "fa"})
            time.sleep(delay)
            try:
                with opener.open(req, timeout=20) as resp:
                    code, text = resp.status, resp.read(600)
            except urllib.error.HTTPError as e:
                code, text = e.code, e.read(600)
                if 300 <= code < 400:
                    text = ("Location: " + (e.headers.get("Location") or "")).encode()
            except Exception as e:  # noqa: BLE001
                code, text = None, repr(e).encode()
            res.append({"method": r["method"], "path": r["path"], "status": code,
                        "body": text.decode("utf-8", "replace")})
        out[svc] = res
    return out


def _contract_view(d: dict) -> dict:
    """قرارداد = متد، مسیر، نوع مجوز و وابستگی‌ها؛ این‌که مسیر در کدام فایل تعریف شده جزو قرارداد نیست
    (پلن بازسازی، فاز ۴: کنترلرها از app/routers به app/modules/<ماژول>/api می‌روند)."""
    def strip(rows):
        return sorted((json.dumps({k: v for k, v in r.items() if k not in ("file", "line")}, sort_keys=True, ensure_ascii=False)
                       for r in rows))
    return {k: (strip(v) if isinstance(v, list) else v) for k, v in d.items()}


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "static"
    if cmd == "static":
        d = static_routes()
        print(_dump("routes.static.json", d), d["counts"])
    elif cmd == "openapi":
        d = openapi()
        _dump("openapi.core.json", d["core"]["openapi"])
        _dump("openapi.budget.json", d["budget"]["openapi"])
        rt = {"core": d["core"]["routes"], "budget": d["budget"]["routes"],
              "counts": {"core": len(d["core"]["routes"]), "budget": len(d["budget"]["routes"])},
              "shims": d["shims"]}
        print(_dump("routes.runtime.json", rt), rt["counts"])
    elif cmd == "probe":
        d = probe(sys.argv[2], sys.argv[3])
        print(_dump("probe.anon.json", d), {k: len(v) for k, v in d.items()})
    elif cmd == "check":
        diffs = 0
        cur = _contract_view(static_routes())
        old = _contract_view(json.loads((SNAP / "routes.static.json").read_text(encoding="utf-8")))
        if cur != old:
            diffs += 1
            print("✗ routes.static.json تغییر کرده است")
        try:
            d = openapi()
            for svc in ("core", "budget"):
                ref = json.loads((SNAP / f"openapi.{svc}.json").read_text(encoding="utf-8"))
                if json.loads(json.dumps(d[svc]["openapi"])) != ref:
                    diffs += 1
                    print(f"✗ openapi.{svc}.json تغییر کرده است")
        except ImportError as e:
            print(f"— openapi بررسی نشد (FastAPI نصب نیست): {e}")
        print(f"قرارداد API: {diffs} اختلاف")
        return 1 if diffs else 0
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
