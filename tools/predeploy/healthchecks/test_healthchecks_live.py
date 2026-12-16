"""آزمون زندهٔ healthcheck های beat و caddy در infra/compose/docker-compose.prod.yml (v8.3.7، گزارش سرور ۲).

فرمانِ healthcheck همان‌طور که در compose نوشته شده اجرا می‌شود:
  beat : روی redis-server واقعی (پورت موقت) و فایل زمان‌بندیِ تازه/کهنه/نبود
  caddy: روی یک سرور HTTP محلی که نقش API مدیریتی Caddy را بازی می‌کند
اگر کتابخانهٔ redis پایتون نصب نباشد، یک جانشینِ کوچک که PING واقعی RESP می‌فرستد به کار می‌رود.
اجرا: python3 tools/predeploy/healthchecks/test_healthchecks_live.py
"""
from __future__ import annotations

import http.server
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
fails: list[str] = []

STUB = '''
import socket
from urllib.parse import urlparse
class Redis:
    def __init__(self, host, port, timeout, password=None): self.a=(host, port); self.t=timeout; self.pw=password
    @classmethod
    def from_url(cls, url, socket_timeout=None):
        u = urlparse(url); return cls(u.hostname, u.port or 6379, socket_timeout, u.password)
    def ping(self):
        s = socket.create_connection(self.a, timeout=self.t)
        if self.pw:
            pw = self.pw.encode(); s.sendall(b"*2\\r\\n$4\\r\\nAUTH\\r\\n$%d\\r\\n%s\\r\\n" % (len(pw), pw))
            if not s.recv(64).startswith(b"+OK"): raise ConnectionError("auth")
        s.sendall(b"*1\\r\\n$4\\r\\nPING\\r\\n")
        r = s.recv(64); s.close()
        if not r.startswith(b"+PONG"): raise ConnectionError(r)
        return True
'''


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("  ✓ " if ok else "  ✗ ") + name)
    if not ok:
        fails.append(name)
        if detail:
            print("    " + detail[-600:].replace("\n", "\n    "))


def free_port() -> int:
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def compose() -> dict:
    return yaml.safe_load((ROOT / "infra/compose/docker-compose.prod.yml").read_text(encoding="utf-8"))


def hc(service: str) -> list[str]:
    t = compose()["services"][service]["healthcheck"]["test"]
    assert t[0] in ("CMD", "CMD-SHELL"), t
    return t[1:] if t[0] == "CMD" else ["sh", "-c", t[1]]


