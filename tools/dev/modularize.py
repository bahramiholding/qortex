"""پلن بازسازی، فاز ۴ — جابه‌جایی یک دامنه به ماژول خودش (فقط جابه‌جایی؛ منطق دست نمی‌خورد).

  python tools/dev/modularize.py <ماژول> --api auth --api auth_security --service phone_otp_rules --model user --schema user

برای هر فایل یا بسته:
  ۱. git mv به apps/api/app/modules/<ماژول>/{api,services,models,schemas}/
  ۲. در مسیر قدیم «نام مستعار» می‌گذارد: sys.modules[__name__] = همان ماژول تازه — هر import قدیمی (حتی نام‌های
     خصوصی مثل proposals._build_engine) و هر monkeypatch روی مسیر قدیم، همان شیء ماژول تازه را می‌بیند.
     (برای بسته‌ها، __init__.py قدیم نام مستعار بسته است و زیرماژول‌ها از مسیر تازه بار می‌شوند.)
  ۳. روترها را در app/kernel/modules.py › LOCATIONS ثبت می‌کند (ترتیب سوار شدن همان می‌ماند).
  ۴. ثابت‌های مسیر را در آزمون‌ها و ابزارها عوض می‌کند (app/routers/X.py ← app/modules/<ماژول>/api/X.py و …).
خروجی: فهرست هر خطی که عوض شد، برای بازبینی.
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


def sh(*a: str) -> None:
    subprocess.run(a, cwd=ROOT, check=True)


def alias_text(new_mod: str, is_pkg: bool) -> str:
    if not is_pkg:
        return (f'"""نام مستعار (پلن بازسازی، فاز ۴): فایل اصلی {new_mod} است. هر import یا monkeypatch روی این مسیر قدیم\n'
                f'همان شیء ماژول تازه را می‌بیند."""\n'
                f"import importlib\nimport sys\n\nsys.modules[__name__] = importlib.import_module({new_mod!r})\n")
    # بسته: زیرماژول‌ها هم نام مستعار می‌گیرند تا «app.routers.<بسته>.<زیر>» نسخهٔ دومی از همان فایل بار نکند
    return (f'"""نام مستعار (پلن بازسازی، فاز ۴): بستهٔ اصلی {new_mod} است. خود بسته و همهٔ زیرماژول‌هایش با همان\n'
            f'اشیای تازه ثبت می‌شوند؛ هیچ فایلی دو بار (با دو نام) بار نمی‌شود."""\n'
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
        ap.add_argument(f"--{k}", action="append", default=[], help=f"نام فایل یا بسته در app/{LAYER[k]}")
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
                print(f"✗ نیست: {src}", file=sys.stderr)
                return 2
            dst = base / layer / (name if is_pkg else f"{name}.py")
            for d in (base, base / layer):
                d.mkdir(parents=True, exist_ok=True)
                init = d / "__init__.py"
                if not init.exists():
                    init.write_text(f'"""پلن بازسازی، فاز ۴ — ماژول {mod}' + (f"، لایهٔ {layer}" if d != base else "") + '."""\n',
                                    encoding="utf-8", newline="\n")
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
            # مسیرهای متنی: app/routers/x.py، apps/api/app/routers/x/…، «routers/x.py» نسبی به app (فهرست مسیرهای عمومی)
            pairs += [(rf"(?<![\w/.-])(app/|apps/api/app/){re.escape(old_rel)}(?=\.py|/|\")", rf"\g<1>{new_rel}"),
                      (rf'(?<=["\'])({re.escape(old_rel)})(?=\.py["\']|/)', new_rel)]
    # رجیستری
    reg = APP / "kernel/modules.py"
    s = reg.read_text(encoding="utf-8")
    for name, new_mod in moved_routers.items():
        if f'"{name}":' not in s.split("LOCATIONS")[1].split("}")[0]:
            s = s.replace('LOCATIONS: dict[str, str] = {\n', f'LOCATIONS: dict[str, str] = {{\n    "{name}": "{new_mod}",\n', 1)
    reg.write_text(s, encoding="utf-8", newline="\n")
    # ثابت‌های مسیر در آزمون‌ها و ابزارها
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
    print(f"✓ {mod}: {sum(len(getattr(a, k)) for k in LAYER)} مورد جابه‌جا شد؛ {len(changed)} خط مسیر در آزمون‌ها/ابزارها", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
