
from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from app.core.config import settings


def _derive_fernet_key(secret: str) -> bytes:
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def _previous_secrets() -> list[str]:
    raw = getattr(settings, "previous_secret_keys", "") or ""
    seen: list[str] = []
    for part in raw.split(","):
        key = part.strip()
        if key and key != settings.secret_key and key not in seen:
            seen.append(key)
    return seen


class _KeyRing:

    def __init__(self) -> None:
        self._primary: Fernet | None = None
        self._multi: MultiFernet | None = None
        self._built_for: tuple[str, tuple[str, ...]] | None = None

    def _signature(self) -> tuple[str, tuple[str, ...]]:
        return (settings.secret_key, tuple(_previous_secrets()))

    def _ensure(self) -> None:
        sig = self._signature()
        if self._multi is not None and self._built_for == sig:
            return
        primary = Fernet(_derive_fernet_key(sig[0]))
        keys = [primary] + [Fernet(_derive_fernet_key(s)) for s in sig[1]]
        self._primary = primary
        self._multi = MultiFernet(keys)
        self._built_for = sig

    @property
    def primary(self) -> Fernet:
        self._ensure()
        assert self._primary is not None
        return self._primary

    @property
    def multi(self) -> MultiFernet:
        self._ensure()
        assert self._multi is not None
        return self._multi

    def invalidate(self) -> None:
        self._multi = None
        self._primary = None
        self._built_for = None


_ring = _KeyRing()


def reload_keys() -> None:
    _ring.invalidate()


def active_key_count() -> int:
    return 1 + len(_previous_secrets())


def encrypt_sensitive_data(plaintext: str) -> str:
    return _ring.primary.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_sensitive_data(ciphertext: str) -> str:
    try:
        return _ring.multi.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as e:
        # پیام عمداً بی‌جزئیات است (ممکن است به پاسخ API برسد)؛ راهنمای مدیر سرور در app/tools/check_keys.py
        raise ValueError("رمزگشایی دادهٔ محرمانه ناموفق بود.") from e


def is_current_key(ciphertext: str) -> bool:
    try:
        _ring.primary.decrypt(ciphertext.encode("utf-8"))
        return True
    except (InvalidToken, TypeError, ValueError):
        return False


def rotate_ciphertext(ciphertext: str) -> str:
    try:
        return _ring.multi.rotate(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as e:
        raise ValueError("چرخش این مقدار ناممکن است؛ با هیچ کلیدی رمزگشایی نشد.") from e
