#!/usr/bin/env python3
"""ساخت DDL تقریبی از مدل‌های SQLAlchemy (با AST، بی‌نیاز به نصب SQLAlchemy) — فقط برای آزمون ابزار
پاک‌سازی دادهٔ نمونه روی PostgreSQL محلی. جدول، ستون، nullable، کلید اصلی و کلید خارجی (با ondelete)
همان مدل‌ها را دارد؛ نوع‌ها ساده شده‌اند (uuid/text/…)."""
from __future__ import annotations

import ast
import sys
from pathlib import Path

TYPES = {"UUID": "uuid", "Uuid": "uuid", "String": "text", "Text": "text", "Integer": "integer", "BigInteger": "bigint",
         "SmallInteger": "integer", "Boolean": "boolean", "DateTime": "timestamptz", "Date": "date", "Float": "double precision",
         "Numeric": "numeric", "JSONB": "jsonb", "JSON": "jsonb", "ARRAY": "text[]", "LargeBinary": "bytea", "INET": "text",
         "Enum": "text", "Time": "time", "Interval": "interval"}


def _name(n):
    if isinstance(n, ast.Call):
        return _name(n.func)
    if isinstance(n, ast.Attribute):
        return n.attr
    if isinstance(n, ast.Name):
        return n.id
    return ""


def _kw(call, key):
    for k in call.keywords:
        if k.arg == key:
            return k.value
    return None


def _const(n):
    return n.value if isinstance(n, ast.Constant) else None


def tables(paths):
    out = {}
    for p in paths:
        tree = ast.parse(Path(p).read_text(encoding="utf-8"))
        for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
            tname, cols = None, []
            for st in cls.body:
                if isinstance(st, ast.Assign) and any(_name(t) == "__tablename__" for t in st.targets):
                    tname = _const(st.value)
                if isinstance(st, ast.AnnAssign) and isinstance(st.value, ast.Call) and _name(st.value) == "_uuid":
                    cols.append(dict(name=st.target.id, type="uuid", fk=None, ondelete=None, pk=True, nullable=False))
                    continue
                if isinstance(st, ast.AnnAssign) and isinstance(st.value, ast.Call) and _name(st.value) == "mapped_column":
                    col = st.target.id
                    call = st.value
                    if call.args and isinstance(_const(call.args[0]), str):
                        col = _const(call.args[0])
                    ann = ast.unparse(st.annotation)
                    typ, fk, ondel = "text", None, None
                    for a in call.args:
                        nm = _name(a)
                        if nm == "ForeignKey":
                            fk = _const(a.args[0])
                            od = _kw(a, "ondelete")
                            ondel = _const(od) if od is not None else None
                        elif nm in TYPES:
                            typ = TYPES[nm]
                            if nm == "ARRAY" and isinstance(a, ast.Call) and a.args and _name(a.args[0]) == "UUID":
                                typ = "uuid[]"
                    pk = _const(_kw(call, "primary_key")) is True
                    nl = _kw(call, "nullable")
                    nullable = _const(nl) if nl is not None else ("None" in ann or "Optional" in ann)
                    if pk:
                        nullable = False
                    cols.append(dict(name=col, type=typ, fk=fk, ondelete=ondel, pk=pk, nullable=nullable))
            if tname and cols:
                out[tname] = cols
    return out


def ddl(tbls):
    lines = []
    for t, cols in tbls.items():
        pks = [c["name"] for c in cols if c["pk"]]
        body = [f'  "{c["name"]}" {c["type"]}{"" if c["nullable"] else " NOT NULL"}' for c in cols]
        if pks:
            body.append(f'  PRIMARY KEY ({", ".join(pks)})')
        lines.append(f'CREATE TABLE "{t}" (\n' + ",\n".join(body) + "\n);")
    for t, cols in tbls.items():
        for c in cols:
            if c["fk"]:
                pt, pc = c["fk"].split(".")
                if pt not in tbls:
                    continue
                od = f" ON DELETE {c['ondelete']}" if c["ondelete"] else ""
                lines.append(f'ALTER TABLE "{t}" ADD FOREIGN KEY ("{c["name"]}") REFERENCES "{pt}" ("{pc}"){od};')
    return "\n".join(lines)


if __name__ == "__main__":
    print(ddl(tables(sys.argv[1:])))


def model_files(root) -> list[str]:
    """Core model files in both layouts: the monorepo (apps/api/app, plus module models in app/modules/*/models,
    phase 4) and earlier versions (backend/app). Module aliases at old paths have no classes and add nothing."""
    import glob
    from pathlib import Path as _P
    root = _P(root)
    for base in ("apps/api/app", "backend/app"):
        app = root / base
        if (app / "models").is_dir():
            return sorted(glob.glob(str(app / "models" / "*.py"))) + sorted(glob.glob(str(app / "modules" / "*" / "models" / "*.py")))
    return []
