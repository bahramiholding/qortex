"""اتصال گوگل‌درایو (OAuth سمت سرور) — کد واقعی app/modules/backup/services/gdrive_oauth.py در برابر شبیه‌ساز محلی گوگل
که PKCE، دامنهٔ دسترسی، تبادل code، تازه‌سازی، about، پوشه، بارگذاری multipart و لغو را اجرا می‌کند."""
from __future__ import annotations

import base64
import hashlib
import json
import threading
import time
import urllib.parse
from email.parser import BytesParser
from email.policy import default as email_policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import pytest

from app.core.config import settings
from app.services import gdrive_oauth as g

CID, CSECRET = "cid-123.apps.googleusercontent.com", "GOCSPX-test-secret"


class FakeGoogle(BaseHTTPRequestHandler):
    codes: ClassVar[dict[str, dict]] = {}          # code → {challenge, scope}
    files: ClassVar[dict[str, dict]] = {}
    uploads: ClassVar[list[dict]] = []
    revoked: ClassVar[set[str]] = set()
    country_block = False

    def log_message(self, *a):
        pass

    def _send(self, status, obj):
        raw = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _body(self) -> bytes:
        return self.rfile.read(int(self.headers.get("Content-Length") or 0))

    def _authed(self) -> bool:
        return self.headers.get("Authorization", "") == "Bearer ya29.access"

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if not self._authed():
            return self._send(401, {"error": {"message": "unauthenticated"}})
        if u.path == "/drive/v3/about":
            return self._send(200, {"user": {"emailAddress": "backup.owner@example.com"}})
        if u.path.startswith("/drive/v3/files/"):
            f = FakeGoogle.files.get(u.path.rsplit("/", 1)[1])
            return self._send(200, {"id": f["id"], "trashed": f.get("trashed", False)}) if f else self._send(404, {"error": {"message": "nf"}})
        self._send(404, {})

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        raw = self._body()
        if u.path == "/token":
            f = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode()).items()}
            if FakeGoogle.country_block:
                return self._send(403, {"error": "access_denied", "error_description": "Not available in your country"})
            if (f.get("client_id"), f.get("client_secret")) != (CID, CSECRET):
                return self._send(401, {"error": "invalid_client"})
            if f["grant_type"] == "authorization_code":
                c = FakeGoogle.codes.pop(f.get("code", ""), None)
                if c is None:
                    return self._send(400, {"error": "invalid_grant"})
                ch = base64.urlsafe_b64encode(hashlib.sha256(f.get("code_verifier", "").encode()).digest()).rstrip(b"=").decode()
                if ch != c["challenge"]:
                    return self._send(400, {"error": "invalid_grant", "error_description": "code_verifier"})
                tok = {"access_token": "ya29.access", "expires_in": 3599, "token_type": "Bearer", "scope": c["scope"]}
                if not c.get("no_refresh"):
                    tok["refresh_token"] = "1//refresh-xyz"
                if c.get("testing"):                  # برنامهٔ OAuth در وضعیت «Testing»: توکن ۷ روزه
                    tok["refresh_token_expires_in"] = 604799
                return self._send(200, tok)
            if f["grant_type"] == "refresh_token":
                if f["refresh_token"] in FakeGoogle.revoked:
                    return self._send(400, {"error": "invalid_grant", "error_description": "Token has been expired or revoked."})
                return self._send(200, {"access_token": "ya29.access", "expires_in": 3599})
        if u.path == "/revoke":
            FakeGoogle.revoked.add(urllib.parse.parse_qs(raw.decode())["token"][0])
            return self._send(200, {})
        if not self._authed():
            return self._send(401, {"error": {"message": "unauthenticated"}})
        if u.path == "/drive/v3/files":
            body = json.loads(raw)
            fid = f"fld{len(FakeGoogle.files) + 1}"
            FakeGoogle.files[fid] = {"id": fid, **body}
            return self._send(200, {"id": fid})
        if u.path == "/upload/drive/v3/files":
            assert urllib.parse.parse_qs(u.query)["uploadType"] == ["multipart"]
            msg = BytesParser(policy=email_policy).parsebytes(
                b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + raw)
            parts = [p for p in msg.iter_parts()]
            meta = json.loads(parts[0].get_content())
            FakeGoogle.uploads.append({"meta": meta, "content": parts[1].get_payload(decode=True)})
            return self._send(200, {"id": f"file{len(FakeGoogle.uploads)}"})
        self._send(404, {})


