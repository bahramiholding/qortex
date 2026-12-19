#!/usr/bin/env python3
"""چک‌لیست پسرفت: هر باگِ رفع‌شده (items.py) را روی یک نسخهٔ کد می‌سنجد — v8.3.4.

  # نسخهٔ فعلی، همراه نتیجهٔ آزمون‌های مرورگر (پوشهٔ لاگ‌ها)
  python3 tools/predeploy/regression/run_checklist.py --label v8.3.4 --e2e /tmp/e2e-logs --json out/v834.json

  # یک نسخهٔ قدیمی: کدِ آن نسخه + آزمون‌ها و ابزارهای همین نسخه روی آن
  python3 tools/predeploy/regression/run_checklist.py --root /path/qortex-plus-v8.1 --label v8.1 --json out/v81.json

  # جدول مقایسهٔ نسخه‌ها (Markdown)
  python3 tools/predeploy/regression/run_checklist.py --compare out/v8.json out/v81.json … --md CHECKLIST.md

نتیجهٔ هر بررسی: ✓ درست · ✗ نادرست (باگ هست یا آزمونش رد شد) · — اجرا نشد (مثلاً بی‌لاگ مرورگر).
یک مورد ✓ است فقط اگر هیچ بررسی‌اش ✗ نباشد و دست‌کم یکی اجرا شده باشد.
آزمون‌های پایگاه‌داده به PostgreSQL نیاز دارند (PGHOST/PGPORT/PGUSER)؛ بی‌آن «—» می‌شوند.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
from items import GROUPS, ITEMS  # noqa: E402

OK, BAD, NA = "✓", "✗", "—"
contract_out: dict[str, str] = {}
TSX = os.environ.get("QX_TSX", "/opt/npm-tools/node_modules/.bin/tsx")
NODE_PATH = os.environ.get("QX_NODE_PATH", "/opt/npm-tools/node_modules")
OVERLAY = ["apps/api/tests_predeploy", "apps/panel/tests_predeploy", "tools/predeploy/contract", "tools/predeploy/i18n_auth_audit.py",
           "tools/predeploy/i18n_fe_check.mts", "tools/predeploy/secret_scan.py", "infra/scripts/db-clean/tests",
           "infra/scripts/backup/tests", "tools/predeploy/healthchecks", "infra/monitoring/tests"]

# Restructure phase 4: moved code leaves a module alias at its old path. Code checks ("has"/"not") must read the
# real file or package, exactly the code they read before the move. On older versions (--root) there are no
# aliases, so this changes nothing there.
_ALIAS = "Module alias (restructure phase 4)"
_ALIAS_MOD = re.compile(r"importlib\.import_module\('([\w.]+)'\)")


def follow_alias(f: Path) -> Path:
    for cand, is_pkg in ((f, False), (f.with_suffix("") / "__init__.py", True)):
        if cand.is_file():
            txt = cand.read_text(encoding="utf-8", errors="replace")
            m = _ALIAS_MOD.search(txt) if _ALIAS in txt else None
            if m is None:
                return f
            base = next(a for a in cand.parents if a.name == "app").parent
            target = base.joinpath(*m.group(1).split("."))
            return target if is_pkg else target.with_suffix(".py")
    return f


def code_check(orig: Path, c) -> tuple[str, str]:
    """One ("has"|"not", path, pattern) check on the code under orig: (status, note)."""
    f = follow_alias(orig / c[1])
    pkg = f.with_suffix("")   # v8.4.0: "routers/licensing.py" is the package routers/licensing/
    files = [f] if f.is_file() else sorted(pkg.rglob("*.py")) if pkg.is_dir() else []
    if not files:
        return BAD, "فایل نیست"
    text = "\n".join(x.read_text(encoding="utf-8", errors="replace") for x in files)
    found = re.search(c[2], text) is not None
    return (OK if found == (c[0] == "has") else BAD), ""


def sh(cmd, cwd, timeout=1200, env=None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, shell=isinstance(cmd, str),
                          env={**os.environ, **(env or {})})


def prepare(root: Path) -> Path:
    """کد نسخهٔ هدف + آزمون‌ها و ابزارهای همین نسخه (تا یک معیار برای همه باشد)."""
    if root.resolve() == REPO:
        return REPO
    work = Path(tempfile.mkdtemp(prefix="qx-check-"))
    dst = work / "qortex-plus"
    shutil.copytree(root, dst, ignore=shutil.ignore_patterns("node_modules", ".git", "__pycache__", ".next"))
    for rel in OVERLAY:
        src, d = REPO / rel, dst / rel
        if d.is_dir():
            shutil.rmtree(d)
        elif d.exists():
            d.unlink()
        d.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree(src, d, ignore=shutil.ignore_patterns("__pycache__", "out")) if src.is_dir() else shutil.copy2(src, d))
    return dst


# ── اجرای مجموعه‌ها ─────────────────────────────────────────────────────────
def run_pytest(tree: Path) -> tuple[dict, set]:
    junit = Path(tempfile.mkdtemp(prefix="qx-junit-")) / "junit.xml"   # بیرون از مخزن تا در git نیفتد
    sh([sys.executable, "-m", "pytest", "-q", "tests_predeploy", "-p", "no:cacheprovider", "--continue-on-collection-errors",
        f"--junitxml={junit}"], cwd=tree / "apps" / "api", timeout=1800,
       env={"QX_ESBUILD": os.environ.get("QX_ESBUILD", "/opt/npm-tools/node_modules/.bin/esbuild"), "NODE_PATH": NODE_PATH})
    seen: dict[str, set] = {}
    broken: set[str] = set()
    if not junit.exists():
        return {}, {"*"}
    for tc in ET.parse(junit).getroot().iter("testcase"):
        cls, name = tc.get("classname", ""), tc.get("name", "")
        status = "fail" if (tc.find("failure") is not None or tc.find("error") is not None) else (
            "skip" if tc.find("skipped") is not None else "pass")
        if not cls:                                  # خطای بارگذاری ماژول (collection error)
            broken.add(name.split(".")[-1] + ".py")
            continue
        key = f"{cls.split('.')[-1]}.py::{name.split('[')[0]}"
        seen.setdefault(key, set()).add(status)
    res = {k: ("fail" if "fail" in v else "pass" if "pass" in v else "skip") for k, v in seen.items()}
    return res, broken


def run_fe(tree: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for t in ("auth-client", "sms-auth", "no-demo-data"):
        f = tree / "apps/panel/tests_predeploy" / f"{t}.test.mts"
        if not f.exists():
            out[t] = {"_crash": "نیست"}
            continue
        r = sh([TSX, str(f)], cwd=tree / "apps/panel", timeout=600, env={"NODE_PATH": NODE_PATH})
        lines = {}
        for ln in (r.stdout + r.stderr).splitlines():
            if ln.startswith("✓ ") or ln.startswith("✗ "):
                lines[ln[2:].strip()] = ln[0]
        if not lines:
            lines["_crash"] = (r.stderr or r.stdout).strip().splitlines()[-1:] or ["?"]
        out[t] = lines
    return out


def run_tool(tree: Path, name: str, pg: bool) -> tuple[str, str]:
    try:
        if name == "contract":
            fe = tree / "apps/panel"
            r = sh(["node", str(tree / "tools/predeploy/contract/extract_frontend.mjs"), "src", NODE_PATH], cwd=fe)
            if r.returncode:
                return BAD, r.stderr.strip()[-200:]
            calls = Path(tempfile.mkdtemp(prefix="qx-calls-")) / "calls.json"
            calls.write_text(r.stdout, encoding="utf-8")
            r = sh([sys.executable, str(tree / "tools/predeploy/contract/check_contract.py"), str(calls)], cwd=fe)
            contract_out["text"] = r.stdout
            m = re.search(r"(\d+) مورد", r.stdout)
            n = int(m.group(1)) if m else -1
            return (OK if n == 0 else BAD), (r.stdout.strip().splitlines() or ["?"])[-1]
        if name == "i18n":
            r = sh([sys.executable, str(tree / "tools/predeploy/i18n_auth_audit.py")], cwd=tree / "apps/panel",
                   env={"QX_TS_NM": NODE_PATH, "NODE_PATH": NODE_PATH})
            m = re.search(r"جمع: (\d+)", r.stdout)
            return (OK if m and m.group(1) == "0" else BAD), (r.stdout.strip().splitlines() or ["?"])[-1]
        if name == "secret":
            r = sh([sys.executable, str(tree / "tools/predeploy/secret_scan.py"), "."], cwd=tree)
            return (OK if r.returncode == 0 else BAD), (r.stdout.strip().splitlines() or ["?"])[-1]
        if name in ("prepared", "rls", "democlean", "upgrade"):
            if not pg:
                return NA, "PostgreSQL در دسترس نیست"
            script = {"prepared": "test_prepared_sql_live.py", "rls": "test_rls_live.py", "democlean": "test_demo_data.py",
                      "upgrade": "test_upgrade_from_v82_live.py"}[name]
            if name == "democlean" and not (tree / "infra/scripts/db-clean/demo-data.sh").exists():
                return BAD, "ابزار پاک‌سازی دادهٔ نمونه در این نسخه نیست"
            args = [sys.executable, str(tree / "infra/scripts/db-clean/tests" / script)] + ([str(tree)] if name == "prepared" else [])
            r = sh(args, cwd=tree, timeout=1200)
            tail = (r.stdout.strip().splitlines() or r.stderr.strip().splitlines() or ["?"])[-1]
            return (OK if r.returncode == 0 else BAD), tail
        if name in ("opslive", "healthlive", "restorelive"):
            # همین آزمون‌ها روی اسکریپت‌ها و docker-compose همان نسخه (ریشهٔ tree) اجرا می‌شوند
            script = {"opslive": "infra/scripts/backup/tests/test_backup_live.py",
                      "healthlive": "tools/predeploy/healthchecks/test_healthchecks_live.py",
                      "restorelive": "infra/scripts/backup/tests/test_restore_live.py"}[name]
            if name in ("opslive", "restorelive") and not pg:
                return NA, "PostgreSQL در دسترس نیست"
            r = sh([sys.executable, str(tree / script)], cwd=tree, timeout=1500)
            out = r.stdout.strip().splitlines()
            fails = [ln.strip()[2:] for ln in out if ln.strip().startswith("✗ ") and "مورد رد شد" not in ln]
            if r.returncode == 0:
                return OK, (out or ["?"])[-1]
            why = fails[0] if fails else ((r.stderr.strip().splitlines() or out or ["?"])[-1])
            return BAD, why[:160]
        if name == "monlive":   # v8.3.10: پایش اختیاری (infra/monitoring/up.sh) با PostgreSQL واقعی
            if not pg:
                return NA, "PostgreSQL در دسترس نیست"
            if not (tree / "infra/monitoring/up.sh").exists():
                return BAD, "مجموعهٔ پایش در این نسخه نیست"
            r = sh([sys.executable, str(tree / "infra/monitoring/tests/test_stack_live.py"), str(tree)], cwd=tree, timeout=600)
            out = r.stdout.strip().splitlines()
            fails = [ln.strip()[2:] for ln in out if ln.strip().startswith("✗ ")]
            return (OK, (out or ["?"])[-1]) if r.returncode == 0 else (BAD, (fails[0] if fails else (out or ["?"])[-1])[:160])
    except subprocess.TimeoutExpired:
        return BAD, "مهلت تمام شد"
    return NA, "ابزار ناشناخته"


def e2e_logs(d: Path | None) -> dict[str, str]:
    if not d or not d.exists():
        return {}
    return {f.stem: f.read_text(encoding="utf-8", errors="replace") for f in d.glob("*.log")}


# ── ارزیابی ─────────────────────────────────────────────────────────────────
def evaluate(tree: Path, e2e_dir: Path | None, pg: bool, orig: Path | None = None) -> dict:
    """tree: کد نسخه + آزمون‌های همین نسخه؛ orig: کد دست‌نخوردهٔ نسخه (بررسی‌های «کد دارد/ندارد» روی همین)."""
    orig = orig or tree
    py, broken = run_pytest(tree)
    fe = run_fe(tree)
    logs = e2e_logs(e2e_dir)
    tools: dict[str, tuple[str, str]] = {}
    results = []
    for it in ITEMS:
        rows = []
        for c in it["checks"]:
            kind = c[0]
            if kind == "py":
                mod = c[1].split("::")[0]
                st = py.get(c[1])
                if st is None:
                    rows.append((BAD, c, "ماژول آزمون بار نشد (بخشش در این نسخه نیست)" if mod in broken else "آزمون پیدا نشد"))
                else:
                    rows.append(({"pass": OK, "fail": BAD, "skip": NA}[st], c, st))
            elif kind == "fe":
                lines = fe.get(c[1], {})
                hit = [v for k, v in lines.items() if c[2] in k]
                if "_crash" in lines and not hit:
                    rows.append((BAD, c, f"فایل آزمون اجرا نشد: {lines['_crash']}"))
                else:
                    rows.append((OK if hit and all(v == "✓" for v in hit) else BAD, c, "" if hit else "آزمون پیدا نشد"))
            elif kind in ("e2e", "e2e~"):
                log = logs.get(c[1])
                if log is None:
                    rows.append((NA, c, "لاگ آزمون مرورگر نیست"))
                elif kind == "e2e":
                    good = [ln for ln in log.splitlines() if "✓" in ln and c[2] in ln]
                    bad = [ln for ln in log.splitlines() if "✗" in ln and c[2] in ln]
                    rows.append((OK if good and not bad else BAD, c, (bad or [""])[0].strip()[:160]))
                else:
                    rows.append((OK if re.search(c[2], log) else BAD, c, ""))
            elif kind in ("has", "not"):
                st, note = code_check(orig, c)
                rows.append((st, c, note))
            elif kind == "contract~":
                if "contract" not in tools:
                    tools["contract"] = run_tool(tree, "contract", pg)
                full = contract_out.get("text", "")
                if not full:
                    rows.append((BAD, c, tools["contract"][1]))
                else:
                    hit = [ln for ln in full.splitlines() if c[1] in ln and not ln.startswith("PARTIAL(info)")]
                    rows.append((OK if not hit else BAD, c, (hit or [""])[0][:160]))
            elif kind == "tool":
                if c[1] not in tools:
                    tools[c[1]] = run_tool(tree, c[1], pg)
                st, info = tools[c[1]]
                rows.append((st, c, info))
        states = [r[0] for r in rows]
        status = BAD if BAD in states else (OK if OK in states else NA)
        results.append({"id": it["id"], "status": status,
                        "checks": [{"state": s, "check": list(c), "info": i} for s, c, i in rows]})
    return {"items": results, "tools": {k: list(v) for k, v in tools.items()},
            "pytest": {"pass": sum(v == "pass" for v in py.values()), "fail": sum(v == "fail" for v in py.values()),
                       "skip": sum(v == "skip" for v in py.values()), "broken_modules": sorted(broken)}}


# ── گزارش ───────────────────────────────────────────────────────────────────
def check_text(c: list) -> str:
    k = c[0]
    if k == "py":
        return f"`{c[1].replace('.py::', '::')}`"
    if k == "fe":
        return f"فرانت `{c[1]}`: «{c[2]}»"
    if k == "e2e":
        return f"مرورگر `{c[1]}`: «{c[2]}»"
    if k == "e2e~":
        return f"مرورگر `{c[1]}` (خلاصه)"
    if k == "contract~":
        return f"قرارداد API: بی‌ناهمخوانی در `{c[1]}`"
    if k in ("has", "not"):
        return f"کد `{c[1].split('/')[-1]}` {'دارد' if k == 'has' else 'ندارد'}"
    return {"contract": "قرارداد فرانت و بک‌اند ۰", "i18n": "ممیزی زبان ۰", "secret": "جست‌وجوی رمز ۰",
            "prepared": "پروتکل prepared روی PostgreSQL", "rls": "RLS زنده روی PostgreSQL",
            "democlean": "ابزار پاک‌سازی دادهٔ نمونه", "opslive": "پشتیبان/بازیابی/update/server-status روی PostgreSQL",
            "healthlive": "اجرای واقعی healthcheck های beat و caddy",
            "upgrade": "به‌روزرسانی پایگاهِ پُرِ v8.2 تا آخرین مهاجرت روی PostgreSQL",
            "restorelive": "بازیابی از پشتیبان (restore.sh) روی PostgreSQL",
            "monlive": "پایش اختیاری: up.sh و نقش فقط‌خواندنی روی PostgreSQL"}.get(c[1], c[1])


def md_single(res: dict, label: str) -> str:
    by = {r["id"]: r for r in res["items"]}
    n = {s: sum(r["status"] == s for r in res["items"]) for s in (OK, BAD, NA)}
    out = [f"## چک‌لیست {label}", "",
           f"{len(ITEMS)} مورد · {OK} {n[OK]} · {BAD} {n[BAD]} · {NA} {n[NA]}", ""]
    for g, gtitle in GROUPS:
        its = [i for i in ITEMS if i["id"].startswith(g)]
        out += [f"### {gtitle}", "", "| | شناسه | مشکل | از | رفع در | بررسی‌ها |", "|---|---|---|---|---|---|"]
        for it in its:
            r = by[it["id"]]
            checks = "<br>".join(f"{c['state']} {check_text(c['check'])}" + (f" — {c['info']}" if c["state"] != OK and c["info"] else "")
                                 for c in r["checks"])
            if it.get("ask"):
                checks += f"<br>☐ {it['ask']}"
            out.append(f"| {r['status']} | {it['id']} | {it['title']} | {it['origin']} | {it['fixed']} | {checks} |")
        out.append("")
    return "\n".join(out)


def md_compare(files: list[Path]) -> str:
    data = [(json.loads(f.read_text(encoding="utf-8"))) for f in files]
    labels = [d["label"] for d in data]
    out = ["| شناسه | مشکل | رفع در | " + " | ".join(labels) + " |", "|---|---|---|" + "---|" * len(labels)]
    for it in ITEMS:
        cells = []
        for d in data:
            st = next(r["status"] for r in d["items"] if r["id"] == it["id"])
            cells.append(st)
        out.append(f"| {it['id']} | {it['title']} | {it['fixed']} | " + " | ".join(cells) + " |")
    tot = ["**جمع ✓**", "", ""] + [str(sum(r["status"] == OK for r in d["items"])) for d in data]
    out.append("| " + " | ".join(tot) + " |")
    # پسرفت: موردی که در نسخه‌ای درست بود و در نسخه‌ای بعدتر دوباره نادرست شد
    regress = []
    for it in ITEMS:
        seq = [next(r["status"] for r in d["items"] if r["id"] == it["id"]) for d in data]
        for i, st in enumerate(seq):
            if st == BAD and OK in seq[:i]:
                regress.append(f"- {it['id']}: درست در {labels[seq.index(OK)]}، نادرست در {labels[i]}")
                break
    out += ["", "**پسرفت** (درست در نسخه‌ای، نادرست در نسخهٔ بعدتر): " + ("هیچ" if not regress else ""), *regress]
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(REPO))
    ap.add_argument("--label", default="نسخهٔ فعلی")
    ap.add_argument("--e2e")
    ap.add_argument("--json")
    ap.add_argument("--md")
    ap.add_argument("--compare", nargs="*")
    ap.add_argument("--no-pg", action="store_true")
    a = ap.parse_args()
    if a.compare:
        txt = md_compare([Path(f) for f in a.compare])
        Path(a.md).write_text(txt, encoding="utf-8") if a.md else print(txt)
        return 0
    tree = prepare(Path(a.root))
    pg = not a.no_pg and bool(os.environ.get("PGHOST"))
    res = evaluate(tree, Path(a.e2e) if a.e2e else None, pg, Path(a.root).resolve())
    res.update(label=a.label, root=str(Path(a.root).resolve()), at=datetime.now().isoformat(timespec="minutes"))
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    md = md_single(res, a.label)
    if a.md:
        Path(a.md).write_text(md, encoding="utf-8")
    bad = [r["id"] for r in res["items"] if r["status"] == BAD]
    print(f"{a.label}: {len(ITEMS)} مورد · ✓ {sum(r['status'] == OK for r in res['items'])} · ✗ {len(bad)} "
          f"· — {sum(r['status'] == NA for r in res['items'])}" + (f" · رد: {' '.join(bad)}" if bad else ""))
    if tree != REPO:
        shutil.rmtree(tree.parent, ignore_errors=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
