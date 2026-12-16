#!/usr/bin/env bash
# قفل کردن تصویرهای Docker به digest و GitHub Actionها به SHA (v8.3.9، ممیزی QX-SC-02).
#
# برچسبی مثل «postgres:16-alpine» یا «actions/checkout@v4» را صاحبش می‌تواند به محتوای دیگری بچسباند؛ digest و SHA
# نه. این ابزار برچسب‌های فعلی را به همان محتوایی که امروز نشان می‌دهند قفل می‌کند و برچسب را کنارش نگه می‌دارد
# (postgres:16-alpine@sha256:…  ·  actions/checkout@<sha> # v4). به اینترنت (Docker Hub و github.com) نیاز دارد؛
# برای همین روی سرور یا رایانهٔ خودتان اجرا می‌شود، نه در محیط ساخت این بسته.
#
#   bash tools/supply-chain/pin.sh            ← فقط پیش‌نمایش؛ هیچ فایلی عوض نمی‌شود
#   bash tools/supply-chain/pin.sh --apply    ← نوشتن در infra/compose/docker-compose.prod.yml، Dockerfileها و .github/workflows
#
# اگر حتی یک مورد پیدا نشود، هیچ فایلی نوشته نمی‌شود. به‌روزرسانی بعدی: .github/dependabot.yml پیشنهادش را می‌دهد؛
# یا همین ابزار را پس از برداشتن @sha256/SHA دوباره اجرا کنید.
set -euo pipefail
cd "$(dirname "$0")/../.."
APPLY=0
[ "${1:-}" = --apply ] && APPLY=1
QX_DOCKER="${QX_DOCKER:-docker}" QX_GIT="${QX_GIT:-git}" python3 - "$APPLY" <<'PY'
import os, re, shlex, subprocess, sys
from pathlib import Path

apply = sys.argv[1] == "1"
docker, git = shlex.split(os.environ["QX_DOCKER"]), shlex.split(os.environ["QX_GIT"])
files = [Path("infra/compose/docker-compose.prod.yml"), *sorted(Path(".").glob("**/Dockerfile")), *sorted(Path(".github/workflows").glob("*.yml"))]
files = [f for f in files if "node_modules" not in f.parts and f.is_file()]
IMG = re.compile(r"^(?P<pre>\s*(?:image:\s*|FROM\s+))(?P<ref>[\w./-]+:[\w.-]+)(?P<post>(?:\s+AS\s+\S+)?\s*)$", re.M | re.I)
USE = re.compile(r"^(?P<pre>\s*-?\s*uses:\s*)(?P<repo>[\w.-]+/[\w.-]+)@(?P<tag>[\w.-]+)(?P<post>\s*(?:#.*)?)$", re.M)
cache, plan, errors = {}, [], []


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=600)


def digest(ref):
    if ref not in cache:
        r = run([*docker, "pull", "-q", ref])
        if r.returncode != 0:
            cache[ref] = None
            errors.append(f"{ref}: docker pull ناموفق — {(r.stderr or r.stdout).strip()[:160]}")
        else:
            r = run([*docker, "image", "inspect", "--format", "{{index .RepoDigests 0}}", ref])
            d = r.stdout.strip().split("@")[-1] if r.returncode == 0 else ""
            cache[ref] = d if re.fullmatch(r"sha256:[0-9a-f]{64}", d) else None
            if cache[ref] is None:
                errors.append(f"{ref}: digest خوانده نشد")
    return cache[ref]


def sha(repo, tag):
    key = f"{repo}@{tag}"
    if key not in cache:
        r = run([*git, "ls-remote", f"https://github.com/{repo}", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"])
        rows = dict((ln.split("\t")[1], ln.split("\t")[0]) for ln in r.stdout.splitlines() if "\t" in ln)
        s = rows.get(f"refs/tags/{tag}^{{}}") or rows.get(f"refs/tags/{tag}")   # برچسب annotated ← کامیتِ زیرش
        cache[key] = s if s and re.fullmatch(r"[0-9a-f]{40}", s) else None
        if cache[key] is None:
            errors.append(f"{key}: SHA پیدا نشد ({(r.stderr or '').strip()[:120]})")
    return cache[key]


new_text = {}
for f in files:
    text = f.read_text(encoding="utf-8")

    def img(m):
        ref = m.group("ref")
        d = digest(ref)
        if not d:
            return m.group(0)
        plan.append((str(f), ref, f"{ref}@{d}"))
        return f"{m.group('pre')}{ref}@{d}{m.group('post')}"

    def use(m):
        repo, tag = m.group("repo"), m.group("tag")
        if re.fullmatch(r"[0-9a-f]{40}", tag):
            return m.group(0)
        s = sha(repo, tag)
        if not s:
            return m.group(0)
        plan.append((str(f), f"{repo}@{tag}", f"{repo}@{s}"))
        return f"{m.group('pre')}{repo}@{s} # {tag}"

    out = USE.sub(use, IMG.sub(img, text)) if f.suffix == ".yml" and ".github" in f.parts else IMG.sub(img, text)
    if out != text:
        new_text[f] = out

for f, old, new in plan:
    print(f"  {f}: {old}  →  {new}")
if errors:
    print("✗ چیزی نوشته نشد؛ این موارد پیدا نشدند:")
    for e in errors:
        print("   ", e)
    sys.exit(1)
if not plan:
    print("✓ همه‌چیز از پیش قفل است.")
    sys.exit(0)
if not apply:
    print(f"\nپیش‌نمایش: {len(plan)} مورد. برای نوشتن: bash tools/supply-chain/pin.sh --apply")
    sys.exit(0)
for f, t in new_text.items():
    f.write_text(t, encoding="utf-8")
print(f"\n✓ {len(plan)} مورد قفل شد. پیش از commit با «git diff» ببینید، سپس یک بار sudo bash update.sh.")
PY