@pytest.fixture(scope="module")
def google():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeGoogle)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture(autouse=True)
def env(monkeypatch, google):
    for k, v in {"google_oauth_client_id": CID, "google_oauth_client_secret": CSECRET,
                 "google_oauth_redirect_uri": "", "frontend_url": "https://qortex.example.ir", "secret_key": "s" * 64}.items():
        monkeypatch.setattr(settings, k, v, raising=False)
    monkeypatch.setattr(g, "TOKEN_URL", f"{google}/token")
    monkeypatch.setattr(g, "REVOKE_URL", f"{google}/revoke")
    monkeypatch.setattr(g, "DRIVE_API", f"{google}/drive/v3")
    monkeypatch.setattr(g, "UPLOAD_API", f"{google}/upload/drive/v3")
    FakeGoogle.files.clear(); FakeGoogle.uploads.clear(); FakeGoogle.revoked.clear(); FakeGoogle.codes.clear()
    FakeGoogle.country_block = False


def _authorize(url: str, **extra) -> str:
    """کاری که مرورگر و گوگل می‌کنند: کاربر رضایت می‌دهد و code با همان challenge صادر می‌شود."""
    q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(url).query).items()}
    code = f"4/code-{len(FakeGoogle.codes)}"
    FakeGoogle.codes[code] = {"challenge": q["code_challenge"], "scope": q["scope"], **extra}
    return code


def test_auth_url_requests_offline_drive_file_with_pkce():
    _v, ch = g.pkce_pair()
    url = g.auth_url(g.sign_state("org", "usr", "n1"), ch)
    q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(url).query).items()}
    assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert q["scope"] == g.SCOPE and q["access_type"] == "offline" and q["prompt"] == "consent"
    assert q["code_challenge_method"] == "S256" and q["code_challenge"] == ch and q["client_id"] == CID
    assert q["redirect_uri"] == "https://qortex.example.ir/api/v1/backup/google-drive/callback"
    assert "drive " not in q["scope"] and q["scope"].endswith("drive.file"), "فقط فایل‌های خود برنامه، نه کل درایو"


def test_state_is_signed_bound_and_expires():
    s = g.sign_state("org-1", "user-1", "nonce-1")
    assert g.read_state(s) == {"org_id": "org-1", "user_id": "user-1", "nonce": "nonce-1"}
    _payload, sig = s.split(".")
    forged = base64.urlsafe_b64encode(json.dumps({"o": "victim-org", "u": "user-1", "n": "x", "e": int(time.time()) + 600}).encode()).rstrip(b"=").decode()
    with pytest.raises(g.GDriveError):
        g.read_state(f"{forged}.{sig}")
    with pytest.raises(g.GDriveError):
        g.read_state(g.sign_state("o", "u", "n", now=time.time() - 3600))
    with pytest.raises(g.GDriveError):
        g.read_state("garbage")


def test_full_connect_upload_disconnect_flow():
    verifier, ch = g.pkce_pair()
    code = _authorize(g.auth_url(g.sign_state("o", "u", "n"), ch))
    tok = g.exchange_code(code, verifier)
    assert tok["refresh_token"] == "1//refresh-xyz"
    assert g.account_email(tok["access_token"]) == "backup.owner@example.com"
    folder = g.ensure_folder(tok["access_token"], "Qortex Backups — سازمان آزمون")
    assert FakeGoogle.files[folder]["mimeType"] == g.FOLDER_MIME
    assert g.ensure_folder(tok["access_token"], "x", folder) == folder, "پوشهٔ موجود دوباره ساخته نشود"
    FakeGoogle.files[folder]["trashed"] = True
    assert g.ensure_folder(tok["access_token"], "x", folder) != folder, "پوشهٔ سطل‌زباله‌رفته جایگزین شود"

    at = g.access_token(tok["refresh_token"])
    fid = g.upload(at, folder, "org-backup.json", json.dumps({"تست": 1}, ensure_ascii=False).encode())
    up = FakeGoogle.uploads[-1]
    assert fid == "file1" and up["meta"] == {"name": "org-backup.json", "mimeType": "application/json", "parents": [folder]}
    assert json.loads(up["content"]) == {"تست": 1}

    assert g.revoke(tok["refresh_token"])
    with pytest.raises(g.GDriveError) as e:
        g.access_token(tok["refresh_token"])
    assert "دوباره وصل" in str(e.value)


