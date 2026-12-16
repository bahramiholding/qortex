"""Restructure phase 4 - move one domain into its own module (moves only; no logic changes).

  python tools/dev/modularize.py <module> --api auth --api auth_security --services phone_otp_rules --models user --schemas user

For every file or package:
  1. git mv to apps/api/app/modules/<module>/{api,services,models,schemas}/
  2. leave a module alias at the old path: sys.modules[__name__] = the moved module. Every old import (private
     names such as proposals._build_engine included) and every monkeypatch on the old path reaches the same
     module object. A package alias also registers every submodule, so nothing is loaded twice under two names.
  3. register moved routers in app/kernel/modules.py > LOCATIONS (mount order unchanged).
  4. rewrite path constants in tests and tools (app/routers/x.py -> app/modules/<module>/api/x.py, ...).
Prints every rewritten line for review.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "apps/api/app"
LAYER = {"api": "routers", "services": "services", "models": "models", "schemas": "schemas"}
LAYER_TITLE = {"api": "api (controllers)", "services": "services", "models": "models", "schemas": "schemas"}
MARK = "Module alias (restructure phase 4)"


def sh(*a: str) -> None:
    subprocess.run(a, cwd=ROOT, check=True)


def alias_text(new_mod: str, is_pkg: bool) -> str:
    if not is_pkg:
        return (f'"""{MARK}: the real module is {new_mod}. Any import or monkeypatch on this old path\n'
                f'reaches that same module object."""\n'
                f"import importlib\nimport sys\n\nsys.modules[__name__] = importlib.import_module({new_mod!r})\n")
    return (f'"""{MARK}: the real package is {new_mod}. The package and every submodule are registered\n'
            f'under this old name as the same objects, so no file is ever loaded twice under two names."""\n'
            f"import importlib\nimport pkgutil\nimport sys\n\n"
            f"_new = importlib.import_module({new_mod!r})\n"
            f"for _m in pkgutil.iter_modules(_new.__path__):\n"
            f"    sys.modules[f\"{{__name__}}.{{_m.name}}\"] = importlib.import_module(f\"{new_mod}.{{_m.name}}\")\n"
            f"sys.modules[__name__] = _new\n")


def rewrite(f: Path, pairs: list[tuple[str, str]]) -> list[str]:
    raw = f.read_bytes()
    try:
        s = raw.decode("utf-8")
    except UnicodeDecodeError:
        return []
    crlf = b"\r\n" in raw
    s = s.replace("\r\n", "\n")
    o = s
    for a, b in pairs:
        s = re.sub(a, b, s)
    if s == o:
        return []
    f.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    return [f"{f.relative_to(ROOT).as_posix()}:{i}: {y.strip()[:170]}"
            for i, (x, y) in enumerate(zip(o.splitlines(), s.splitlines()), 1) if x != y]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("module")
    for k in LAYER:
        ap.add_argument(f"--{k}", action="append", default=[], help=f"file or package name in app/{LAYER[k]}")
    a = ap.parse_args()
    mod = a.module
    base = APP / "modules" / mod
    pairs: list[tuple[str, str]] = []
    moved_routers: dict[str, str] = {}
    for layer, old_dir in LAYER.items():
        for name in getattr(a, layer):
            src_pkg, src_file = APP / old_dir / name, APP / old_dir / f"{name}.py"
            is_pkg = src_pkg.is_dir()
            src = src_pkg if is_pkg else src_file
            if not src.exists():
                print(f"missing: {src}", file=sys.stderr)
                return 2
            dst = base / layer / (name if is_pkg else f"{name}.py")
            for d in (base, base / layer):
                d.mkdir(parents=True, exist_ok=True)
                init = d / "__init__.py"
                if not init.exists():
                    title = f"Restructure phase 4 — module {mod}" + (f", {LAYER_TITLE[layer]} layer" if d != base else "")
                    init.write_text(f'"""{title}."""\n', encoding="utf-8", newline="\n")
            sh("git", "mv", str(src.relative_to(ROOT)), str(dst.relative_to(ROOT)))
            new_mod = f"app.modules.{mod}.{layer}.{name}"
            if is_pkg:
                src_pkg.mkdir()
                (src_pkg / "__init__.py").write_text(alias_text(new_mod, True), encoding="utf-8", newline="\n")
            else:
                src_file.write_text(alias_text(new_mod, False), encoding="utf-8", newline="\n")
            if layer == "api":
                moved_routers[name] = new_mod
            old_rel, new_rel = f"{old_dir}/{name}", f"modules/{mod}/{layer}/{name}"
            # text paths: app/routers/x.py, apps/api/app/routers/x/..., and quoted app-relative "routers/x.py"
            pairs += [(rf"(?<![\w/.-])(app/|apps/api/app/){re.escape(old_rel)}(?=\.py|/|\")", rf"\g<1>{new_rel}"),
                      (rf'(?<=["\'])({re.escape(old_rel)})(?=\.py["\']|/)', new_rel)]
    reg = APP / "kernel/modules.py"
    s = reg.read_text(encoding="utf-8")
    for name, new_mod in moved_routers.items():
        if f'"{name}":' not in s.split("LOCATIONS")[1].split("}")[0]:
            s = s.replace("LOCATIONS: dict[str, str] = {\n", f'LOCATIONS: dict[str, str] = {{\n    "{name}": "{new_mod}",\n', 1)
    reg.write_text(s, encoding="utf-8", newline="\n")
    changed: list[str] = []
    files = [ROOT / p for p in subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()]
    for f in files:
        rel = f.relative_to(ROOT).as_posix()
        if not f.is_file() or not rel.endswith((".py", ".sh", ".mjs", ".mts", ".yml")):
            continue
        if not (rel.startswith(("apps/api/tests_predeploy/", "tools/", "tests/contract/snapshot.py", "infra/")) or "/tests/" in rel):
            continue
        changed += rewrite(f, pairs)
    print("\n".join(changed))
    print(f"{mod}: moved {sum(len(getattr(a, k)) for k in LAYER)} item(s); rewrote {len(changed)} path line(s) in tests/tools",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
