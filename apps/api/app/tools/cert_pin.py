"""
app/tools/cert_pin.py
======================
اثر انگشت گواهی TLS یک میزبان را می‌گیرد — برای پرکردن
`GATEWAY_CERT_PINS` (ISO/IEC 27001 بند A.8.20 · پین‌کردن گواهی درگاه).

اجرا:
    python -m app.tools.cert_pin api.zarinpal.com
    python -m app.tools.cert_pin gateway.zibal.ir:443 api.idpay.ir

خروجی مستقیماً قابل چسباندن در `.env` است:
    GATEWAY_CERT_PINS=api.zarinpal.com=ab12…,api.idpay.ir=cd34…

⚠️ **پین‌کردن یک تعهد عملیاتی است.** وقتی درگاه گواهی‌اش را تمدید کند
(هر ۹۰ روز برای Let's Encrypt)، اثر انگشت عوض می‌شود و تماس رد می‌شود.
پس یا سررسید تمدید را در تقویم بگذارید، یا فقط درگاه‌هایی را پین کنید
که گواهی بلندمدت دارند. پین نکردن از پینِ فراموش‌شده بهتر است.
"""

from __future__ import annotations

import hashlib
import socket
import ssl
import sys

DEFAULT_PORT = 443
TIMEOUT_SECONDS = 10


def fingerprint(host: str, port: int = DEFAULT_PORT) -> str:
    """SHA-256 گواهی (DER) میزبان را به‌صورت hex برمی‌گرداند."""
    context = ssl.create_default_context()
    with socket.create_connection((host, port), timeout=TIMEOUT_SECONDS) as sock:
        with context.wrap_socket(sock, server_hostname=host) as tls:
            der = tls.getpeercert(binary_form=True)
    if not der:
        raise RuntimeError(f"گواهی‌ای از {host}:{port} دریافت نشد")
    return hashlib.sha256(der).hexdigest()


def main(argv: list[str]) -> int:
    targets = [a for a in argv if not a.startswith("-")]
    if not targets:
        print(__doc__)
        return 2

    pins: list[str] = []
    failed = 0
    for target in targets:
        host, _, port_str = target.partition(":")
        port = int(port_str) if port_str else DEFAULT_PORT
        try:
            fp = fingerprint(host, port)
        except Exception as exc:  # noqa: BLE001 — هر خطای شبکه/TLS
            print(f"✗ {target}: {exc}")
            failed += 1
            continue
        print(f"✓ {host}  {fp}")
        pins.append(f"{host}={fp}")

    if pins:
        print("\nGATEWAY_CERT_PINS=" + ",".join(pins))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
