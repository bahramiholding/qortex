
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.models.org_hierarchy import OrgHierarchyLink
from app.models.user import Organization
from app.services.user_management_service import is_org_admin


async def _require_org_admin_or_super(db: AsyncSession, *, user_role: str, user_id: uuid.UUID, org_id: uuid.UUID) -> None:
    if user_role == "super_admin":
        return
    if not await is_org_admin(db, user_id, org_id):
        raise ForbiddenError("فقط مدیر سازمان یا سوپرادمین اجازهٔ این عملیات را دارد")


async def _forbid_cycle(db: AsyncSession, parent_id: uuid.UUID, child_id: uuid.UUID) -> None:
    """v8.4.1: پیوند «parent ← child» نباید حلقه بسازد (services/org_hierarchy_rules.py). جدول پیوندها برای همه
    دیدنی است (مهاجرت 038)، پس پیمایش بالادست‌ها زیر RLS هم کامل است."""
    from app.services import org_hierarchy_rules as rules
    ancestors = await get_ancestor_org_ids(db, parent_id)
    if rules.link_creates_cycle(parent_id, child_id, ancestors):
        raise ValidationError(rules.CYCLE_FORBIDDEN)


async def _forbid_deep_or_long_cycle(db: AsyncSession, parent_id: uuid.UUID, child_id: uuid.UUID) -> None:
    """v8.4.2 (I02): حلقه روی کل گراف (نه فقط ۱۰ سطح) و سقف صریح ۱۰ سطح — org_hierarchy_rules.link_problem."""
    from app.services import org_hierarchy_rules as rules
    edges = (await db.execute(
        select(OrgHierarchyLink.parent_org_id, OrgHierarchyLink.child_org_id).where(OrgHierarchyLink.status == "accepted")
    )).all()
    problem = rules.link_problem([(p, c) for p, c in edges], parent_id, child_id)
    if problem:
        raise ValidationError(problem)


async def request_link(
    db: AsyncSession, *, requester_org_id: uuid.UUID, requester_user_id: uuid.UUID,
    requester_user_role: str, target_org_id: uuid.UUID, direction: str,
) -> OrgHierarchyLink:
    if direction not in ("i_am_parent", "i_am_child"):
        raise ValidationError("direction باید 'i_am_parent' یا 'i_am_child' باشد")
    if requester_org_id == target_org_id:
        raise ValidationError("سازمان نمی‌تواند با خودش رابطهٔ سلسله‌مراتبی بسازد")

    await _require_org_admin_or_super(db, user_role=requester_user_role, user_id=requester_user_id, org_id=requester_org_id)

    target = await db.get(Organization, target_org_id)
    if target is None:
        raise NotFoundError("سازمانِ مقصد با این شناسه یافت نشد — لطفاً ID را بررسی کنید")

    parent_id, child_id = (requester_org_id, target_org_id) if direction == "i_am_parent" else (target_org_id, requester_org_id)

    existing = await db.execute(
        select(OrgHierarchyLink).where(
            OrgHierarchyLink.parent_org_id == parent_id,
            OrgHierarchyLink.child_org_id == child_id,
            OrgHierarchyLink.status.in_(["pending", "accepted"]),
        )
    )
    if existing.scalar_one_or_none():
        raise ConflictError("یک رابطهٔ معلق یا تأییدشده بین این دو سازمان از قبل وجود دارد")
    await _forbid_cycle(db, parent_id, child_id)   # v8.4.1
    await _forbid_deep_or_long_cycle(db, parent_id, child_id)   # v8.4.2

    link = OrgHierarchyLink(
        parent_org_id=parent_id, child_org_id=child_id, status="pending",
        requested_by_org_id=requester_org_id, requested_by_user_id=requester_user_id,
    )
    db.add(link)
    await db.flush()
    return link


