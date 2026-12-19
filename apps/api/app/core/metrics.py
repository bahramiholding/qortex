
from __future__ import annotations

try:
    from prometheus_client import (
        Counter, Histogram, Gauge,
        generate_latest, CONTENT_TYPE_LATEST,
    )
    _PROMETHEUS_AVAILABLE = True
except ImportError:
    _PROMETHEUS_AVAILABLE = False

from app.core.logging import get_logger

logger = get_logger(__name__)

if _PROMETHEUS_AVAILABLE:
    REQUEST_COUNT = Counter(
        "bizplan_http_requests_total",
        "تعداد کل HTTP request ها",
        ["method", "endpoint", "status_code"],
    )

    AUTH_FAILURES = Counter(
        "bizplan_auth_failures_total",
        "تعداد شکست احراز هویت",
        ["reason"],
    )

    PROPOSAL_CALCULATIONS = Counter(
        "bizplan_calculations_total",
        "تعداد محاسبات مالی",
        ["status"],
    )

    AI_REQUESTS = Counter(
        "bizplan_ai_requests_total",
        "تعداد درخواست‌های AI",
        ["analysis_type", "source"],
    )

    REPORT_EXPORTS = Counter(
        "bizplan_report_exports_total",
        "تعداد گزارش‌های صادرشده",
        ["format"],
    )

    REQUEST_LATENCY = Histogram(
        "bizplan_http_request_duration_seconds",
        "زمان پاسخ HTTP",
        ["method", "endpoint"],
        buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0],
    )

    CALCULATION_DURATION = Histogram(
        "bizplan_calculation_duration_seconds",
        "زمان اجرای محاسبات مالی",
        buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0],
    )

    AI_DURATION = Histogram(
        "bizplan_ai_duration_seconds",
        "زمان تحلیل AI",
        buckets=[1.0, 5.0, 10.0, 30.0, 60.0, 120.0],
    )

    ACTIVE_USERS = Gauge(
        "bizplan_active_sessions",
        "تعداد session های فعال (تقریبی)",
    )

    DB_POOL_SIZE = Gauge(
        "bizplan_db_pool_size",
        "اندازه connection pool دیتابیس",
    )

    PROPOSAL_COUNT = Gauge(
        "bizplan_proposals_total",
        "تعداد پروپوزال‌ها بر اساس وضعیت",
        ["status"],
    )


def get_metrics_response() -> tuple[bytes, str]:
    if not _PROMETHEUS_AVAILABLE:
        return "# prometheus_client نصب نیست\n".encode("utf-8"), "text/plain; charset=utf-8"
    return generate_latest(), CONTENT_TYPE_LATEST


def track_request(method: str, endpoint: str, status_code: int, duration: float) -> None:
    if not _PROMETHEUS_AVAILABLE:
        return
    try:
        clean = endpoint.split("?")[0]
        segments = clean.split("/")
        normalized = "/".join(
            "{id}" if (len(s) == 36 and "-" in s) or (len(s) == 32 and s.isalnum()) else s
            for s in segments
        )
        REQUEST_COUNT.labels(method=method, endpoint=normalized, status_code=str(status_code)).inc()
        REQUEST_LATENCY.labels(method=method, endpoint=normalized).observe(duration)
    except Exception:
        pass
