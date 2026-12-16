#!/usr/bin/env python3
"""آزمون زندهٔ خطای ۱ گزارش تشخیصی سرور (۲۹ آبان ۱۴۰۵) روی PostgreSQL واقعی — v8.3.4.

  PGHOST=/tmp/pg PGPORT=5433 PGUSER=postgres python3 infra/scripts/db-clean/tests/test_prepared_sql_live.py [ریشهٔ پروژه]

خطای گزارش: «asyncpg … cannot insert multiple commands into a prepared statement» و api مدام ری‌استارت می‌شد.
asyncpg هر دستور را با پروتکل «گسترده» می‌فرستد (Parse/Bind/Execute). PostgreSQL در این پروتکل فقط یک فرمان در
هر رشته می‌پذیرد. psql این را نشان نمی‌دهد، چون خودش رشته را در «;» می‌شکند.
این اسکریپت همان پیام‌های پروتکل را مستقیم با socket می‌فرستد؛ نه psql و نه asyncpg لازم است.
هر رشتهٔ SQL مهاجرت‌ها و کد هر دو سرویس (هسته و بودجه) فرستاده می‌شود. مهاجرت ۰۲۴ (RLS) هم اجرا و همان رشته‌هایی
که در زمان اجرا می‌سازد گرفته می‌شوند. همه داخل تراکنشی است که برگشت داده می‌شود؛ پایگاه‌داده دست نمی‌خورد.
فقط خطای «چند فرمان» شمرده می‌شود. خطاهایی مثل «جدول وجود ندارد» روی پایگاه‌دادهٔ خالی طبیعی است.

با ریشهٔ v8.1 همان خطای سرور بازتولید می‌شود و با این نسخه هیچ رشته‌ای خطا نمی‌دهد.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import importlib.util
import os
import re
import secrets
import socket
import struct
import sys
import types
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[3]
HOST, PORT = os.environ.get("PGHOST", "localhost"), int(os.environ.get("PGPORT", "5432"))
USER, PW, DB = os.environ.get("PGUSER", "postgres"), os.environ.get("PGPASSWORD", ""), os.environ.get("PGDATABASE", "postgres")
MULTI = "cannot insert multiple commands into a prepared statement"


# ── کلاینت کوچک پروتکل ۳ PostgreSQL (فقط آنچه لازم است) ──────────────────────
class PG:
    def __init__(self):
        if HOST.startswith("/"):
            self.s = socket.socket(socket.AF_UNIX)
            self.s.connect(f"{HOST}/.s.PGSQL.{PORT}")
        else:
            self.s = socket.create_connection((HOST, PORT))
        body = struct.pack("!i", 196608) + f"user\0{USER}\0database\0{DB}\0\0".encode()
        self.s.sendall(struct.pack("!i", len(body) + 4) + body)
        self._auth()

    def _read(self):
        hdr = self._exact(5)
        t, n = hdr[:1], struct.unpack("!i", hdr[1:])[0]
        return t, self._exact(n - 4)

    def _exact(self, n):
        b = b""
        while len(b) < n:
            c = self.s.recv(n - len(b))
            if not c:
                raise ConnectionError("اتصال PostgreSQL بسته شد")
            b += c
        return b

    def _msg(self, t: bytes, body: bytes = b""):
        self.s.sendall(t + struct.pack("!i", len(body) + 4) + body)

    def _auth(self):
        nonce = client_first = None
        salted = None
        while True:
            t, b = self._read()
            if t == b"R":
                code = struct.unpack("!i", b[:4])[0]
                if code == 0:
                    continue
                if code == 3:
                    self._msg(b"p", PW.encode() + b"\0")
                elif code == 5:
                    inner = hashlib.md5((PW + USER).encode()).hexdigest()
                    self._msg(b"p", b"md5" + hashlib.md5(inner.encode() + b[4:8]).hexdigest().encode() + b"\0")
                elif code == 10:                     # SASL: SCRAM-SHA-256
                    nonce = base64.b64encode(secrets.token_bytes(18)).decode()
                    client_first = f"n=,r={nonce}"
                    first = ("n,," + client_first).encode()
                    self._msg(b"p", b"SCRAM-SHA-256\0" + struct.pack("!i", len(first)) + first)
                elif code == 11:
                    srv = dict(kv.split("=", 1) for kv in b[4:].decode().split(","))
                    salted = hashlib.pbkdf2_hmac("sha256", PW.encode(), base64.b64decode(srv["s"]), int(srv["i"]))
                    without = f"c=biws,r={srv['r']}"
                    auth_msg = f"{client_first},{b[4:].decode()},{without}".encode()
                    ck = hmac.new(salted, b"Client Key", hashlib.sha256).digest()
                    sig = hmac.new(hashlib.sha256(ck).digest(), auth_msg, hashlib.sha256).digest()
                    proof = base64.b64encode(bytes(a ^ c for a, c in zip(ck, sig))).decode()
                    self._msg(b"p", f"{without},p={proof}".encode())
                elif code == 12:
                    continue
                else:
                    raise SystemExit(f"روش احراز هویت پشتیبانی نمی‌شود: {code}")
            elif t == b"E":
                raise SystemExit("ورود به PostgreSQL ناموفق: " + self._err(b).get("M", ""))
            elif t == b"Z":
                return

    @staticmethod
    def _err(b: bytes) -> dict:
        out = {}
        for f in b.split(b"\0"):
            if f:
                out[chr(f[0])] = f[1:].decode(errors="replace")
        return out

    def _until_ready(self) -> list[dict]:
        errs = []
        while True:
            t, b = self._read()
            if t == b"E":
                errs.append(self._err(b))
            if t == b"Z":
                return errs

    def simple(self, sql: str) -> list[dict]:
        self._msg(b"Q", sql.encode() + b"\0")
        return self._until_ready()

    def extended(self, sql: str) -> list[dict]:
        """همان کار asyncpg: Parse (کل رشته) → Bind → Execute → Sync."""
        self._msg(b"P", b"\0" + sql.encode() + b"\0" + struct.pack("!h", 0))
        self._msg(b"B", b"\0\0" + struct.pack("!hhh", 0, 0, 0))
        self._msg(b"E", b"\0" + struct.pack("!i", 0))
        self._msg(b"S")
        return self._until_ready()


# ── رشته‌های SQL پروژه ──────────────────────────────────────────────────────
def load_static_extractor():
    # test_v82_deploy در سطح ماژول از pytest.mark.parametrize استفاده می‌کند؛ پایتونِ اجراکنندهٔ CI بی pytest است
    try:
        import pytest  # noqa: F401
    except ImportError:
        stub = types.ModuleType("pytest")
        stub.mark = types.SimpleNamespace(parametrize=lambda *a, **k: (lambda f: f))  # type: ignore[attr-defined]
        stub.skip = stub.raises = lambda *a, **k: None  # type: ignore[attr-defined]
        sys.modules["pytest"] = stub
    spec = importlib.util.spec_from_file_location(
        "v82", Path(__file__).resolve().parents[3] / "backend/tests_predeploy/test_v82_deploy.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules["v82"] = m                 # dataclass ماژول را در sys.modules می‌خواهد
    spec.loader.exec_module(m)  # type: ignore[union-attr]
    return m


def runtime_024(root: Path) -> list[tuple[str, str]]:
    """مهاجرت ۰۲۴ را با op ساختگی اجرا می‌کند و رشته‌های واقعیِ زمان اجرا را برمی‌گرداند."""
    path = root / "backend/alembic/versions/024_plus_row_level_security.py"
    sqls: list[str] = []
    alembic = types.ModuleType("alembic")
    bind = types.SimpleNamespace(exec_driver_sql=lambda q: types.SimpleNamespace(scalar=lambda: "x"))
    alembic.op = types.SimpleNamespace(execute=lambda s: sqls.append(str(s)), get_bind=lambda: bind)  # type: ignore[attr-defined]
    sys.modules["alembic"] = alembic
    spec = importlib.util.spec_from_file_location(f"m024_{abs(hash(str(root)))}", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)  # type: ignore[union-attr]
    m.upgrade()
    return [(f"{path.relative_to(root)} (اجرا)", s) for s in sqls]


def static_literals(root: Path, v82) -> list[tuple[str, str]]:
    out = []
    for sub in ("backend/alembic", "backend/app", "services/budget/alembic", "services/budget/budget_svc"):
        base = root / sub
        if base.exists():
            for f in sorted(base.rglob("*.py")):
                for line, s in v82._sql_literals(f):
                    out.append((f"{f.relative_to(root)}:{line}", s))
    return out


def main() -> int:
    v82 = load_static_extractor()
    items = runtime_024(root=ROOT) + static_literals(ROOT, v82)
    pg = PG()
    multi, other = [], 0
    masked = 0
    for where, sql in items:
        sent = re.sub(r"(?<![:\w]):([A-Za-z_]\w*)", "NULL", sql)   # پارامترهای sa.text(":name") مثل مقدار
        pg.simple("BEGIN")
        errs = pg.extended(sent)
        pg.simple("ROLLBACK")
        if any(MULTI in e.get("M", "") for e in errs):
            multi.append(where)
        elif any(e.get("C") == "42601" for e in errs):
            # خطای نحو پیش از شمردن فرمان‌ها رخ می‌دهد (مثلاً تکه‌رشتهٔ «SET NULL» برای ondelete یا جای خالیِ f-string)؛
            # برای این‌ها شمارندهٔ ایستای آزمون v8.2 داور است
            masked += 1
            if len(v82.split_sql(sql)) > 1:
                multi.append(where + " (شمارندهٔ ایستا)")
        elif errs:
            other += 1
    print(f"ریشه: {ROOT}")
    print(f"{len(items)} رشتهٔ SQL با پروتکل prepared (مثل asyncpg) فرستاده شد — "
          f"خطای «چند فرمان در یک دستور»: {len(multi)} · خطاهای دیگرِ پایگاه‌دادهٔ خالی (طبیعی): {other} · "
          f"تکه‌رشتهٔ غیر-دستور که با شمارندهٔ ایستا سنجیده شد: {masked}")
    for w in multi:
        print(f"  ✗ {w}: {MULTI}")
    print("✓ همه درست" if not multi else f"✗ {len(multi)} رشته همان خطای سرور را می‌دهد")
    return 1 if multi else 0


if __name__ == "__main__":
    sys.exit(main())
