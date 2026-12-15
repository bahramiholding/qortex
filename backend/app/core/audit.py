
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from enum import Enum
from typing import Any

from sqlalchemy import DateTime, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core import siem
from app.core.database import Base
from app.core.logging import get_logger

logger = get_logger(__name__)


class AuditAction(str, Enum):
    LOGIN_SUCCESS = "auth.login.success"
    LOGIN_FAILED = "auth.login.failed"
    LOGOUT = "auth.logout"
    TOKEN_REFRESH = "auth.token.refresh"
    PASSWORD_CHANGED = "auth.password.changed"
    PASSWORD_RESET_REQUESTED = "auth.password_reset.requested"
    TWO_FA_ENABLED = "auth.2fa.enabled"
    TWO_FA_DISABLED = "auth.2fa.disabled"
    TWO_FA_FAILED = "auth.2fa.failed"

    USER_CREATED = "user.created"
    USER_UPDATED = "user.updated"
    USER_DEACTIVATED = "user.deactivated"
    USER_ROLE_CHANGED = "user.role.changed"

    PROPOSAL_CREATED = "proposal.created"
    PROPOSAL_UPDATED = "proposal.updated"
    PROPOSAL_DELETED = "proposal.deleted"
    PROPOSAL_CALCULATED = "proposal.calculated"
    PROPOSAL_STATUS_CHANGED = "proposal.status.changed"
    PROPOSAL_LOCKED = "proposal.locked"
    PROPOSAL_EXPORTED = "proposal.exported"

    FILE_UPLOADED = "file.uploaded"
    FILE_DOWNLOADED = "file.downloaded"
    FILE_DELETED = "file.deleted"

    ORG_CREATED = "org.created"
    ORG_SETTINGS_CHANGED = "org.settings.changed"
    ORG_LICENSE_CHANGED = "org.license.changed"

    LICENSE_PLAN_CREATED = "license.plan.created"
    LICENSE_PLAN_UPDATED = "license.plan.updated"
    PURCHASE_REQUEST_CREATED = "license.purchase.created"
    PURCHASE_REQUEST_APPROVED = "license.purchase.approved"
    PURCHASE_REQUEST_REJECTED = "license.purchase.rejected"
    PURCHASE_REQUEST_CANCELLED = "license.purchase.cancelled"
    PAYMENT_INITIATED = "payment.initiated"
    PAYMENT_VERIFIED = "payment.verified"
    PAYMENT_FAILED = "payment.failed"
    PAYMENT_GATEWAY_CONFIG_CHANGED = "payment.gateway_config.changed"
    SMS_PROVIDER_CONFIG_CHANGED = "sms.provider_config.changed"
    PLAN_CATEGORY_CREATED = "license.category.created"
    DISCOUNT_CODE_CREATED = "license.discount_code.created"
    LICENSE_GRANTED = "license.granted"
    LICENSE_STATUS_CHANGED = "license.status.changed"
    LICENSE_ADJUSTED = "license.adjusted"
    ORG_HIERARCHY_REQUESTED = "org.hierarchy.requested"
    ORG_HIERARCHY_RESPONDED = "org.hierarchy.responded"
    ORG_HIERARCHY_DISSOLVED = "org.hierarchy.dissolved"

    PHONE_OTP_REQUESTED = "phone_otp.requested"
    PHONE_OTP_VERIFIED = "phone_otp.verified"
    PHONE_OTP_FAILED = "phone_otp.failed"

    RATE_LIMIT_EXCEEDED = "security.rate_limit.exceeded"
    SUSPICIOUS_ACTIVITY = "security.suspicious_activity"
    PERMISSION_DENIED = "security.permission.denied"
    INVALID_TOKEN = "security.token.invalid"

    REPORT_GENERATED = "report.generated"

    AI_ANALYSIS_REQUESTED = "ai.analysis.requested"


class AuditSeverity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


def _enum_value(value: Any) -> str:
    return value.value if isinstance(value, Enum) else str(value)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    user_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    org_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    action: Mapped[str] = mapped_column(String(80), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default=AuditSeverity.LOW)

    resource_type: Mapped[str | None] = mapped_column(String(50))
    resource_id: Mapped[str | None] = mapped_column(String(100))

    success: Mapped[bool] = mapped_column(default=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    ip_address: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(500))
    correlation_id: Mapped[str | None] = mapped_column(String(36))

    details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_audit_user_id", "user_id"),
        Index("ix_audit_action", "action"),
        Index("ix_audit_created_at", "created_at"),
        Index("ix_audit_org_id", "org_id"),
        Index("ix_audit_severity", "severity"),
        Index("ix_audit_resource", "resource_type", "resource_id"),
    )


