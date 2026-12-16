
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger
from app.models.ticket import OrganizationMembership
from app.models.user import Organization, User
from app.models.user_management import Alert, ApiKey, UserRoleAssignment

logger = get_logger(__name__)

ALERT_TYPE = "access_review_due"


def interval_days() -> int:
    return int(getattr(settings, "access_review_interval_days", 90) or 90)


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def is_due(last_reviewed_at: datetime | None, now: datetime | None = None) -> bool:
    reviewed = _aware(last_reviewed_at)
    if reviewed is None:
        return True
    return (now or datetime.now(UTC)) - reviewed > timedelta(days=interval_days())


async def build_report(db: AsyncSession, org_id: uuid.UUID) -> dict[str, Any]:
    now = datetime.now(UTC)
    org = await db.get(Organization, org_id)

    rows = (
        await db.execute(
            select(OrganizationMembership, User)
            .join(User, User.id == OrganizationMembership.user_id)
            .where(OrganizationMembership.org_id == org_id)
            .order_by(OrganizationMembership.joined_at)
        )
    ).all()

    role_counts = dict(
        (
            await db.execute(
                select(UserRoleAssignment.user_id, func.count())
                .where(
                    UserRoleAssignment.org_id == org_id,
                    UserRoleAssignment.is_active == True,
                )
                .group_by(UserRoleAssignment.user_id)
            )
        ).all()
    )
    key_counts = dict(
        (
            await db.execute(
                select(ApiKey.user_id, func.count())
                .where(ApiKey.org_id == org_id, ApiKey.is_active == True)
                .group_by(ApiKey.user_id)
            )
        ).all()
    )

    members: list[dict[str, Any]] = []
    due_count = 0
    for membership, user in rows:
        due = is_due(membership.last_reviewed_at, now)
        due_count += 1 if due else 0
        members.append({
            "membership_id": str(membership.id),
            "user_id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "is_active": user.is_active,
            "platform_role": user.role,
            "org_role": membership.org_role,
            "status": membership.status,
            "department_id": str(membership.department_id) if membership.department_id else None,
            "can_ticket_org": membership.can_ticket_org,
            "can_ticket_peers": membership.can_ticket_peers,
            "role_assignments": int(role_counts.get(user.id, 0)),
            "active_api_keys": int(key_counts.get(user.id, 0)),
            "last_login_at": _aware(user.last_login_at),
            "joined_at": _aware(membership.joined_at),
            "last_reviewed_at": _aware(membership.last_reviewed_at),
            "last_reviewed_by": (
                str(membership.last_reviewed_by) if membership.last_reviewed_by else None
            ),
            "review_due": due,
        })

    return {
        "org_id": str(org_id),
        "org_name": org.name if org else None,
        "interval_days": interval_days(),
        "generated_at": now,
        "total_members": len(members),
        "due_members": due_count,
        "members": members,
    }


async def confirm_review(
    db: AsyncSession,
    org_id: uuid.UUID,
    reviewer_id: uuid.UUID,
    membership_ids: list[uuid.UUID] | None = None,
) -> int:
    query = select(OrganizationMembership).where(OrganizationMembership.org_id == org_id)
    if membership_ids:
        query = query.where(OrganizationMembership.id.in_(membership_ids))

    memberships = (await db.execute(query)).scalars().all()
    now = datetime.now(UTC)
    for membership in memberships:
        membership.last_reviewed_at = now
        membership.last_reviewed_by = reviewer_id
    await db.flush()
    return len(memberships)


async def due_organizations(db: AsyncSession) -> list[dict[str, Any]]:
    cutoff = datetime.now(UTC) - timedelta(days=interval_days())
    rows = (
        await db.execute(
            select(
                OrganizationMembership.org_id,
                func.count().label("due_count"),
            )
            .where(
                OrganizationMembership.status == "active",
                (OrganizationMembership.last_reviewed_at.is_(None))
                | (OrganizationMembership.last_reviewed_at < cutoff),
            )
            .group_by(OrganizationMembership.org_id)
        )
    ).all()
    return [{"org_id": row[0], "due_count": int(row[1])} for row in rows]


async def notify_due_orgs(db: AsyncSession) -> dict[str, int]:
    quiet_since = datetime.now(UTC) - timedelta(days=max(interval_days() // 2, 1))
    orgs = await due_organizations(db)
    alerted = 0

    for entry in orgs:
        org_id = entry["org_id"]
        recent = await db.execute(
            select(Alert.id)
            .where(
                Alert.alert_type == ALERT_TYPE,
                Alert.org_id == org_id,
                Alert.created_at >= quiet_since,
            )
            .limit(1)
        )
        if recent.scalar_one_or_none():
            continue

        admin_ids = [
            row[0]
            for row in (
                await db.execute(
                    select(OrganizationMembership.user_id).where(
                        OrganizationMembership.org_id == org_id,
                        OrganizationMembership.org_role == "org_admin",
                        OrganizationMembership.status == "active",
                    )
                )
            ).all()
        ]
        if not admin_ids:
            continue

        for admin_id in admin_ids:
            db.add(Alert(
                user_id=admin_id,
                org_id=org_id,
                alert_type=ALERT_TYPE,
                title="بازبینی دسترسی‌ها سررسید شده است",
                body=(
                    f"{entry['due_count']} عضویت در این سازمان بیش از "
                    f"{interval_days()} روز است بازبینی نشده. از صفحهٔ «کاربران» "
                    "فهرست دسترسی‌ها را بررسی و تأیید کنید."
                ),
                severity="warning",
            ))
            alerted += 1

    await db.flush()
    logger.info(
        "بازبینی دسترسی — هشدار ارسال شد",
        extra={"orgs": len(orgs), "alerts": alerted},
    )
    return {"organizations": len(orgs), "alerts": alerted}