def test_wrong_verifier_and_replayed_code_rejected():
    verifier, ch = g.pkce_pair()
    code = _authorize(g.auth_url("st", ch))
    with pytest.raises(g.GDriveError):
        g.exchange_code(code, "attacker-verifier")
    with pytest.raises(g.GDriveError):
        g.exchange_code(code, verifier)      # code یک‌بارمصرف است


def test_missing_refresh_token_or_scope_explained():
    verifier, ch = g.pkce_pair()
    with pytest.raises(g.GDriveError) as e:
        g.exchange_code(_authorize(g.auth_url("st", ch), no_refresh=True), verifier)
    assert "refresh token" in str(e.value)
    verifier, ch = g.pkce_pair()
    code = _authorize(g.auth_url("st", ch))
    FakeGoogle.codes[code]["scope"] = "openid email"
    with pytest.raises(g.GDriveError) as e:
        g.exchange_code(code, verifier)
    assert "دسترسی" in str(e.value)


def test_country_block_hint():
    FakeGoogle.country_block = True
    with pytest.raises(g.GDriveError) as e:
        g.access_token("1//x")
    assert "پشتیبانی" in str(e.value) and "HTTPS_PROXY" not in str(e.value), "پیام کاربر بدون جزئیات فنی"


def test_not_configured_and_custom_redirect(monkeypatch):
    monkeypatch.setattr(settings, "google_oauth_client_secret", "", raising=False)
    assert not g.configured()
    monkeypatch.setattr(settings, "google_oauth_redirect_uri", "https://x.ir/cb", raising=False)
    assert g.redirect_uri() == "https://x.ir/cb"


def test_router_keeps_callback_outside_license_gate():
    src = g.__file__.replace("modules/backup/services/gdrive_oauth.py", "modules/backup/api/backup.py")
    text = Path(src).read_text(encoding="utf-8")
    assert 'public_router = APIRouter(prefix="/backup"' in text and "@public_router.get(\"/google-drive/callback\"" in text
    assert "google_drive_refresh_token" not in text.split("def set_org_backup_config")[1].split("def get_org_backup_config")[0] \
        .replace("google_drive_refresh_token_encrypted", ""), "توکن از مرورگر پذیرفته نشود"
    main = Path(src.replace("modules/backup/api/backup.py", "kernel/modules.py")).read_text(encoding="utf-8")   # module registry (phase 2)
    assert "backup.public_router" in main


# ── دور پنجم: state خراب هرگز 500 ندهد؛ حالت Testing گوگل شناخته و اعلام شود ──────────────
@pytest.mark.parametrize("bad", [
    "abc.امضای‌فارسی",                       # امضای غیر ASCII → پیش‌تر TypeError در compare_digest
    "پیلود.sig",                              # پیلود غیر ASCII
    "abc.\u0000\u00ff",
    ".", "..", "a.b.c", "", "x" * 3000 + ".y",
    "!!!notb64.AAAA",
])
def test_read_state_never_raises_anything_but_gdrive_error(bad):
    with pytest.raises(g.GDriveError):
        g.read_state(bad)


def test_read_state_valid_signature_over_garbage_payload():
    """امضای درست روی محتوای خراب (base64 بد، JSON بد، کلید ناقص) هم فقط GDriveError بدهد."""
    for payload in ("!!!", g._b64(b"not json"), g._b64(b'{"o":"x"}'), g._b64(b"[1,2]"), g._b64("سلام".encode())):
        with pytest.raises(g.GDriveError):
            g.read_state(f"{payload}.{g._sig(payload)}")


