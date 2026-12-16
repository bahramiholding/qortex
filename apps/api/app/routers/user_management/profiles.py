"""/user-mgmt/me/profile، /me/avatar، /users/{id}/avatar و /users/{id}/profile — پروفایل و عکس."""
from __future__ import annotations

import pathlib
import uuid
from datetime import UTC, datetime

from fastapi import Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService
from app.core.database import get_db
from app.core.exceptions import ConflictError, ForbiddenError, ValidationError
from app.core.security import CurrentUser, get_current_user
from app.core.upload_limits import profile as _upload_profile, validate as validate_upload_kind
from app.models.user import User
from app.models.user_management import PERSON_TYPES, UserProfile
from app.schemas.user_management import ProfileOut, ProfileUpdate
from app.services.storage_service import storage_service

from ._common import _admin_orgs_over, _get_or_create_profile, _get_user_or_404, _shares_org, logger, router


@router.get("/me/profile", response_model=ProfileOut)
async def get_my_profile(user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    u = await _get_user_or_404(db, user.user_id)
    profile = await _get_or_create_profile(db, user.user_id)
    return ProfileOut(
        user_id=u.id, email=u.email, full_name=u.full_name, role=u.role, is_active=u.is_active,
        person_type=profile.person_type, mobile_number=profile.mobile_number,
        phone_verified=bool(u.phone_verified_at) and profile.mobile_number == u.phone_number,
        legal_full_name=profile.legal_full_name, national_identifier=profile.national_identifier,
        company_name=profile.company_name, company_registration_no=profile.company_registration_no,
        bio=profile.bio, avatar_storage_key=profile.avatar_storage_key,
    )


@router.patch("/me/profile", response_model=ProfileOut)
async def update_my_profile(
    body: ProfileUpdate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    return await _apply_profile_update(db, request, user.user_id, body, actor_id=user.user_id,
                                       actor_is_super=user.role == "super_admin")


_AVATAR_PROFILE = _upload_profile("avatar")


AVATAR_TYPES = _AVATAR_PROFILE.types


AVATAR_MAX_BYTES = _AVATAR_PROFILE.max_bytes


@router.post("/me/avatar", response_model=ProfileOut)
async def upload_my_avatar(
    request: Request,
    file: UploadFile = File(...),
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    mime = (file.content_type or "").lower()
    filename = file.filename or "avatar"

    content = await file.read()
    err = validate_upload_kind(content, mime, filename, "avatar")
    if err:
        status = 413 if "حجم" in err else 415 if "فرمت" in err else 400
        raise HTTPException(status_code=status, detail=err)

    scope = str(user.org_id) if user.org_id else f"user-{user.user_id}"
    result = await storage_service.upload(
        content=content,
        original_filename=filename,
        mime_type=mime,
        org_id=scope,
        kind="avatar",
    )

    profile = await _get_or_create_profile(db, user.user_id)
    old_key = profile.avatar_storage_key
    profile.avatar_storage_key = result["storage_key"]
    await db.commit()

    if old_key and old_key != result["storage_key"]:
        try:
            await storage_service.delete(old_key)
        except Exception:
            logger.warning("پاک‌کردن آواتار قبلی ناموفق بود", extra={"key": old_key})

    await AuditService(db).log(
        AuditAction.USER_UPDATED,
        user_id=user.user_id, org_id=user.org_id,
        resource_type="user_profile", resource_id=str(user.user_id),
        details={"avatar": "uploaded", "size": len(content)},
    )
    await db.commit()

    u = await _get_user_or_404(db, user.user_id)
    return ProfileOut(
        user_id=u.id, email=u.email, full_name=u.full_name, role=u.role, is_active=u.is_active,
        person_type=profile.person_type, mobile_number=profile.mobile_number,
        phone_verified=bool(u.phone_verified_at) and profile.mobile_number == u.phone_number,
        legal_full_name=profile.legal_full_name, national_identifier=profile.national_identifier,
        company_name=profile.company_name, company_registration_no=profile.company_registration_no,
        bio=profile.bio, avatar_storage_key=profile.avatar_storage_key,
    )


@router.delete("/me/avatar", status_code=204)
async def delete_my_avatar(
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    profile = await _get_or_create_profile(db, user.user_id)
    key = profile.avatar_storage_key
    profile.avatar_storage_key = None
    await db.commit()
    if key:
        try:
            await storage_service.delete(key)
        except Exception:
            logger.warning("پاک‌کردن فایل آواتار ناموفق بود", extra={"key": key})
    return Response(status_code=204)


@router.get("/users/{user_id}/avatar")
async def get_user_avatar(
    user_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not await _shares_org(db, user, user_id):
        return Response(status_code=204)  # عکس کاربرِ سازمان دیگر دیده نمی‌شود
    profile = await db.get(UserProfile, user_id)
    if not profile or not profile.avatar_storage_key:
        return Response(status_code=204)
    try:
        content = await storage_service.download(profile.avatar_storage_key)
    except FileNotFoundError:
        profile.avatar_storage_key = None
        await db.commit()
        return Response(status_code=204)

    ext = pathlib.PurePath(profile.avatar_storage_key).suffix.lower()
    mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}.get(ext, "image/jpeg")
    return Response(
        content=content, media_type=mime,
        headers={"Cache-Control": "private, max-age=300"},
    )


@router.patch("/users/{user_id}/profile", response_model=ProfileOut)
async def update_user_profile(
    user_id: uuid.UUID, body: ProfileUpdate, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    if user.role != "super_admin" and user.user_id != user_id:
        # قبلاً مجوز users.manage در هر سازمانی برای ویرایش پروفایل «هر» کاربری در کل پلتفرم کافی بود
        if not await _admin_orgs_over(db, user, user_id):
            raise ForbiddenError("شما به ویرایش این کاربر دسترسی ندارید")
    return await _apply_profile_update(db, request, user_id, body, actor_id=user.user_id,
                                       actor_is_super=user.role == "super_admin")


async def _apply_profile_update(db, request, target_user_id, body: ProfileUpdate, actor_id,
                                actor_is_super: bool = False) -> ProfileOut:
    u = await _get_user_or_404(db, target_user_id)
    profile = await _get_or_create_profile(db, target_user_id)
    if body.full_name is not None:
        u.full_name = body.full_name
    ticket = body.phone_verification_ticket
    if body.mobile_number is not None and (body.mobile_number != u.phone_number or ticket):
        # v8.3.1: شماره فقط با کد پیامکیِ خود کاربر «تأییدشده» می‌شود؛ مدیر سازمان دیگر شمارهٔ عضو را عوض نمی‌کند
        # (با ورود پیامکی، شمارهٔ خودش را روی حساب عضو می‌گذاشت و وارد حساب او می‌شد).
        from app.routers import password_reset as pr
        from app.services import phone_otp_rules as otp_rules
        gate = otp_rules.phone_change_gate(actor_id == target_user_id, actor_is_super,
                                           await pr._sms_ready(db), bool(ticket))
        if gate == "forbidden":
            raise ForbiddenError(otp_rules.MSG["phone_change_forbidden"])
        if gate == "need_ticket":
            raise HTTPException(status.HTTP_400_BAD_REQUEST, otp_rules.MSG["need_phone_ticket"],
                                headers={otp_rules.PHONE_OTP_HEADER: "1"})
        # v8.3.11: شماره در کل سامانه یکتاست؛ بررسی باید حساب‌های سازمان‌های دیگر را هم ببیند (RLS users)
        from app.core.rls import elevated
        async with elevated(db):
            taken = (await db.execute(select(User.id).where(User.phone_number == body.mobile_number,
                                                               User.id != u.id))).first()
        if taken:
            raise ConflictError("این شمارهٔ موبایل قبلاً برای حساب دیگری ثبت شده است")
        if gate == "verified":
            from app.routers.licensing import _consume_verified_ticket
            if not await _consume_verified_ticket(db, body.mobile_number, "phone_change", ticket, commit=False):
                raise HTTPException(status.HTTP_400_BAD_REQUEST, otp_rules.MSG["bad_ticket"])
            u.phone_verified_at = datetime.now(UTC)
        else:
            u.phone_verified_at = None
        u.phone_number = body.mobile_number
    if body.person_type is not None and body.person_type not in PERSON_TYPES:
        raise ValidationError(f"person_type باید یکی از {PERSON_TYPES} باشد")
    for field in ("person_type", "mobile_number", "legal_full_name", "national_identifier",
                  "company_name", "company_registration_no", "bio"):
        val = getattr(body, field)
        if val is not None:
            setattr(profile, field, val)
    await db.flush()
    await AuditService(db, request).log(
        action=AuditAction.USER_UPDATED, user_id=actor_id, resource_type="user", resource_id=str(target_user_id),
    )
    return ProfileOut(
        user_id=u.id, email=u.email, full_name=u.full_name, role=u.role, is_active=u.is_active,
        person_type=profile.person_type, mobile_number=profile.mobile_number,
        phone_verified=bool(u.phone_verified_at) and profile.mobile_number == u.phone_number,
        legal_full_name=profile.legal_full_name, national_identifier=profile.national_identifier,
        company_name=profile.company_name, company_registration_no=profile.company_registration_no,
        bio=profile.bio, avatar_storage_key=profile.avatar_storage_key,
    )
