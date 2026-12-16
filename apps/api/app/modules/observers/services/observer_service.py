
from __future__ import annotations

import json
import secrets
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.models.licensing import SMSProviderConfig
from app.modules.observers.models.observer import ProposalObserver
from app.modules.observers.repositories import observer_repository as repo
from app.modules.proposals.models.proposal import Proposal


def _gen_invite_code() -> str:
    # v8.3.9: ۶۴ بیت (پیش‌تر ۳۲) — کد حالا از هر سازمانی پذیرفته می‌شود؛ حدس زدنش باید عملاً ناممکن باشد.
    # ۴ + ۱۶ = ۲۰ نویسه، همان سقف ستون invite_code.
    return "OBS-" + secrets.token_hex(8).upper()


async def invite_observer(
    db: AsyncSession, *, proposal_id: uuid.UUID, org_id: uuid.UUID, invited_by_user_id: uuid.UUID,
    contact_email: str | None, contact_phone: str | None,
) -> ProposalObserver:
    if not contact_email and not contact_phone:
        raise ValidationError("ایمیل یا شماره موبایل ناظر را وارد کنید")

    proposal = await repo.get_proposal(db, proposal_id)
    if proposal is None or proposal.org_id != org_id:
        raise NotFoundError("پروپوزال یافت نشد")

    if await repo.find_open_invite(db, proposal_id=proposal_id, contact_email=contact_email, contact_phone=contact_phone):
        raise ConflictError("یک دعوتِ فعال/معلق برای همین مخاطب روی این پروپوزال از قبل هست")

    invite = ProposalObserver(
        proposal_id=proposal_id, org_id=org_id, invited_by_user_id=invited_by_user_id,
        contact_email=contact_email, contact_phone=contact_phone,
        invite_code=_gen_invite_code(), status="pending",
    )
    repo.add(db, invite)
    await db.flush()

    await _send_invite(db, invite, proposal_title=proposal.title)
    return invite


async def _send_invite(db: AsyncSession, invite: ProposalObserver, *, proposal_title: str) -> None:
    message = (
        f"شما به‌عنوان ناظر برای بررسیِ طرح «{proposal_title}» در Qortex دعوت شدید.\n"
        f"برای دسترسی، ثبت‌نام/ورود کنید و این کد پروژه را بزنید: {invite.invite_code}"
    )
    if invite.contact_email:
        try:
            from app.tasks import send_email_task
            import html as _html   # v8.4.0: عنوان طرح با گریز HTML در ایمیل (پیش‌تر خام)
            send_email_task.delay(invite.contact_email, "دعوت به نظارت بر طرح — Qortex",
                                  _html.escape(message).replace("\n", "<br>"))
        except Exception:
            pass
    if invite.contact_phone:
        try:
            from app.core.crypto import decrypt_sensitive_data
            from app.services.gateway_adapters import send_sms
            result = await db.execute(select(SMSProviderConfig).where(SMSProviderConfig.is_active == True))
            cfg_row = result.scalars().first()
            if cfg_row:
                from app.services.gateway_presets import live_config
                # v8.3: همیشه سرویس واقعی (بدون حالت آزمایشی)؛ requests همگام در نخ جدا تا event loop قفل نشود
                config = live_config(json.loads(decrypt_sensitive_data(cfg_row.config_encrypted)), "sms")
                import asyncio
                await asyncio.to_thread(send_sms, config, invite.contact_phone, message)
        except Exception:
            pass


async def redeem_invite(db: AsyncSession, *, code: str, user_id: uuid.UUID) -> ProposalObserver:
    # v8.3.9: ناظر معمولاً از سازمان دیگری است و ردیف دعوت (هنوز بی user_id) در RLS برایش دیده نمی‌شد —
    # فعال‌سازی همیشه «کد نامعتبر» می‌داد. خودِ کد یک‌بارمصرف مجوز است؛ فقط همین جست‌وجو و همین به‌روزرسانی
    # با دسترسی بالاتر انجام می‌شود و پس از آن زمینهٔ کاربر برمی‌گردد.
    from app.core.rls import elevated
    async with elevated(db):
        invite = await repo.get_by_code(db, code)
        if invite is None:
            raise NotFoundError("کدِ دعوت نامعتبر است")
        if invite.status != "pending":
            raise ValidationError(f"این دعوت در وضعیت '{invite.status}' است، دیگر قابل‌فعال‌سازی نیست")

        invite.user_id = user_id
        invite.status = "active"
        invite.activated_at = datetime.now(UTC)
        await db.flush()
    return invite


async def revoke_observer(db: AsyncSession, *, observer_id: uuid.UUID, actor_user_id: uuid.UUID) -> ProposalObserver:
    observer = await repo.get(db, observer_id)
    if observer is None:
        raise NotFoundError("ناظر یافت نشد")
    if observer.status == "revoked":
        raise ValidationError("این ناظر از قبل غیرفعال است")

    observer.status = "revoked"
    observer.revoked_at = datetime.now(UTC)
    observer.revoked_by_user_id = actor_user_id
    await db.flush()
    return observer


async def has_active_observer_access(db: AsyncSession, *, user_id: uuid.UUID, proposal_id: uuid.UUID) -> bool:
    return await repo.has_active(db, user_id=user_id, proposal_id=proposal_id)


async def list_observers_for_proposal(db: AsyncSession, proposal_id: uuid.UUID) -> list[ProposalObserver]:
    return await repo.list_for_proposal(db, proposal_id)


# ── Used by the controller (restructure phase 4: no queries in the controller) ──
async def get_proposal_for(db: AsyncSession, proposal_id: uuid.UUID, *, is_super_admin: bool, org_id: uuid.UUID | None) -> Proposal:
    """The proposal if it exists and is in the caller's organization (super admin: any); otherwise NotFoundError."""
    proposal = await repo.get_proposal(db, proposal_id)
    if proposal is None or not (is_super_admin or (proposal.org_id is not None and proposal.org_id == org_id)):
        raise NotFoundError("پروپوزال یافت نشد")
    return proposal


async def get_observer(db: AsyncSession, observer_id: uuid.UUID) -> ProposalObserver:
    row = await repo.get(db, observer_id)
    if row is None:
        raise NotFoundError("ناظر یافت نشد")
    return row
