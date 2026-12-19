"""/user-mgmt/register و /user-mgmt/me/terms-acceptances — ثبت‌نام و پذیرش قوانین."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi import Depends, HTTPException, Request, status
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService
from app.core.database import get_db
from app.core.exceptions import ConflictError
from app.core.rate_limit import rate_limit
from app.core.security import (
    CurrentUser,
    create_access_token,
    create_refresh_token,
    get_current_user,
    hash_password,
    hash_token,
)
from app.models.site_content import SiteContent as SiteContentRow
from app.models.user import User
from app.models.user_management import TermsAcceptance, UserProfile
from app.schemas.user_management import RegisterRequest, RegisterResponse, TermsAcceptIn, TermsAcceptanceOut
from app.services import user_management_service as svc

from ._common import router


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(rate_limit(requests=10, window=60))])
async def register(body: RegisterRequest, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    from app.routers import password_reset as pr
    from app.routers.auth_security import require_captcha
    from app.services import phone_otp_rules as otp_rules
    # v8.3: با سرویس پیامکِ فعال، ثبت‌نام فقط با موبایلِ تأییدشده (کد پیامکی) — پیش‌تر موبایل هرگز سنجیده نمی‌شد
    gate = otp_rules.register_gate(await pr.register_phone_otp_required(db), bool(body.verification_ticket))
    if gate != "ticket":
        await require_captcha(body.captcha_token, body.captcha_answer)
    if gate == "need_ticket":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, otp_rules.MSG["need_ticket"],
                            headers={otp_rules.PHONE_OTP_HEADER: "1"})
    if gate == "ticket":
        if not body.mobile_number:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, otp_rules.MSG["need_mobile"])
        from app.routers.licensing import _consume_verified_ticket
        # در همان تراکنش ساخت حساب؛ اگر ثبت‌نام بعداً شکست بخورد، تیکت مصرف‌نشده برمی‌گردد
        if not await _consume_verified_ticket(db, body.mobile_number, "register", body.verification_ticket,
                                              commit=False):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, otp_rules.MSG["bad_ticket"])

    # v8.3.9 (ممیزی QX-SEC-13): تکراری‌بودن ایمیل یا شماره فقط پس از تیکتِ معتبر گفته می‌شود و همان تیکت مصرف
    # می‌ماند (commit پیش از ۴۰۹)؛ پس هر پرسش یک کد پیامکی تازه می‌خواهد، نه فقط یک کپچا.
    existing = await db.execute(select(User).where(func.lower(User.email) == str(body.email).lower()))
    dup = "این ایمیل قبلاً ثبت شده است" if existing.scalar_one_or_none() else None
    if dup is None and body.mobile_number:
        taken = (await db.execute(select(User.id).where(User.phone_number == body.mobile_number))).first()
        if taken:
            dup = "این شمارهٔ موبایل قبلاً برای حساب دیگری ثبت شده است"
    if dup:
        if gate == "ticket":
            await db.commit()
        raise ConflictError(dup)
    # phone_number همان ستونی است که بازیابی رمز با پیامک جست‌وجو می‌کند؛ قبلاً فقط در پروفایل می‌نشست
    user = User(email=str(body.email).lower(), hashed_password=hash_password(body.password), full_name=body.full_name,
                phone_number=body.mobile_number,
                # v8.3.1: فقط شماره‌ای که با کد پیامکی تأیید شده «تأییدشده» است (ورود و بازیابی پیامکی)
                phone_verified_at=datetime.now(UTC) if gate == "ticket" else None)
    db.add(user)
    await db.flush()

    profile = UserProfile(
        user_id=user.id, person_type=body.person_type, mobile_number=body.mobile_number,
        legal_full_name=body.legal_full_name, national_identifier=body.national_identifier,
        company_name=body.company_name, company_registration_no=body.company_registration_no,
    )
    db.add(profile)

    joined_org_id: uuid.UUID | None = None
    if body.ref_code:
        link, membership = await svc.redeem_referral_link(db, body.ref_code, user.id)
        joined_org_id = membership.org_id

    access_token = create_access_token(user.id, role=user.role)
    refresh_token = create_refresh_token(user.id)
    user.refresh_token_hash = hash_token(refresh_token)
    await db.flush()

    site_version = (
        await db.execute(select(SiteContentRow.version).limit(1))
    ).scalar_one_or_none() or 0
    # نسخهٔ قوانین از CMS سرور (terms_source)، نه از seed فرانت. نسخه‌ای که کاربر دید باید همان نسخهٔ جاری باشد؛
    # اگر سوپرادمین در فاصلهٔ بازکردن فرم تا ارسال، متن را عوض کرده باشد، پذیرش متن قدیمی ثبت نمی‌شود.
    from app.services.terms_source import load_current_terms
    cur_terms = await load_current_terms(db)
    # ثبت‌نام هرگز به‌خاطر نسخهٔ قوانین رد نمی‌شود: نسخه‌ای ثبت می‌شود که کاربر واقعاً دید. اگر در این فاصله
    # سوپرادمین متن را عوض کرده و پذیرش دوباره لازم است، کنسول پس از ورود نسخهٔ تازه را می‌خواهد.
    terms_version = body.terms_version or cur_terms["version"]
    db.add(TermsAcceptance(user_id=user.id, version=terms_version, via="register",
                           ip_address=_ip(request), user_agent=(request.headers.get("user-agent") or "")[:500]))

    await AuditService(db, request).log(
        action=AuditAction.USER_CREATED, user_id=user.id, org_id=joined_org_id,
        resource_type="user", resource_id=str(user.id),
        details={
            "via_referral": bool(body.ref_code),
            "phone_verified": gate == "ticket",
            "accepted_terms": True,
            "terms_version": terms_version,
            "terms_current": cur_terms["version"],
            "terms_source": cur_terms["source"],
            "site_content_version": site_version,
        },
    )
    return _issue_register(request, response, access_token, refresh_token, joined_org_id)


def _ip(request: Request) -> str:
    from app.core.client_ip import client_ip
    return client_ip(request)[:45]


def _issue_register(request: Request, response: Response, access: str, refresh: str, joined_org_id):
    """همان قرارداد ورود (auth._issue): در نشست مرورگر (X-Session-Mode: cookie) refresh فقط در کوکی
    HttpOnly می‌نشیند و در بدنه نمی‌آید. قبلاً ثبت‌نام آن را در بدنه می‌داد و فرانت در localStorage
    می‌گذاشت — همان جایی که اسکریپتِ تزریق‌شده می‌خواند."""
    from app.routers.auth import RT_COOKIE, RT_PATH, _cookie_mode, _secure_cookie
    if not _cookie_mode(request):
        return RegisterResponse(access_token=access, refresh_token=refresh, joined_org_id=joined_org_id)
    from app.core.config import settings as _s
    response.set_cookie(RT_COOKIE, refresh, max_age=_s.refresh_token_expire_days * 86400, path=RT_PATH,
                        httponly=True, secure=_secure_cookie(request), samesite="strict")
    return RegisterResponse(access_token=access, refresh_token="", joined_org_id=joined_org_id)


@router.get("/me/terms-acceptances", response_model=list[TermsAcceptanceOut])
async def my_terms_acceptances(user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(TermsAcceptance).where(TermsAcceptance.user_id == user.user_id)
                             .order_by(TermsAcceptance.accepted_at))).scalars().all()
    return [TermsAcceptanceOut(version=r.version, terms_id=r.terms_id, via=r.via, accepted_at=r.accepted_at) for r in rows]


@router.post("/me/terms-acceptances", response_model=TermsAcceptanceOut, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(rate_limit(requests=20, window=60))])
async def accept_terms(body: TermsAcceptIn, request: Request, user: CurrentUser = Depends(get_current_user),
                       db: AsyncSession = Depends(get_db)):
    """پذیرش (دوبارهٔ) نسخهٔ جاری قوانین — تکراری بودنش خطا نیست و همان ردیف قبلی برمی‌گردد.
    فقط نسخهٔ جاریِ CMS پذیرفته می‌شود؛ نسخهٔ دیگر (seed قدیمی فرانت یا متنی که در این فاصله عوض شده) 409."""
    from app.services.terms_source import load_current_terms
    cur_terms = await load_current_terms(db)
    if body.version != cur_terms["version"]:
        raise ConflictError(f"نسخهٔ جاری قوانین «{cur_terms['version']}» است، نه «{body.version}»؛ صفحه را تازه کنید.")
    row = (await db.execute(select(TermsAcceptance).where(TermsAcceptance.user_id == user.user_id,
                                                          TermsAcceptance.version == body.version))).scalar_one_or_none()
    if row is None:
        from sqlalchemy.exc import IntegrityError
        row = TermsAcceptance(user_id=user.user_id, version=body.version, terms_id=body.terms_id, via="console",
                              ip_address=_ip(request), user_agent=(request.headers.get("user-agent") or "")[:500])
        db.add(row)
        try:
            await db.flush()
        except IntegrityError:  # دو کلیک هم‌زمان — ردیف را درخواست دیگر ساخته است
            await db.rollback()
            row = (await db.execute(select(TermsAcceptance).where(TermsAcceptance.user_id == user.user_id,
                                                                  TermsAcceptance.version == body.version))).scalar_one()
            return TermsAcceptanceOut(version=row.version, terms_id=row.terms_id, via=row.via, accepted_at=row.accepted_at)
        await AuditService(db, request).log("terms.accepted", user_id=user.user_id, org_id=user.org_id,
                                            resource_type="terms", resource_id=body.version,
                                            details={"version": body.version, "terms_id": body.terms_id})
        await db.commit()
        await db.refresh(row)
    return TermsAcceptanceOut(version=row.version, terms_id=row.terms_id, via=row.via, accepted_at=row.accepted_at)
