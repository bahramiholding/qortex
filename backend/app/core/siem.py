
from __future__ import annotations

import asyncio
import json
import socket
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

SEVERITY_ORDER: dict[str, int] = {"low": 0, "medium": 1, "high": 2, "critical": 3}

_SYSLOG_SEVERITY: dict[str, int] = {"low": 6, "medium": 5, "high": 4, "critical": 2}

_SYSLOG_FACILITY = 13

_TIMEOUT_SECONDS = 5

_pending: set[asyncio.Task] = set()


def is_enabled() -> bool:
    return bool(getattr(settings, "siem_sink", ""))


def should_forward(severity: str) -> bool:
    if not is_enabled():
        return False
    minimum = SEVERITY_ORDER.get(getattr(settings, "siem_min_severity", "medium"), 1)
    return SEVERITY_ORDER.get(severity, 0) >= minimum


def _deliver_file(payload: str) -> None:
    path = Path(settings.siem_file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(payload + "\n")


def _deliver_syslog(payload: str, severity: str) -> None:
    host = settings.siem_syslog_host
    if not host:
        raise ValueError("SIEM_SYSLOG_HOST تنظیم نشده است")

    priority = _SYSLOG_FACILITY * 8 + _SYSLOG_SEVERITY.get(severity, 5)
    timestamp = datetime.now(UTC).isoformat()
    hostname = socket.gethostname()[:255] or "-"
    message = f"<{priority}>1 {timestamp} {hostname} qortex - audit - {payload}"
    raw = message.encode("utf-8")

    if settings.siem_syslog_protocol == "tcp":
        with socket.create_connection(
            (host, settings.siem_syslog_port), timeout=_TIMEOUT_SECONDS
        ) as sock:
            sock.sendall(f"{len(raw)} ".encode() + raw)
    else:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(_TIMEOUT_SECONDS)
            sock.sendto(raw, (host, settings.siem_syslog_port))


def _deliver_http(payload: str) -> None:
    import requests

    url = settings.siem_http_url
    if not url:
        raise ValueError("SIEM_HTTP_URL تنظیم نشده است")
    headers = {"Content-Type": "application/json"}
    if settings.siem_http_token:
        headers["Authorization"] = f"Bearer {settings.siem_http_token}"
    resp = requests.post(url, data=payload.encode("utf-8"), headers=headers,
                         timeout=_TIMEOUT_SECONDS)
    resp.raise_for_status()


def deliver(event: dict[str, Any], severity: str) -> None:
    sink = getattr(settings, "siem_sink", "")
    payload = json.dumps(event, ensure_ascii=False, default=str)
    if sink == "file":
        _deliver_file(payload)
    elif sink == "syslog":
        _deliver_syslog(payload, severity)
    elif sink == "http":
        _deliver_http(payload)


async def _deliver_guarded(event: dict[str, Any], severity: str) -> None:
    try:
        await asyncio.to_thread(deliver, event, severity)
    except Exception as exc:
        logger.warning(
            "ارسال رویداد به SIEM ناموفق بود",
            extra={"error": str(exc), "sink": getattr(settings, "siem_sink", "")},
        )


def forward(event: dict[str, Any], severity: str) -> None:
    if not should_forward(severity):
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        try:
            deliver(event, severity)
        except Exception as exc:
            logger.warning("ارسال رویداد به SIEM ناموفق بود", extra={"error": str(exc)})
        return

    task = loop.create_task(_deliver_guarded(event, severity))
    _pending.add(task)
    task.add_done_callback(_pending.discard)