async def respond_link(
    db: AsyncSession, *, link_id: uuid.UUID, responder_user_id: uuid.UUID,
    responder_user_role: str, responder_org_id: uuid.UUID, accept: bool,
) -> OrgHierarchyLink:
    link = await db.get(OrgHierarchyLink, link_id)
    if link is None:
        raise NotFoundError("درخواست یافت نشد")
    if link.status != "pending":
        raise ValidationError(f"این درخواست در وضعیت '{link.status}' است، دیگر قابل‌پاسخ‌دادن نیست")

    other_side_org_id = link.child_org_id if link.requested_by_org_id == link.parent_org_id else link.parent_org_id
    if responder_org_id != other_side_org_id:
        raise ForbiddenError("فقط سازمانِ طرف مقابلِ این درخواست می‌تواند پاسخ دهد")

    await _require_org_admin_or_super(db, user_role=responder_user_role, user_id=responder_user_id, org_id=responder_org_id)
    if accept:   # v8.4.1: از زمان درخواست ممکن است پیوند دیگری پذیرفته شده باشد که این یکی را حلقه کند
        await _forbid_cycle(db, link.parent_org_id, link.child_org_id)
        await _forbid_deep_or_long_cycle(db, link.parent_org_id, link.child_org_id)   # v8.4.2

    link.status = "accepted" if accept else "rejected"
    link.responded_by_user_id = responder_user_id
    link.responded_at = datetime.now(UTC)
    await db.flush()
    return link


async def dissolve_link(
    db: AsyncSession, *, link_id: uuid.UUID, user_id: uuid.UUID, user_role: str, org_id: uuid.UUID,
) -> OrgHierarchyLink:
    link = await db.get(OrgHierarchyLink, link_id)
    if link is None:
        raise NotFoundError("رابطه یافت نشد")
    if link.status != "accepted":
        raise ValidationError("فقط رابطهٔ تأییدشده قابل‌فسخ است")
    if org_id not in (link.parent_org_id, link.child_org_id):
        raise ForbiddenError("این رابطه به سازمان شما مربوط نیست")

    await _require_org_admin_or_super(db, user_role=user_role, user_id=user_id, org_id=org_id)

    link.status = "dissolved"
    link.dissolved_by_user_id = user_id
    link.dissolved_at = datetime.now(UTC)
    await db.flush()
    return link


async def list_links_for_org(db: AsyncSession, org_id: uuid.UUID) -> dict:
    result = await db.execute(
        select(OrgHierarchyLink).where(
            or_(OrgHierarchyLink.parent_org_id == org_id, OrgHierarchyLink.child_org_id == org_id)
        ).order_by(OrgHierarchyLink.created_at.desc())
    )
    links = result.scalars().all()
    pending_incoming = [l for l in links if l.status == "pending" and l.requested_by_org_id != org_id]
    pending_outgoing = [l for l in links if l.status == "pending" and l.requested_by_org_id == org_id]
    accepted_as_parent = [l for l in links if l.status == "accepted" and l.parent_org_id == org_id]
    accepted_as_child = [l for l in links if l.status == "accepted" and l.child_org_id == org_id]
    return {
        "pending_incoming": pending_incoming, "pending_outgoing": pending_outgoing,
        "accepted_as_parent": accepted_as_parent, "accepted_as_child": accepted_as_child,
    }


async def get_descendant_org_ids(db: AsyncSession, org_id: uuid.UUID, *, max_depth: int = 10) -> list[uuid.UUID]:
    visited: set[uuid.UUID] = set()
    frontier = [org_id]
    for _ in range(max_depth):
        if not frontier:
            break
        result = await db.execute(
            select(OrgHierarchyLink.child_org_id).where(
                OrgHierarchyLink.parent_org_id.in_(frontier), OrgHierarchyLink.status == "accepted"
            )
        )
        children = [row[0] for row in result.all() if row[0] not in visited]
        visited.update(children)
        frontier = children
    return list(visited)


async def get_ancestor_org_ids(db: AsyncSession, org_id: uuid.UUID, *, max_depth: int = 10) -> list[uuid.UUID]:
    visited: set[uuid.UUID] = set()
    frontier = [org_id]
    for _ in range(max_depth):
        if not frontier:
            break
        result = await db.execute(
            select(OrgHierarchyLink.parent_org_id).where(
                OrgHierarchyLink.child_org_id.in_(frontier), OrgHierarchyLink.status == "accepted"
            )
        )
        parents = [row[0] for row in result.all() if row[0] not in visited]
        visited.update(parents)
        frontier = parents
    return list(visited)