def test_callback_route_catches_everything_from_read_state():
    text = Path(g.__file__.replace("modules/backup/services/gdrive_oauth.py", "modules/backup/api/backup.py")).read_text(encoding="utf-8")
    cb = text.split("async def gdrive_callback")[1].split("from app.core.redis import get_redis")[0]
    assert "except Exception" in cb, "callback باید هر استثنای read_state را به پیام خطا تبدیل کند، نه 500"


def test_testing_mode_token_expiry_detected():
    verifier, ch = g.pkce_pair()
    tok = g.exchange_code(_authorize(g.auth_url("st", ch), testing=True), verifier)
    assert g.refresh_expiry_seconds(tok) == 604799
    verifier, ch = g.pkce_pair()
    tok = g.exchange_code(_authorize(g.auth_url("st", ch)), verifier)
    assert g.refresh_expiry_seconds(tok) is None
    assert g.refresh_expiry_seconds({"refresh_token_expires_in": "x"}) is None


def test_invalid_grant_is_revoked_error_with_publish_hint():
    FakeGoogle.revoked.add("1//dead")
    with pytest.raises(g.GDriveRevoked) as e:
        g.access_token("1//dead")
    assert isinstance(e.value, g.GDriveError)
    assert "دوباره وصل" in str(e.value)
    assert not any(t in str(e.value) for t in ("Testing", "Console", "Publish", ".env")), "پیام کاربر بدون جزئیات فنی"


def test_backup_marks_reconnect_needed_when_token_revoked(tmp_path, monkeypatch):
    """پشتیبان با توکن باطل: نسخهٔ محلی می‌ماند، اتصال پاک می‌شود، مقصد «محلی» و خطا برای صفحه ثبت می‌شود."""
    import asyncio
    from types import SimpleNamespace

    from app.services import gdrive_push as bs

    FakeGoogle.revoked.add("1//dead")
    monkeypatch.setattr("app.core.crypto.decrypt_sensitive_data", lambda c: "1//dead")
    f = tmp_path / "b.json"
    f.write_text("{}", encoding="utf-8")
    job = SimpleNamespace(google_drive_file_id=None, error_message=None)
    cfg = SimpleNamespace(google_drive_refresh_token_encrypted="enc", google_drive_folder_id=None,
                          google_drive_token_expires_at="t", google_drive_last_error=None, destination="both")
    asyncio.run(bs.push_to_google_drive(job, cfg, f, "b.json"))
    assert cfg.google_drive_refresh_token_encrypted is None and cfg.destination == "local"
    assert cfg.google_drive_last_error and "دوباره وصل" in cfg.google_drive_last_error
    assert job.google_drive_file_id is None and "نسخهٔ محلی سالم" in job.error_message

    # خطای گذرا (شبکه) اتصال را پاک نمی‌کند
    monkeypatch.setattr("app.core.crypto.decrypt_sensitive_data", lambda c: "1//ok")
    monkeypatch.setattr(g, "UPLOAD_API", "http://127.0.0.1:9/nowhere")
    cfg2 = SimpleNamespace(google_drive_refresh_token_encrypted="enc", google_drive_folder_id=None,
                           google_drive_token_expires_at=None, google_drive_last_error=None, destination="both")
    job2 = SimpleNamespace(google_drive_file_id=None, error_message=None)
    asyncio.run(bs.push_to_google_drive(job2, cfg2, f, "b.json"))
    assert cfg2.google_drive_refresh_token_encrypted == "enc" and cfg2.destination == "both"
    assert cfg2.google_drive_last_error

    # موفق: خطای قبلی پاک می‌شود
    monkeypatch.setattr(g, "UPLOAD_API", g.DRIVE_API.replace("/drive/v3", "/upload/drive/v3"))
    asyncio.run(bs.push_to_google_drive(job2, cfg2, f, "b.json"))
    assert job2.google_drive_file_id and cfg2.google_drive_last_error is None
