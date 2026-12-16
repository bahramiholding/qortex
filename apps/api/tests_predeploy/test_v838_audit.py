"""v8.3.8 — آزمون برگشتِ یافته‌های ممیزی امنیت و معماری (AUDIT-v8.3.8-FA).

هر آزمون جلوی برگشتِ یکی از یافته‌ها را می‌گیرد:
  QX-PERF-01  ساخت PDF/اکسل حلقهٔ رویداد را قفل می‌کرد       ← run_pdf / run_blocking + اسکن ایستا
  QX-SEC-02   تغییر درگاه پرداخت/پیامک بی ورود دومرحله‌ای     ← admin_guard + سیم‌کشی ۶ مسیر
  QX-PERF-03  ستون‌های پرکاربردِ بی‌ایندکس                      ← مهاجرت 034
  QX-SEC-04   پراکسی باز تصویر Next.js                          ← next.config بدون الگوی «هر میزبان»
  QX-SEC-05   دنبال کردن تغییر مسیر در درخواست درگاه (SSRF)   ← allow_redirects=False
  QX-SEC-06   کد ۲FA در بازهٔ اعتبار دوباره پذیرفته می‌شد       ← totp_replay
  QX-SEC-07   مقایسهٔ پیشوندیِ مسیر ذخیره‌سازی                   ← is_relative_to
  QX-DR-01/02 بازیابی و نسخهٔ بیرون از سرور                       ← restore.sh، BACKUP_OFFSITE_CMD
آزمون‌های زندهٔ همین‌ها: infra/scripts/backup/tests/test_restore_live.py، test_backup_live.py و
infra/scripts/db-clean/tests/test_upgrade_from_v82_live.py.
"""
from __future__ import annotations

from _src import source  # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
import ast
import asyncio
import contextvars
import http.server
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(os.environ.get("QX_REPO_ROOT") or Path(__file__).resolve().parents[3])


def read(rel: str) -> str:
    return source((ROOT / rel))


# ───────────────────────── QX-PERF-01
def test_run_pdf_keeps_event_loop_responsive_and_carries_language():
    from app.core.blocking import run_blocking, run_pdf

    lang = contextvars.ContextVar("lang_probe", default="fa")

    def heavy() -> str:
        end = time.perf_counter() + 0.6
        x = 0
        while time.perf_counter() < end:
            x += 1
        return lang.get()

    async def scenario() -> tuple[str, int, str]:
        lang.set("en")
        ticks = 0

        async def ticker():
            nonlocal ticks
            while True:
                await asyncio.sleep(0.01)
                ticks += 1

        t = asyncio.create_task(ticker())
        got = await run_pdf(heavy)
        got2 = await run_blocking(heavy)
        t.cancel()
        return got, ticks, got2

    got, ticks, got2 = asyncio.run(scenario())
    assert got == "en" and got2 == "en", "زبان درخواست به رشتهٔ PDF نرسید"
    assert ticks >= 15, f"حلقهٔ رویداد در ۱٫۲ ثانیه فقط {ticks} بار جواب داد — قفل شده بود"


HEAVY = {"render_pdf", "to_pdf", "to_xlsx", "write_pdf"}
HEAVY_ATTR_CALLS = {("_pdf", "build"), ("_excel", "build"), ("wb", "save")}
SCAN = ["apps/api/app/modules/reports/api/reporting.py", "apps/api/app/modules/reports/services/report_service.py",
        "apps/api/app/modules/reports/services/report_scheduler.py", "apps/api/app/modules/search/services/search_service.py",
        "apps/api/budget_svc/routers.py", "apps/api/budget_svc/services/io_service.py",
        "apps/api/budget_svc/services/saved_report_service.py"]


@pytest.mark.parametrize("rel", SCAN)
def test_no_blocking_render_inside_async_functions(rel):
    src = read(rel)
    bad = []
    for fn in ast.walk(ast.parse(src)):
        if not isinstance(fn, ast.AsyncFunctionDef):
            continue
        for n in ast.walk(fn):
            if not isinstance(n, ast.Call):
                continue
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            owner = ast.unparse(f.value).split(".")[-1] if isinstance(f, ast.Attribute) else ""
            if name in HEAVY or (owner, name) in HEAVY_ATTR_CALLS:
                bad.append(f"{rel}:{n.lineno} {ast.unparse(f)}(…) در async {fn.name}")
    assert not bad, "کار سنگینِ هم‌گام مستقیم داخل مسیر async:\n" + "\n".join(bad)


