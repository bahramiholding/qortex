#!/usr/bin/env python3
"""جست‌وجوی رمز و کلید لو رفته در پوشهٔ پروژه و (اگر .git باشد) کل تاریخچهٔ گیت. فقط کتابخانهٔ استاندارد.

    python3 tools/predeploy/secret_scan.py [مسیر پروژه]
کد خروج ۱ یعنی موردِ مشکوک پیدا شد."""
import os
import re
import subprocess
import sys

PAT = {
    "private_key": r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
    "openai": r"sk-(proj-)?[A-Za-z0-9_-]{20,}",
    "aws": r"AKIA[0-9A-Z]{16}",
    "google_api": r"AIza[0-9A-Za-z_-]{35}",
    "github": r"gh[pousr]_[A-Za-z0-9]{30,}",
    "jwt": r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
    # مقدار رشته‌ای در کد («key = "…"») یا خط env («KEY=…»)؛ عبارت‌های کد مثل request.headers.get نه
    "assign_literal": r"(?i)(secret|api_?key|password|passwd|merchant_?id|access_key|signing_key|service_key|passphrase|token)[\w]*[\"']?\s*[:=]\s*[\"']([^\"'\s]{16,})[\"']",
    "assign_env": r"(?m)^\s*[A-Z_]*(SECRET|API_KEY|PASSWORD|PASSPHRASE|TOKEN|MERCHANT|ACCESS_KEY|SERVICE_KEY|SIGNING_KEY)[A-Z_]*=([^\s#]{16,})\s*$",
    "dburl": r"postgres(ql)?(\+asyncpg)?://[^:\s/]+:([^@\s]{6,})@",
}
SAFE = re.compile(r"(?i)change|example|your|dummy|test|placeholder|xxxx|\.\.\.|CHANGE_ME|not-a-secret|ci-only|qortex:qortex|"
                  r"password@|settings\.|os\.environ|getenv|redacted|\*\*\*|<|\{|\$|super-secret|qortex_access_token|qortex_refresh_token")
SKIP_DIRS = {".git", "node_modules", ".next", "__pycache__", "backups", "dist-package"}
SKIP_EXT = (".png", ".jpg", ".jpeg", ".webp", ".ico", ".woff", ".woff2", ".ttf", ".xlsx", ".pdf", ".zip", ".gz", ".enc")
SENSITIVE_NAMES = re.compile(r"(^|/)(\.env(\.[^/]*)?|id_rsa[^/]*|[^/]*\.pem|[^/]*\.key|[^/]*\.p12|[^/]*\.pfx|[^/]*\.dump|backup-[^/]*\.sql)$")


def _entropy(v: str) -> float:
    import math
    from collections import Counter
    n = len(v)
    return -sum(c / n * math.log2(c / n) for c in Counter(v).values()) if n else 0.0


def _looks_secret(v: str) -> bool:
    """مقدار تصادفی‌نما: فقط ASCII، حرف و رقم هر دو، آنتروپی بالا (شناسه‌هایی مثل auth.x.y رد می‌شوند)."""
    if not v.isascii() or not any(c.isdigit() for c in v) or not any(c.isalpha() for c in v):
        return False
    # نشانی (TOKEN_URL = "https://oauth2…/token") و شناسهٔ کلاینت OAuth گوگل (عمومی است، راز نیست) — پیش‌تر
    # همین دو، گام ۲ run-all را روی کد سالم FAIL می‌کردند.
    if "://" in v or v.endswith(".apps.googleusercontent.com"):
        return False
    return _entropy(v) >= 3.6


def scan_text(t):
    out = []
    for k, p in PAT.items():
        for m in re.finditer(p, t):
            s = m.group(0)
            if SAFE.search(s) or (k == "assign_literal" and "hash" in s.lower()):
                continue
            if k in ("assign_literal", "assign_env", "dburl") and not _looks_secret(m.groups()[-1] or ""):
                continue
            out.append((k, s[:80]))
    return out


def main(root):
    hits = []
    ignore = {x.strip().rstrip("/") for x in os.environ.get("QX_SCAN_IGNORE", "").split(",") if x.strip()}
    for d, ds, fs in os.walk(root):
        ds[:] = [x for x in ds if x not in SKIP_DIRS and os.path.relpath(os.path.join(d, x), root) not in ignore]
        for f in fs:
            p = os.path.join(d, f); rel = os.path.relpath(p, root)
            if rel in ignore:
                continue
            if SENSITIVE_NAMES.search(rel) and not rel.endswith(".env.example"):
                hits.append(("sensitive_file", rel, "فایل حساس در پوشهٔ پروژه — نباید در مخزن/بسته باشد"))
            if f.endswith(SKIP_EXT):
                continue
            try:
                t = open(p, encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            hits += [(k, rel, s) for k, s in scan_text(t)]
    if os.path.isdir(os.path.join(root, ".git")):
        try:
            objs = subprocess.run(["git", "-C", root, "rev-list", "--all", "--objects"], capture_output=True, text=True).stdout.split("\n")
            seen = set()
            for line in objs:
                parts = line.split(" ", 1)
                if len(parts) != 2 or parts[0] in seen or parts[1].endswith(SKIP_EXT) or "node_modules" in parts[1]:
                    continue
                seen.add(parts[0])
                if SENSITIVE_NAMES.search(parts[1]) and not parts[1].endswith(".env.example"):
                    hits.append(("history_file", parts[1], "فایل حساس در تاریخچهٔ گیت"))
                blob = subprocess.run(["git", "-C", root, "cat-file", "-p", parts[0]], capture_output=True).stdout.decode("utf-8", "ignore")
                hits += [(f"history:{k}", parts[1], s) for k, s in scan_text(blob)]
        except FileNotFoundError:
            pass
    for k, f, s in hits:
        print(f"  ✗ {k:16} {f}  {s}")
    print(f"secret-scan: {len(hits)} مورد مشکوک")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
