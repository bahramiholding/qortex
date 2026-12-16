#!/usr/bin/env python3
"""قرارداد فرانت ↔ بک‌اند: آیا هر درخواستِ فرانت به یک مسیر واقعی سرور می‌رسد و همان فیلدها را می‌فرستد؟

  node tools/predeploy/contract/extract_frontend.mjs apps/panel/src > /tmp/fe.json
  python3 tools/predeploy/contract/check_contract.py /tmp/fe.json [--only auth] [--json out.json]

بی‌نیاز به نصب FastAPI: مسیرها و مدل‌های Pydantic با AST از کد خوانده می‌شوند.
  NO_ROUTE        مسیر یا روشی که سرور ندارد (درخواست همیشه ۴۰۴/۴۰۵ می‌شود)
  UNKNOWN_FIELD   فیلدی که فرانت می‌فرستد ولی مدل سرور ندارد (بی‌صدا دور ریخته می‌شود؛ با extra=forbid ← ۴۲۲)
  MISSING_FIELD   فیلد اجباری مدل که فرانت نمی‌فرستد (همیشه ۴۲۲)
  UNKNOWN_QUERY   پارامتر query که سرور تعریف نکرده
  MISSING_QUERY   پارامتر query اجباری که فرانت نمی‌فرستد
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SIMPLE = {"str", "int", "float", "bool", "UUID", "uuid.UUID", "date", "datetime", "Decimal", "Literal"}
NOT_PARAMS = {"Request", "Response", "AsyncSession", "BackgroundTasks", "CurrentUser", "WebSocket", "UploadFile"}


def _name(n) -> str:
    if isinstance(n, ast.Name):
        return n.id
    if isinstance(n, ast.Attribute):
        return f"{_name(n.value)}.{n.attr}"
    if isinstance(n, ast.Call):
        return _name(n.func)
    if isinstance(n, ast.Subscript):
        return _name(n.value)
    return ""


def _kw(call, k):
    return next((x.value for x in call.keywords if x.arg == k), None) if isinstance(call, ast.Call) else None


def _const(n):
    return n.value if isinstance(n, ast.Constant) else None


def _ann_names(ann) -> set[str]:
    out = set()
    for n in ast.walk(ann) if ann is not None else []:
        if isinstance(n, ast.Name):
            out.add(n.id)
        elif isinstance(n, ast.Attribute):
            out.add(_name(n))
    return out


def _optional(ann) -> bool:
    s = ast.unparse(ann) if ann is not None else ""
    return "None" in s or "Optional" in s


# ── مدل‌های Pydantic ────────────────────────────────────────────────
def collect_models(paths) -> dict[str, dict]:
    raw: dict[str, tuple[list[str], ast.ClassDef]] = {}
    for p in paths:
        tree = ast.parse(Path(p).read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            if isinstance(n, ast.ClassDef):
                raw.setdefault(n.name, ([_name(b) for b in n.bases], n))
    models: dict[str, dict] = {}

    def is_model(name, seen=()):
        if name in ("BaseModel", "pydantic.BaseModel"):
            return True
        if name not in raw or name in seen:
            return False
        return any(is_model(b, seen + (name,)) for b in raw[name][0])

    def fields(name, seen=()):
        if name not in raw or name in seen:
            return {}, "ignore"
        bases, cls = raw[name]
        out: dict[str, dict] = {}
        extra = "ignore"
        camel = False
        for b in bases:
            f, e = fields(b, seen + (name,))
            out.update(f)
            extra = e if e != "ignore" else extra
            camel = camel or any(v.get("camel") for v in f.values()) or _camel_cfg.get(b, False)
        for st in cls.body:
            if isinstance(st, ast.Assign) and any(_name(t) == "model_config" for t in st.targets):
                ex = _kw(st.value, "extra")
                if ex is not None:
                    extra = str(_const(ex))
                if _kw(st.value, "alias_generator") is not None:
                    camel = True
            if isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name):
                fname = st.target.id
                if fname == "model_config" or "ClassVar" in ast.unparse(st.annotation):
                    continue
                req = st.value is None
                alias = None
                if isinstance(st.value, ast.Call) and _name(st.value) in ("Field", "pydantic.Field"):
                    first = st.value.args[0] if st.value.args else _kw(st.value, "default")
                    req = (first is None and _kw(st.value, "default_factory") is None) or (
                        isinstance(first, ast.Constant) and first.value is Ellipsis)
                    a = _kw(st.value, "alias") or _kw(st.value, "validation_alias")
                    alias = _const(a) if a is not None else None
                out[fname] = {"required": req, "alias": alias}
        if camel:
            _camel_cfg[name] = True
            for k, v in out.items():
                v["camel"] = True
                v["alias"] = v["alias"] or re.sub(r"_([a-z0-9])", lambda m: m.group(1).upper(), k)
        return out, extra

    _camel_cfg: dict[str, bool] = {}

    for name in raw:
        if is_model(name):
            f, e = fields(name)
            models[name] = {"fields": f, "extra": e}
    return models


# ── مسیرهای سرور ───────────────────────────────────────────────────
def _router_prefixes(tree) -> dict:
    prefixes = {}
    for st in tree.body:
        if isinstance(st, ast.Assign) and isinstance(st.value, ast.Call) and _name(st.value).endswith("APIRouter"):
            pre = _const(_kw(st.value, "prefix")) or ""
            for t in st.targets:
                prefixes[_name(t)] = pre
    return prefixes


def collect_routes(router_files, base_prefix: str, models: dict) -> list[dict]:
    routes = []
    # v8.4.0: روترهای تفکیک‌شده (app/routers/<نام>/…) شیء router را در یک فایل می‌سازند و بقیهٔ فایل‌های همان
    # بسته آن را import می‌کنند؛ پیشوند هر بسته از همهٔ فایل‌های همان پوشه جمع می‌شود.
    trees = {Path(p): ast.parse(Path(p).read_text(encoding="utf-8")) for p in router_files}
    pkg_prefixes: dict[Path, dict] = {}
    for p, tree in trees.items():
        if (p.parent / "__init__.py").is_file() and p.parent.name != "routers":
            pkg_prefixes.setdefault(p.parent, {}).update(_router_prefixes(tree))
    for p, tree in trees.items():
        prefixes = {**pkg_prefixes.get(p.parent, {}), **_router_prefixes(tree)}
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in fn.decorator_list:
                if not (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)):
                    continue
                rv, meth = _name(dec.func.value), dec.func.attr
                if rv not in prefixes or meth not in ("get", "post", "put", "patch", "delete"):
                    continue
                path = base_prefix + prefixes[rv] + (_const(dec.args[0]) if dec.args else "")
                path_params = set(re.findall(r"\{(\w+)(?::\w+)?\}", path))
                body_model, body_fields, query = None, None, {}
                args = fn.args.args + fn.args.kwonlyargs
                defaults = [None] * (len(fn.args.args) - len(fn.args.defaults)) + list(fn.args.defaults) + list(fn.args.kw_defaults)
                for a, d in zip(args, defaults):
                    if a.arg in ("self",) or a.arg in path_params:
                        continue
                    dn = _name(d) if d is not None else ""
                    if dn.endswith(("Depends", "Header", "Cookie", "File", "Form", "Security")):
                        continue
                    names = _ann_names(a.annotation)
                    if names & NOT_PARAMS:
                        continue
                    mods = [n for n in names if n in models]
                    if mods and not dn.endswith("Query"):
                        body_model = mods[0]
                        body_fields = models[mods[0]]
                        continue
                    alias = _const(_kw(d, "alias")) if dn.endswith("Query") else None
                    if dn.endswith("Query"):
                        first = d.args[0] if d.args else _kw(d, "default")
                        req = isinstance(first, ast.Constant) and first.value is Ellipsis
                    else:
                        req = d is None and not _optional(a.annotation)
                    query[alias or a.arg] = {"required": req}
                routes.append({"method": meth.upper(), "path": path, "file": str(Path(p).relative_to(ROOT)), "line": fn.lineno,
                               "func": fn.name, "body_model": body_model, "body": body_fields, "query": query})
    return routes


def _rx(path: str, wildcard: str) -> re.Pattern:
    out, i = "", 0
    for m in re.finditer(wildcard, path):
        out += re.escape(path[i:m.start()]) + ("(.+)" if ":path" in m.group(0) else "([^/]+)")
        i = m.end()
    return re.compile("^" + out + re.escape(path[i:]) + "/?$")


def main() -> int:
    fe = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    api_files = sorted((ROOT / "apps/api/app/routers").rglob("*.py")) + sorted((ROOT / "apps/api/app/modules").glob("*/api/**/*.py"))   # phase 4
    schema_files = sorted((ROOT / "apps/api/app/schemas").glob("*.py")) + sorted((ROOT / "apps/api/app/modules").glob("*/schemas/**/*.py")) + api_files
    models = collect_models(schema_files)
    routes = collect_routes(api_files, "", models)
    bmodels = collect_models([ROOT / "apps/api/budget_svc/routers.py", ROOT / "apps/api/budget_svc/budget_schema.py"])
    for r in collect_routes([ROOT / "apps/api/budget_svc/routers.py"], "", bmodels):
        r["path"] = r["path"].removeprefix("/api/v1")
        routes.append(r)
    for r in routes:
        r["rx"] = _rx(r["path"], r"\{\w+(?::\w+)?\}")
        r["sample"] = re.sub(r"\{\w+(?::\w+)?\}", "X1", r["path"])

    issues = []
    for c in fe:
        if c["path"] is None:
            continue
        if only and only not in c["path"]:
            continue
        where = f'{c["file"]}:{c["line"]}'
        cands, same_path, unmatched = [], [], []
        for fp in (c.get("paths") or [c["path"]]):
            fp = fp.split("?")[0]
            if c["file"].startswith("lib/budget/") and fp.startswith("{}"):
                fp = "/budget" + fp[2:]          # const B = BUDGET_BASE ?? '/budget' (lib/budget/service.ts)
            f_rx = _rx(fp, r"\{\}")
            f_sample = fp.replace("{}", "X1")
            sp = [r for r in routes if r["rx"].match(f_sample) or f_rx.match(r["sample"])]
            # مسیر ثابت بر مسیر پارامتری مقدم است (مثل FastAPI که به ترتیب تعریف جلو می‌رود)
            exact = [r for r in sp if r["sample"] == f_sample]
            cs = [r for r in (exact or sp) if r["method"] == c["method"]]
            same_path += sp
            if cs:
                cands += cs
            else:
                unmatched.append(fp)
        if cands and unmatched:
            issues.append(("PARTIAL(info)", where, f'{c["method"]} شاخهٔ بی‌مسیر: {unmatched} — دستی بررسی شود که دست‌نیافتنی است'))
        if not cands:
            got = sorted({r["method"] for r in same_path})
            issues.append(("NO_ROUTE", where, f'{c["method"]} {c["path"]}' + (f" (سرور فقط {','.join(got)} دارد)" if got else "")))
            continue
        r = cands[0]
        if c.get("body") and r["body"] is not None and "<form>" not in c["body"]["keys"]:
            flds = r["body"]["fields"]
            names = set(flds) | {v["alias"] for v in flds.values() if v["alias"]}
            unknown = [k for k in c["body"]["keys"] if k not in names]
            if unknown:
                sev = "UNKNOWN_FIELD" + ("(422)" if r["body"]["extra"] == "forbid" else "")
                issues.append((sev, where, f'{c["method"]} {c["path"]} → {r["body_model"]}: {unknown}'))
            if not c["body"]["open"] and not c["body"].get("optional"):
                missing = [k for k, v in flds.items() if v["required"] and k not in c["body"]["keys"]
                           and (v["alias"] or "") not in c["body"]["keys"]]
                if missing:
                    issues.append(("MISSING_FIELD", where, f'{c["method"]} {c["path"]} → {r["body_model"]}: {missing}'))
        q = c.get("query") or {"keys": [], "open": False}
        if r["file"].startswith("apps/api/"):   # core routes (before phase 1: "backend")
            unknown_q = [k for k in q["keys"] if k not in r["query"]]
            if unknown_q:
                issues.append(("UNKNOWN_QUERY", where, f'{c["method"]} {c["path"]}: {unknown_q} (سرور: {sorted(r["query"])})'))
            if not q.get("open"):
                miss_q = [k for k, v in r["query"].items() if v["required"] and k not in q["keys"]]
                if miss_q:
                    issues.append(("MISSING_QUERY", where, f'{c["method"]} {c["path"]}: {miss_q}'))
    for kind, where, msg in sorted(issues):
        print(f"{kind:<16} {where:<58} {msg}")
    print(f"\n{len(fe)} فراخوانی فرانت · {len(routes)} مسیر سرور · {len(issues)} مورد")
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(issues, ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