# ───────────────────────── QX-SEC-02
def test_admin_step_up_rules(monkeypatch):
    from app.services import admin_guard as g
    monkeypatch.delenv("SUPER_ADMIN_2FA_FOR_GATEWAYS", raising=False)
    assert g.step_up_required() is True
    for off in ("0", "false", "no", "off", " OFF "):
        monkeypatch.setenv("SUPER_ADMIN_2FA_FOR_GATEWAYS", off)
        assert g.step_up_required() is False
    assert g.step_up_blocked(None, True) and g.step_up_blocked("", True)
    assert not g.step_up_blocked("sealed-secret", True) and not g.step_up_blocked(None, False)
    assert "ورود دومرحله‌ای" in g.STEP_UP_MSG


def _endpoint_deps(rel: str) -> dict[str, str]:
    src = read(rel)
    out = {}
    for fn in ast.walk(ast.parse(src)):
        if isinstance(fn, ast.AsyncFunctionDef):
            out[fn.name] = ast.unparse(fn.args)
    return out


def test_gateway_writes_require_2fa_and_reads_do_not():
    deps = _endpoint_deps("apps/api/app/modules/licensing/api/licensing.py")
    for fn in ("create_payment_gateway", "update_payment_gateway", "delete_payment_gateway",
               "create_sms_provider", "update_sms_provider", "delete_sms_provider"):
        assert "_super_admin_with_2fa" in deps[fn], fn
    for fn in ("list_payment_gateways", "list_sms_providers", "request_sms_otp", "login_with_sms"):
        assert "_super_admin_with_2fa" not in deps[fn], f"{fn} نباید ۲FA مدیر بخواهد (جریان کاربران دست نخورد)"
    guard = read("apps/api/app/modules/licensing/api/licensing.py")
    assert "admin_guard.step_up_blocked(secret, True)" in guard and "HTTP_403_FORBIDDEN" in guard
    import json
    en = json.loads(read("apps/api/app/i18n_en.json"))
    from app.services import admin_guard as g
    assert g.STEP_UP_MSG in en, "پیام ۲FA ترجمهٔ انگلیسی ندارد"


# ───────────────────────── QX-PERF-03
def test_migration_034_indexes_match_models_and_chain():
    sys.path.insert(0, str(ROOT / "infra/scripts/db-clean/tests"))

    from schema_from_models import model_files, tables
    src = read("apps/api/alembic/versions/034_plus_fk_indexes.py")
    assert re.search(r'^down_revision = "033_plus_phone_verified"$', src, re.M)
    t = ast.parse(src)
    idx = next(ast.literal_eval(n.value) for n in t.body if isinstance(n, ast.Assign)
               and getattr(n.targets[0], "id", "") == "INDEXES")
    schema = tables(model_files(ROOT))   # phase 4: module models too
    cols = {(tb, c["name"]) for tb, cs in schema.items() for c in cs}
    names = [n for n, _, _ in idx]
    assert len(names) == len(set(names)) and all(len(n) <= 63 for n in names)
    missing = [(tb, c) for _, tb, c in idx if (tb, c) not in cols]
    assert not missing, missing
    assert "IF NOT EXISTS" in src and "DROP INDEX IF EXISTS" in src and "_has_column" in src
    for must in ("ticket_attachments", "proposal_comments", "workflow_instances"):
        assert any(tb == must for _, tb, _ in idx), must


# ───────────────────────── QX-SEC-04
def test_next_image_optimizer_is_not_an_open_proxy():
    cfg = read("apps/panel/next.config.mjs")
    assert "hostname: '**'" not in cfg and 'hostname: "**"' not in cfg
    assert re.search(r"images:\s*\{\s*remotePatterns:\s*\[\s*\]", cfg)


