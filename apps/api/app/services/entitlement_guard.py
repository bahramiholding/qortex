
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user
from app.models.licensing import License, LicensePlan
from app.models.user import User
from app.services.feature_catalog import BASE_FEATURES, FEATURE_CATALOG

PAID_FEATURES: frozenset[str] = frozenset(FEATURE_CATALOG)

QUOTA_RELEASED_MARK = "حذف کاربر — سهمیه برگشت داده شد"


class PaymentRequiredError(HTTPException):

    def __init__(self, detail: str, reason: str, extra: dict | None = None):
        super().__init__(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=detail,
        )
        self.reason = reason
        self.extra = extra or {}


@dataclass(frozen=True)
class Entitlement:

    org_id: uuid.UUID | None
    has_license: bool = False
    license_id: uuid.UUID | None = None
    status: str = "none"
    plan_name: str = ""
    max_proposals: int = 0
    proposals_used: int = 0
    max_users: int = 0
    users_count: int = 0
    extra_features: frozenset[str] = field(default_factory=frozenset)
    plan_features: frozenset[str] = field(default_factory=frozenset)
    expires_at: datetime | None = None
    is_free: bool = False
    unlimited: bool = False
    budget_extra_users: int = 0
    budget_extra_calcs: int = 0
    budget_calcs_used: int = 0
    budget_extra_exports: int = 0
    budget_exports_used: int = 0
    max_budgets: int = 0

    @property
    def active(self) -> bool:
        return self.unlimited or self.status == "active"

    @property
    def proposals_left(self) -> int:
        if self.unlimited:
            return 10**9
        return max(0, self.max_proposals - self.proposals_used)

    @property
    def seats_left(self) -> int:
        if self.unlimited:
            return 10**9
        return max(0, self.max_users - self.users_count)

    @property
    def days_left(self) -> int | None:
        if self.unlimited or not self.expires_at:
            return None
        return (self.expires_at.replace(tzinfo=UTC) - datetime.now(UTC)).days

    def allows(self, feature_key: str) -> bool:
        if self.unlimited:
            return True
        if feature_key in BASE_FEATURES:
            return True
        if feature_key not in PAID_FEATURES:
            return True
        if not self.active:
            return False
        return feature_key in self.plan_features or feature_key in self.extra_features

    def as_dict(self) -> dict:
        return {
            "orgId": str(self.org_id) if self.org_id else None,
            "hasLicense": self.has_license,
            "licenseId": str(self.license_id) if self.license_id else None,
            "status": self.status,
            "active": self.active,
            "unlimited": self.unlimited,
            "planName": self.plan_name,
            "maxProposals": self.max_proposals,
            "proposalsUsed": self.proposals_used,
            "proposalsLeft": None if self.unlimited else self.proposals_left,
            "maxUsers": self.max_users,
            "maxBudgets": None if self.unlimited else self.max_budgets,
            "usersCount": self.users_count,
            "seatsLeft": None if self.unlimited else self.seats_left,
            "expiresAt": self.expires_at.isoformat() if self.expires_at else None,
            "daysLeft": self.days_left,
            "isFree": self.is_free,
            "features": sorted(
                f for f in (set(FEATURE_CATALOG) | set(BASE_FEATURES)) if self.allows(f)
            ),
            "lockedFeatures": sorted(
                f for f in FEATURE_CATALOG if not self.allows(f)
            ),
            "planFeatures": sorted(self.plan_features),
            "extraFeatures": sorted(self.extra_features),
        }


UNLIMITED = Entitlement(org_id=None, unlimited=True, status="active", plan_name="مدیر پلتفرم")