class AuditService:

    def __init__(self, db, request=None):
        self.db = db
        self.request = request

    def _get_client_ip(self) -> str | None:
        if not self.request:
            return None
        from app.core.client_ip import client_ip
        return client_ip(self.request)

    def _get_user_agent(self) -> str | None:
        if not self.request:
            return None
        ua = self.request.headers.get("User-Agent", "")
        return ua[:500] if ua else None

    async def log(
        self,
        action: AuditAction | str,
        user_id: uuid.UUID | None = None,
        user_email: str | None = None,
        org_id: uuid.UUID | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        success: bool = True,
        error_message: str | None = None,
        severity: AuditSeverity = AuditSeverity.LOW,
        details: dict[str, Any] | None = None,
    ) -> None:
        from app.core.logging import get_correlation_id

        try:
            # v8.3.10: هر مقدار در اندازهٔ ستونش؛ مقدار بلندتر (از ورودی کاربر یا سرآیند) پیش‌تر کل ثبت ممیزی را می‌شکست
            entry = AuditLog(
                user_id=user_id,
                user_email=user_email[:255] if user_email else user_email,
                org_id=org_id,
                action=_enum_value(action)[:80],
                severity=_enum_value(severity).lower(),   # v8.3.12: «HIGH» و «high» یکی (هشدار امنیتی، فیلتر صفحه)
                resource_type=resource_type[:50] if resource_type else resource_type,
                resource_id=str(resource_id)[:100] if resource_id else None,
                success=success,
                error_message=error_message,
                ip_address=(self._get_client_ip() or "")[:45] or None,
                user_agent=self._get_user_agent(),
                correlation_id=get_correlation_id()[:36],
                details=details,
            )
            self.db.add(entry)
            await self.db.flush()

            log_level = {
                AuditSeverity.LOW: logger.info,
                AuditSeverity.MEDIUM: logger.info,
                AuditSeverity.HIGH: logger.warning,
                AuditSeverity.CRITICAL: logger.error,
            }.get(severity, logger.info)

            log_level(
                f"AUDIT: {action}",
                extra={
                    "audit": True,
                    "action": _enum_value(action),
                    "user_id": str(user_id) if user_id else None,
                    "resource_type": resource_type,
                    "resource_id": str(resource_id) if resource_id else None,
                    "success": success,
                    "ip": self._get_client_ip(),
                },
            )

            severity_value = _enum_value(severity).lower()
            siem.forward(
                {
                    "timestamp": datetime.now(UTC).isoformat(),
                    "action": _enum_value(action),
                    "severity": severity_value,
                    "success": success,
                    "user_id": str(user_id) if user_id else None,
                    "user_email": user_email,
                    "org_id": str(org_id) if org_id else None,
                    "resource_type": resource_type,
                    "resource_id": str(resource_id) if resource_id else None,
                    "ip": self._get_client_ip(),
                    "user_agent": self._get_user_agent(),
                    "correlation_id": get_correlation_id(),
                    "error": error_message,
                    "details": details,
                },
                severity_value,
            )

            from app.services import security_alerts

            if security_alerts.should_alert(severity_value):
                await security_alerts.notify_superadmins(
                    self.db,
                    action=_enum_value(action),
                    severity=severity_value,
                    user_email=user_email,
                    ip=self._get_client_ip(),
                    error_message=error_message,
                    details=details,
                )

        except Exception as exc:
            logger.error(f"خطا در ثبت audit log: {exc}", exc_info=True)

    async def login_success(self, user_id: uuid.UUID, email: str) -> None:
        await self.log(
            AuditAction.LOGIN_SUCCESS, user_id=user_id,
            user_email=email, severity=AuditSeverity.LOW,
        )

    async def login_failed(self, email: str, reason: str) -> None:
        await self.log(
            AuditAction.LOGIN_FAILED, user_email=email,
            success=False, error_message=reason,
            severity=AuditSeverity.HIGH,
        )

    async def permission_denied(
        self, user_id: uuid.UUID, action: str, resource: str
    ) -> None:
        await self.log(
            AuditAction.PERMISSION_DENIED, user_id=user_id,
            success=False,
            details={"attempted_action": action, "resource": resource},
            severity=AuditSeverity.HIGH,
        )

    async def suspicious_activity(
        self, ip: str, reason: str, details: dict | None = None
    ) -> None:
        await self.log(
            AuditAction.SUSPICIOUS_ACTIVITY,
            success=False,
            error_message=reason,
            severity=AuditSeverity.CRITICAL,
            details={"ip": ip, **(details or {})},
        )
