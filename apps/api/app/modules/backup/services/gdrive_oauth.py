"""اتصال گوگل‌درایو برای پشتیبان سازمان — جریان OAuth 2.0 سمت سرور (Authorization Code + PKCE).

پیش از این، مقصد «گوگل‌درایو» refresh token را از خودِ مرورگر می‌خواست (OrgBackupConfigIn) که هیچ
راه درستی برای به‌دست‌آوردنش در فرانت نبود؛ پس عملاً وصل نمی‌شد. حالا:

  ۱) GET  /backup/org/{org}/google-drive/connect   (مدیر سازمان) → نشانی رضایت گوگل
     state امضاشده (HMAC با SECRET_KEY) + nonce یک‌بارمصرف در Redis + PKCE (S256)
  ۲) گوگل مرورگر را به GET /backup/google-drive/callback?code&state برمی‌گرداند
     → تبادل code با refresh token، ساخت پوشهٔ «Qortex Backups»، ذخیرهٔ رمزنگاری‌شدهٔ توکن،
       لاگ ممیزی، و هدایت به /app/backup?gdrive=connected
  ۳) هر پشتیبان پس از ذخیرهٔ محلی، در همان پوشه بارگذاری می‌شود (نسخهٔ محلی همیشه می‌ماند)
  ۴) POST /backup/org/{org}/google-drive/disconnect → لغو توکن نزد گوگل و پاک‌کردن آن

دسترسی فقط «drive.file» است: برنامه فقط فایل‌ها و پوشه‌ای را می‌بیند که خودش ساخته، نه کل درایو.

همهٔ تماس‌ها با requests و در thread (asyncio.to_thread) تا با یک سرور جعلیِ محلی آزموده شوند.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any
from urllib.parse import urlencode

import requests

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
DRIVE_API = "https://www.googleapis.com/drive/v3"
UPLOAD_API = "https://www.googleapis.com/upload/drive/v3"
SCOPE = "https://www.googleapis.com/auth/drive.file"
STATE_TTL = 600
FOLDER_MIME = "application/vnd.google-apps.folder"
TIMEOUT = 30


class GDriveError(RuntimeError):
    """خطای قابل نمایش به مدیر (فارسی)."""


class GDriveRevoked(GDriveError):
    """refresh token دیگر معتبر نیست (invalid_grant): کاربر دسترسی را برداشته، رمز حساب گوگل عوض شده،
    یا — شایع‌ترین حالت — برنامه در Google Cloud در وضعیت «Testing» است و گوگل توکن را پس از ۷ روز باطل
    می‌کند. اتصال باید پاک و دوباره برقرار شود؛ تلاش دوباره بی‌فایده است."""


# راهنمای مدیر سرور (انتشار برنامهٔ OAuth) در apps/api/.env.example است؛ پیام کاربر کوتاه و بدون جزئیات فنی.
TESTING_HINT = "اگر این تکرار شد، با پشتیبانی تماس بگیرید."


def _settings():
    from app.core.config import settings
    return settings


def configured() -> bool:
    s = _settings()
    return bool(getattr(s, "google_oauth_client_id", "") and getattr(s, "google_oauth_client_secret", ""))


def redirect_uri() -> str:
    s = _settings()
    explicit = (getattr(s, "google_oauth_redirect_uri", "") or "").strip()
    if explicit:
        return explicit
    return f"{str(s.frontend_url).rstrip('/')}/api/v1/backup/google-drive/callback"


# ── state امضاشده ──────────────────────────────────────────────
def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _sig(payload: str, legacy: bool = False) -> str:
    # v8.3.9 (QX-SEC-11): کلید جدای state؛ legacy فقط برای اتصال‌هایی که پیش از به‌روزرسانی آغاز شده‌اند (۱۰ دقیقه)
    from app.core.subkeys import derive
    secret = _settings().secret_key
    key = secret.encode("utf-8") if legacy else derive(secret, "gdrive-state")
    return _b64(hmac.new(key, b"gdrive-state:" + payload.encode(), hashlib.sha256).digest())


def sign_state(org_id: str, user_id: str, nonce: str, now: float | None = None) -> str:
    payload = _b64(json.dumps({"o": org_id, "u": user_id, "n": nonce,
                               "e": int((now or time.time()) + STATE_TTL)}, separators=(",", ":")).encode())
    return f"{payload}.{_sig(payload)}"


def read_state(state: str, now: float | None = None) -> dict[str, str]:
    """state را می‌خواند یا GDriveError می‌دهد — هرگز استثنای دیگری (پیش‌تر امضای غیر ASCII در
    hmac.compare_digest خطای TypeError و در نتیجه 500 می‌داد؛ base64/JSON خراب هم ValueError/KeyError)."""
    bad = GDriveError("پاسخ گوگل نامعتبر است (state).")
    if not isinstance(state, str) or "." not in state or len(state) > 2048:
        raise bad
    payload, sig = state.split(".", 1)
    try:
        payload_b = payload.encode("ascii")
        sig_b = sig.encode("ascii")
    except UnicodeEncodeError:
        raise bad from None
    if not (hmac.compare_digest(sig_b, _sig(payload).encode("ascii"))
            or hmac.compare_digest(sig_b, _sig(payload, legacy=True).encode("ascii"))):
        raise GDriveError("پاسخ گوگل دستکاری شده است (امضای state نمی‌خواند).")
    try:
        data = json.loads(_unb64(payload_b.decode("ascii")))
        exp = int(data.get("e", 0))
        out = {"org_id": str(data["o"]), "user_id": str(data["u"]), "nonce": str(data["n"])}
    except (ValueError, TypeError, KeyError, AttributeError):   # binascii.Error و JSONDecodeError زیرشاخهٔ ValueError‌اند
        raise bad from None
    if exp < (now or time.time()):
        raise GDriveError("مهلت اتصال تمام شد؛ دوباره «اتصال گوگل‌درایو» را بزنید.")
    return out


def refresh_expiry_seconds(tok: dict[str, Any]) -> int | None:
    """گوگل برای refresh tokenِ زمان‌دار (برنامهٔ در حالت Testing) فیلد refresh_token_expires_in را می‌فرستد.
    None یعنی توکن تاریخ انقضا ندارد (برنامه منتشر شده)."""
    try:
        v = int(tok.get("refresh_token_expires_in") or 0)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def pkce_pair() -> tuple[str, str]:
    verifier = _b64(secrets.token_bytes(48))
    challenge = _b64(hashlib.sha256(verifier.encode()).digest())
    return verifier, challenge


def auth_url(state: str, code_challenge: str, login_hint: str | None = None) -> str:
    q = {
        "client_id": _settings().google_oauth_client_id,
        "redirect_uri": redirect_uri(),
        "response_type": "code",
        "scope": SCOPE,
        "access_type": "offline",          # refresh token برای پشتیبان خودکار
        "prompt": "consent",               # بدون آن، اتصال دوم refresh token نمی‌دهد
        "include_granted_scopes": "true",
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    if login_hint:
        q["login_hint"] = login_hint
    return f"{AUTH_URL}?{urlencode(q)}"


# ── تماس‌ها (همگام؛ از مسیرها با asyncio.to_thread) ─────────────
def _json(resp: requests.Response) -> dict[str, Any]:
    try:
        return resp.json()
    except ValueError:
        return {"_raw": resp.text[:300]}


def _google_error(resp: requests.Response, what: str) -> GDriveError:
    body = _json(resp)
    err = body.get("error")
    desc = body.get("error_description") or (err.get("message") if isinstance(err, dict) else "") or ""
    if resp.status_code == 403 and "country" in str(desc).lower():
        import logging
        logging.getLogger(__name__).error("Google rejected the request by server location — outbound HTTPS_PROXY is required")
        desc = "گوگل درخواست این سرور را نمی‌پذیرد؛ با پشتیبانی تماس بگیرید."
    return GDriveError(f"{what} ناموفق بود (HTTP {resp.status_code}{': ' + str(desc)[:200] if desc else ''}).")


def exchange_code(code: str, verifier: str) -> dict[str, Any]:
    s = _settings()
    r = requests.post(TOKEN_URL, data={
        "code": code, "client_id": s.google_oauth_client_id, "client_secret": s.google_oauth_client_secret,
        "redirect_uri": redirect_uri(), "grant_type": "authorization_code", "code_verifier": verifier,
    }, timeout=TIMEOUT)
    if r.status_code != 200:
        raise _google_error(r, "دریافت توکن از گوگل")
    tok = _json(r)
    if not tok.get("refresh_token"):
        raise GDriveError("گوگل refresh token نداد. در myaccount.google.com/permissions دسترسیِ «Qortex» را بردارید و دوباره وصل کنید.")
    granted = set(str(tok.get("scope", "")).split())
    if SCOPE not in granted:
        raise GDriveError("دسترسی «ساخت و مدیریت فایل‌های همین برنامه در درایو» داده نشد؛ دوباره وصل شوید و آن را تیک بزنید.")
    return tok


def access_token(refresh_token: str) -> str:
    s = _settings()
    r = requests.post(TOKEN_URL, data={
        "client_id": s.google_oauth_client_id, "client_secret": s.google_oauth_client_secret,
        "refresh_token": refresh_token, "grant_type": "refresh_token",
    }, timeout=TIMEOUT)
    if r.status_code != 200:
        if _json(r).get("error") == "invalid_grant":
            raise GDriveRevoked("اتصال گوگل‌درایو منقضی یا باطل شده است؛ دوباره وصل کنید. " + TESTING_HINT)
        raise _google_error(r, "تازه‌سازی توکن گوگل")
    return _json(r)["access_token"]


def account_email(token: str) -> str | None:
    r = requests.get(f"{DRIVE_API}/about", params={"fields": "user(emailAddress)"},
                     headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT)
    if r.status_code != 200:
        return None
    return (_json(r).get("user") or {}).get("emailAddress")


def ensure_folder(token: str, name: str, folder_id: str | None = None) -> str:
    """پوشهٔ پشتیبان را (اگر هنوز هست) نگه می‌دارد، وگرنه می‌سازد."""
    h = {"Authorization": f"Bearer {token}"}
    if folder_id:
        r = requests.get(f"{DRIVE_API}/files/{folder_id}", params={"fields": "id,trashed"}, headers=h, timeout=TIMEOUT)
        if r.status_code == 200 and not _json(r).get("trashed"):
            return folder_id
    r = requests.post(f"{DRIVE_API}/files", params={"fields": "id"}, headers=h,
                      json={"name": name, "mimeType": FOLDER_MIME}, timeout=TIMEOUT)
    if r.status_code not in (200, 201):
        raise _google_error(r, "ساخت پوشهٔ پشتیبان در درایو")
    return _json(r)["id"]


def upload(token: str, folder_id: str | None, filename: str, content: bytes) -> str:
    meta: dict[str, Any] = {"name": filename, "mimeType": "application/json"}
    if folder_id:
        meta["parents"] = [folder_id]
    files = {
        "metadata": ("metadata", json.dumps(meta), "application/json; charset=UTF-8"),
        "file": (filename, content, "application/json"),
    }
    r = requests.post(f"{UPLOAD_API}/files", params={"uploadType": "multipart", "fields": "id"},
                      headers={"Authorization": f"Bearer {token}"}, files=files, timeout=120)
    if r.status_code not in (200, 201):
        raise _google_error(r, "بارگذاری پشتیبان در درایو")
    return _json(r)["id"]


def revoke(refresh_token: str) -> bool:
    try:
        r = requests.post(REVOKE_URL, data={"token": refresh_token}, timeout=TIMEOUT)
        return r.status_code == 200
    except requests.RequestException:
        return False