# ───────────────────────── QX-SEC-05
def test_gateway_requests_do_not_follow_redirects():
    from app.services import gateway_adapters as ga

    hits = {"internal": 0}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            if self.path == "/internal":
                hits["internal"] += 1
                self.send_response(200); self.end_headers(); self.wfile.write(b"secret")
            else:
                self.send_response(302); self.send_header("Location", "/internal"); self.end_headers()

        def log_message(self, *a):
            pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        r = ga._request("GET", f"http://127.0.0.1:{srv.server_port}/start", timeout=5)
    finally:
        srv.shutdown()
    assert r.status_code == 302 and hits["internal"] == 0, "تغییر مسیر دنبال شد"


# ───────────────────────── QX-SEC-06
def test_totp_code_is_single_use():
    from app.core import totp_replay

    class FakeRedis:
        def __init__(self):
            self.kv = {}

        async def set(self, k, v, ex=None, nx=False):
            if nx and k in self.kv:
                return None
            self.kv[k] = v
            return True

    fr = FakeRedis()

    async def gr():
        return fr

    async def broken():
        raise ConnectionError("down")

    async def scenario():
        a = await totp_replay.claim("u1", "123456", gr)
        b = await totp_replay.claim("u1", "123456", gr)
        c = await totp_replay.claim("u2", "123456", gr)
        d = await totp_replay.claim("u1", "654321", gr)
        e = await totp_replay.claim("u1", "123456", broken)
        return a, b, c, d, e
    assert asyncio.run(scenario()) == (True, False, True, True, True)
    auth = read("apps/api/app/modules/identity/api/auth.py")
    assert "not await totp_replay.claim(user.id, totp_code)" in auth


# ───────────────────────── QX-SEC-07
def test_storage_rejects_sibling_prefix_paths(tmp_path, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "local_storage_path", str(tmp_path / "storage"), raising=False)
    from app.services.storage_service import LocalStorageBackend
    b = LocalStorageBackend()
    assert b._path("org1/2026/12/a.pdf").is_relative_to((tmp_path / "storage").resolve())
    for evil in ("../storage-evil/x.pdf", "../../etc/passwd", "/etc/passwd"):
        with pytest.raises(ValueError):
            b._path(evil)


# ───────────────────────── QX-DR-01 / 02
def test_restore_is_preview_by_default_and_safe():
    src = read("infra/scripts/backup/restore.sh")
    subprocess.run(["bash", "-n", str(ROOT / "infra/scripts/backup/restore.sh")], check=True)
    gate = src.index('if [ "$CONFIRM" != 1 ]; then')
    for destructive in ("bash backup.sh", "qx_compose stop", "pg_restore -U", "RENAME TO"):
        assert src.index(destructive) > gate, f"«{destructive}» پیش از دروازهٔ تأیید آمده است"
    assert "--single-transaction" in src and "_pre_restore_" in src and "PREVIOUS_SECRET_KEYS" in src
    assert "تقریباً خالی" in src


def test_offsite_copy_hook_and_check():
    bk = read("infra/scripts/backup.sh")
    assert "BACKUP_OFFSITE_CMD" in bk and 'echo "offsite=$OFFSITE"' in bk
    ck = read("infra/scripts/backup/check-backup.sh")
    assert "نسخهٔ بیرون از سرور" in ck


def test_server_status_flags_super_admin_without_2fa():
    s = read("infra/scripts/server-status.sh")
    assert "role='super_admin' and is_active and (totp_secret is null" in s


# ───────────────────────── زنجیرهٔ تأمین و CI/CD
def test_deploy_verifies_ssh_host_key_when_configured():
    d = read(".github/workflows/deploy.yml")
    assert "fingerprint: ${{ secrets.SSH_FINGERPRINT }}" in d


def test_frontend_build_does_not_silently_skip_lockfile():
    df = read("apps/panel/Dockerfile")
    assert "npm ci 2>/dev/null ||" not in df and "npm ci --omit=dev 2>/dev/null ||" not in df


def test_ci_runs_restore_test():
    assert "infra/scripts/backup/tests/test_restore_live.py" in read(".github/workflows/ci.yml")
