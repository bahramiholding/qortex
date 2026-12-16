
from __future__ import annotations

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "bizplan",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Tehran",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    result_expires=86400,
    task_routes={
        "app.tasks.calculate_proposal_task": {"queue": "calculations"},
        "app.tasks.generate_report_task":    {"queue": "reports"},
        "app.tasks.run_ai_analysis_task":    {"queue": "ai"},
        "app.tasks.send_email_task":         {"queue": "emails"},
        "app.tasks.cleanup_deleted_files":   {"queue": "maintenance"},
        "app.tasks.check_expiring_licenses_task": {"queue": "maintenance"},
        "app.tasks.auto_backup_orgs_task": {"queue": "maintenance"},
        "app.tasks.auto_backup_platform_task": {"queue": "maintenance"},
        "app.tasks.run_due_reports_task": {"queue": "reports"},
        "app.tasks.archive_audit_logs_task": {"queue": "maintenance"},
        "app.tasks.access_review_notify_task": {"queue": "maintenance"},
        "app.tasks.run_due_erasures_task": {"queue": "maintenance"},
    },
    beat_schedule={
        "cleanup-deleted-files": {
            "task": "app.tasks.cleanup_deleted_files",
            "schedule": 86400,
        },
        "check-expiring-licenses": {
            "task": "app.tasks.check_expiring_licenses_task",
            "schedule": 86400,
        },
        "auto-backup-orgs": {
            "task": "app.tasks.auto_backup_orgs_task",
            "schedule": 86400,
        },
        "auto-backup-platform": {
            "task": "app.tasks.auto_backup_platform_task",
            "schedule": 604800,
        },
        "run-due-reports": {
            "task": "app.tasks.run_due_reports_task",
            "schedule": 900,
        },
        "archive-audit-logs": {
            "task": "app.tasks.archive_audit_logs_task",
            "schedule": 86400,
        },
        "access-review-notify": {
            "task": "app.tasks.access_review_notify_task",
            "schedule": 604800,
        },
        "run-due-erasures": {
            "task": "app.tasks.run_due_erasures_task",
            "schedule": 86400,
        },
    },
)
