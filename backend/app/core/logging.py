
from __future__ import annotations

import json
import logging
import logging.handlers
import re
import sys
import uuid
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.config import settings

_correlation_id: ContextVar[str] = ContextVar("correlation_id", default="")


def get_correlation_id() -> str:
    return _correlation_id.get() or ""


def set_correlation_id(cid: str | None = None) -> str:
    cid = cid or str(uuid.uuid4())
    _correlation_id.set(cid)
    return cid


_SENSITIVE_PATTERNS = re.compile(
    r"(?i)(password|passwd|secret|token|api[_-]?key|authorization|"
    r"credit[_-]?card|cvv|ssn|totp|otp|private[_-]?key)",
)


def _mask_sensitive(obj: Any, depth: int = 0) -> Any:
    if depth > 5:
        return obj
    if isinstance(obj, dict):
        return {
            k: "***REDACTED***" if _SENSITIVE_PATTERNS.search(str(k)) else _mask_sensitive(v, depth + 1)
            for k, v in obj.items()
        }
    if isinstance(obj, (list, tuple)):
        return [_mask_sensitive(i, depth + 1) for i in obj]
    return obj


class JSONFormatter(logging.Formatter):

    def format(self, record: logging.LogRecord) -> str:
        log: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(
                timespec="milliseconds"
            ),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "correlation_id": get_correlation_id(),
            "app": settings.app_name,
            "env": settings.app_env,
        }

        for key, val in record.__dict__.items():
            if key not in (
                "name", "msg", "args", "levelname", "levelno", "pathname",
                "filename", "module", "exc_info", "exc_text", "stack_info",
                "lineno", "funcName", "created", "msecs", "relativeCreated",
                "thread", "threadName", "processName", "process", "message",
            ) and not key.startswith("_"):
                log[key] = _mask_sensitive(val)

        if record.exc_info:
            log["exception"] = self.formatException(record.exc_info)

        return json.dumps(log, ensure_ascii=False, default=str)


class DevFormatter(logging.Formatter):
    COLORS = {
        "DEBUG": "\033[36m",
        "INFO": "\033[32m",
        "WARNING": "\033[33m",
        "ERROR": "\033[31m",
        "CRITICAL": "\033[35m",
    }
    RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        color = self.COLORS.get(record.levelname, "")
        cid = get_correlation_id()
        cid_str = f"[{cid[:8]}]" if cid else ""
        msg = record.getMessage()
        return (
            f"{color}{record.levelname:8}{self.RESET} "
            f"{record.name}:{record.lineno} {cid_str} — {msg}"
        )


def setup_logging() -> None:
    root_level = logging.DEBUG if settings.debug else logging.WARNING
    app_level = logging.DEBUG if settings.debug else logging.INFO

    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(root_level)

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(root_level)
    console.setFormatter(
        DevFormatter() if settings.debug else JSONFormatter()
    )
    root.addHandler(console)

    if not settings.debug:
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)

        file_handler = logging.handlers.TimedRotatingFileHandler(
            log_dir / "app.jsonl",
            when="midnight",
            backupCount=30,
            encoding="utf-8",
        )
        file_handler.suffix = "%Y-%m-%d.gz"
        file_handler.setFormatter(JSONFormatter())
        file_handler.setLevel(logging.INFO)
        root.addHandler(file_handler)

        error_handler = logging.handlers.TimedRotatingFileHandler(
            log_dir / "errors.jsonl",
            when="midnight",
            backupCount=90,
            encoding="utf-8",
        )
        error_handler.setFormatter(JSONFormatter())
        error_handler.setLevel(logging.ERROR)
        root.addHandler(error_handler)

    logging.getLogger("app").setLevel(app_level)

    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if settings.debug else logging.WARNING
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("passlib").setLevel(logging.WARNING)
    logging.getLogger("multipart").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