async def load_entitlement(
    db: AsyncSession, org_id: uuid.UUID | None, role: str = "",
) -> Entitlement:
    if role == "super_admin":
        return UNLIMITED
    if org_id is None:
        return Entitlement(org_id=None, status="none")

    row = (
        await db.execute(
            select(License)
            .where(License.org_id == org_id)
            .order_by(License.expires_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    users_count = await count_seats(db, org_id)

    if row is None:
        return Entitlement(org_id=org_id, status="none", users_count=users_count)

    plan = (
        await db.execute(select(LicensePlan).where(LicensePlan.id == row.plan_id))
    ).scalar_one_or_none()

    expires = row.expires_at.replace(tzinfo=UTC) if row.expires_at else None
    if row.status != "active":
        state = "inactive"
    elif expires and expires < datetime.now(UTC):
        state = "expired"
    else:
        state = "active"

    plan_features: set[str] = set()
    if plan and isinstance(plan.features, dict):
        plan_features = {k for k, v in plan.features.items() if v}
    elif plan and isinstance(plan.features, list):
        plan_features = set(plan.features)

    return Entitlement(
        org_id=org_id,
        has_license=True,
        license_id=row.id,
        status=state,
        plan_name=plan.name if plan else "",
        max_proposals=int(row.max_proposals or 0) + int(row.free_proposal_bonus or 0),
        proposals_used=int(row.proposals_used or 0),
        max_users=int(row.max_users or 0),
        users_count=users_count,
        extra_features=frozenset(row.extra_features or []),
        plan_features=frozenset(plan_features),
        expires_at=expires,
        is_free=bool(row.is_free),
        budget_extra_users=int(getattr(row, "budget_max_users", 0) or 0),
        budget_extra_calcs=int(getattr(row, "budget_max_calcs", 0) or 0),
        budget_calcs_used=int(getattr(row, "budget_calcs_used", 0) or 0),
        budget_extra_exports=int(getattr(row, "budget_max_exports", 0) or 0),
        budget_exports_used=int(getattr(row, "budget_exports_used", 0) or 0),
        max_budgets=int(getattr(row, "max_budgets", 0) or 0),
    )


async def require_active_license(
    db: AsyncSession, org_id: uuid.UUID | None, role: str = "",
) -> Entitlement:
    ent = await load_entitlement(db, org_id, role)
    if ent.unlimited:
        return ent
    if not ent.has_license:
        raise PaymentRequiredError(
            "برای این سازمان لایسنسی ثبت نشده است. از «خرید و تمدید لایسنس» یک پلن تهیه کنید.",
            reason="no_license",
        )
    if ent.status == "expired":
        raise PaymentRequiredError(
            "لایسنس این سازمان منقضی شده است. برای ادامه، آن را تمدید کنید.",
            reason="expired",
            extra={"expiresAt": ent.expires_at.isoformat() if ent.expires_at else None},
        )
    if ent.status != "active":
        raise PaymentRequiredError(
            "لایسنس این سازمان غیرفعال است. با پشتیبانی تماس بگیرید.",
            reason="inactive",
        )
    return ent


async def require_feature(
    db: AsyncSession, org_id: uuid.UUID | None, feature_key: str, role: str = "",
) -> Entitlement:
    ent = await load_entitlement(db, org_id, role)
    if ent.allows(feature_key):
        return ent
    label = FEATURE_CATALOG.get(feature_key, feature_key)
    if not ent.active:
        raise PaymentRequiredError(
            f"«{label}» بخشی از پلن پولی است و لایسنس فعالی برای این سازمان نیست.",
            reason="no_license" if not ent.has_license else ent.status,
            extra={"feature": feature_key},
        )
    raise PaymentRequiredError(
        f"«{label}» در پلن فعلی شما نیست. می‌توانید آن را جداگانه به لایسنس اضافه کنید.",
        reason="feature_not_in_plan",
        extra={"feature": feature_key},
    )


async def require_proposal_quota(
    db: AsyncSession, org_id: uuid.UUID | None, role: str = "",
) -> Entitlement:
    ent = await require_active_license(db, org_id, role)
    if ent.unlimited:
        return ent
    if ent.proposals_left <= 0:
        raise PaymentRequiredError(
            f"سهمیهٔ طرح‌های این لایسنس تمام شده است "
            f"({ent.proposals_used} از {ent.max_proposals}). "
            "می‌توانید سهمیهٔ بیشتری بخرید یا پلن را ارتقا دهید.",
            reason="proposal_quota",
            extra={"used": ent.proposals_used, "max": ent.max_proposals},
        )
    return ent


async def count_seats(db: AsyncSession, org_id: uuid.UUID | None) -> int:
    if org_id is None:
        return 0
    from app.models.ticket import OrganizationMembership
    primary = select(User.id).where(User.org_id == org_id, User.is_active.is_(True))
    members = (select(OrganizationMembership.user_id)
               .join(User, User.id == OrganizationMembership.user_id)
               .where(OrganizationMembership.org_id == org_id, OrganizationMembership.status == "active",
                      User.is_active.is_(True)))
    sub = primary.union(members).subquery()
    # v8.3.11: شمار صندلی باید دقیق باشد، هر که بپرسد (RLS users کمتر از واقع نشان ندهد ← سقف دور زده نشود).
    # فقط یک عدد برمی‌گردد و سازمان را صدازننده پیش‌تر سنجیده است.
    from app.core.rls import elevated
    async with elevated(db):
        return int((await db.execute(select(func.count()).select_from(sub))).scalar() or 0)


async def require_user_seat(
    db: AsyncSession, org_id: uuid.UUID | None, role: str = "", *, exclude_user: uuid.UUID | None = None,
) -> Entitlement:
    if org_id is not None and role != "super_admin":
        from sqlalchemy import text
        await db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"seat:{org_id}"})
    ent = await require_active_license(db, org_id, role)
    if exclude_user is not None and not ent.unlimited:
        u = await db.get(User, exclude_user)
        if u is not None and u.is_active and u.org_id == org_id:
            return ent
    if ent.unlimited:
        return ent
    if ent.seats_left <= 0:
        raise PaymentRequiredError(
            f"ظرفیت کاربران این لایسنس پر است ({ent.users_count} از {ent.max_users}). "
            "برای افزودن عضو تازه، ظرفیت بیشتری بخرید.",
            reason="user_quota",
            extra={"used": ent.users_count, "max": ent.max_users},
        )
    return ent


async def consume_proposal_quota(db: AsyncSession, ent: Entitlement) -> None:
    if ent.unlimited or ent.license_id is None:
        return
    res = await db.execute(
        update(License)
        .where(
            License.id == ent.license_id,
            License.proposals_used < (License.max_proposals + License.free_proposal_bonus),
        )
        .values(proposals_used=License.proposals_used + 1)
        .execution_options(synchronize_session="fetch")
    )
    if not res.rowcount:
        raise PaymentRequiredError(
            "سهمیهٔ طرح این لایسنس تمام شده است. می‌توانید سهمیهٔ بیشتری بخرید یا پلن را ارتقا دهید.",
            reason="proposal_quota",
            extra={"used": ent.proposals_used, "max": ent.max_proposals},
        )


async def release_proposal_quota(db: AsyncSession, org_id: uuid.UUID | None) -> None:
    if org_id is None:
        return
    await db.execute(
        update(License)
        .where(License.org_id == org_id, License.proposals_used > 0)
        .values(proposals_used=License.proposals_used - 1)
        .execution_options(synchronize_session="fetch")
    )


def feature_gate(feature_key: str):

    async def _dep(
        request: Request,
        user: CurrentUser = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> None:
        ent = await require_feature(db, user.org_id, feature_key, user.role)
        request.state.entitlement = ent

    return _dep