def env_value(v: str, password: str) -> str:
    """${REDIS_PASSWORD:?…} در compose ← رمز آزمون (همان جایگزینی docker compose)"""
    import re
    return re.sub(r"\$\{REDIS_PASSWORD(:[?-][^}]*)?\}", password, v)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="qx-hc-"))
    print("▶ beat")
    cmd = hc("beat")
    code = cmd[2].replace("/tmp/celerybeat-schedule", str(tmp / "celerybeat-schedule"))
    env = dict(os.environ)
    try:
        import redis  # noqa: F401
    except ImportError:
        (tmp / "stub").mkdir(); (tmp / "stub/redis.py").write_text(STUB, encoding="utf-8")
        env["PYTHONPATH"] = str(tmp / "stub")
    port = free_port()
    svc = compose()["services"]
    redis_cmd = [str(c) for c in svc["redis"]["command"]]
    has_pw = "--requirepass" in redis_cmd           # v8.3.9؛ روی نسخه‌های پیشین (چک‌لیست پسرفت) بی‌رمز
    PW = "hcTestPass0123456789abcdef"
    extra = ["--requirepass", PW] if has_pw else []
    srv = subprocess.Popen(["redis-server", "--port", str(port), "--save", "", "--appendonly", "no", *extra],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close(); break
        except OSError:
            time.sleep(0.1)
    url = env_value(str(svc["beat"]["environment"]["REDIS_URL"]), PW).replace("@redis:6379", f"@127.0.0.1:{port}")
    env["REDIS_URL"] = url.replace("redis://redis:6379", f"redis://127.0.0.1:{port}")
    if has_pw:
        print("▶ redis (با رمز، v8.3.9)")
        check("REDIS_URL همهٔ سرویس‌ها رمز دارد",
              all("${REDIS_PASSWORD" in str(svc[s]["environment"]["REDIS_URL"]) for s in ("api", "worker", "beat", "budget")))
        rc = hc("redis")
        renv = dict(os.environ, REDISCLI_AUTH=env_value(str(svc["redis"]["environment"]["REDISCLI_AUTH"]), PW))
        local = [c.replace("redis-cli ping", f"redis-cli -p {port} ping") for c in rc]
        r = subprocess.run(local, env=renv, capture_output=True, text=True, timeout=20)
        check("healthcheck redis با رمز درست ← سالم", r.returncode == 0, r.stdout + r.stderr)
        r = subprocess.run(local, env={k: v for k, v in renv.items() if k != "REDISCLI_AUTH"}, capture_output=True, text=True, timeout=20)
        check("healthcheck redis بی‌رمز (NOAUTH) ← ناسالم (redis-cli خودش کد ۰ می‌دهد)", r.returncode != 0, r.stdout)
        r = subprocess.run(["redis-cli", "-p", str(port), "get", "x"], capture_output=True, text=True, timeout=20)
        check("بی‌رمز هیچ فرمانی پذیرفته نمی‌شود", "NOAUTH" in r.stdout + r.stderr, r.stdout)
        print("▶ beat")

    def run_beat() -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=30)

    try:
        r = run_beat()
        check("بدون فایل زمان‌بندی ← ناسالم", r.returncode != 0)
        f = tmp / "celerybeat-schedule"; f.write_bytes(b"x")
        r = run_beat()
        check("Redis در دسترس و فایل تازه ← سالم", r.returncode == 0, r.stderr)
        old = time.time() - 2 * 3600; os.utime(f, (old, old))
        r = run_beat()
        check("فایل زمان‌بندی ۲ ساعت به‌روز نشده (beat گیر کرده) ← ناسالم", r.returncode != 0)
        (tmp / "celerybeat-schedule.db").write_bytes(b"x")   # پسوند پایگاه dbm بسته به نسخهٔ پایتون
        r = run_beat()
        check("فایل با پسوند (.db) هم شناخته می‌شود", r.returncode == 0, r.stderr)
    finally:
        srv.terminate(); srv.wait(10)
    r = run_beat()
    check("Redis در دسترس نیست ← ناسالم", r.returncode != 0)

    print("▶ caddy")
    cmd = hc("caddy")
    check("فرمان: wget روی API مدیریتی داخلِ کانتینر (localhost:2019)", cmd[0] == "wget" and "localhost:2019" in cmd[-1], str(cmd))
    p2 = free_port()
    url = cmd[-1].replace("localhost:2019", f"127.0.0.1:{p2}")

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_response(200 if self.path == "/config/" else 404); self.end_headers(); self.wfile.write(b"{}")

        def log_message(self, *a):
            pass

    hs = http.server.HTTPServer(("127.0.0.1", p2), H)
    th = threading.Thread(target=hs.serve_forever, daemon=True); th.start()
    r = subprocess.run(cmd[:-1] + [url], capture_output=True, timeout=20)
    check("Caddy پاسخ می‌دهد ← سالم", r.returncode == 0, r.stderr.decode())
    hs.shutdown(); hs.server_close()
    r = subprocess.run(cmd[:-1] + [url], capture_output=True, timeout=20)
    check("Caddy از کار افتاده ← ناسالم", r.returncode != 0)

    shutil.rmtree(tmp, ignore_errors=True)
    print()
    print("✓ همه درست" if not fails else f"✗ {len(fails)} مورد رد شد")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
