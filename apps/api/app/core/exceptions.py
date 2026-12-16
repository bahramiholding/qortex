
from fastapi import HTTPException, status


class QortexException(HTTPException):
    pass


class NotFoundError(QortexException):
    def __init__(self, resource: str = "مورد"):
        full = any(w in resource for w in ("یافت نشد", "پیدا نشد", "نیست", "ندارد", "نیستید")) or resource.rstrip().endswith((".", "؛"))
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=resource if full else f"{resource} یافت نشد",
        )


class ForbiddenError(QortexException):
    def __init__(self, detail: str = "دسترسی کافی ندارید"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
        )


class ConflictError(QortexException):
    def __init__(self, detail: str = "این مورد قبلاً وجود دارد"):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
        )


class ValidationError(QortexException):
    def __init__(self, detail: str):
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=detail,
        )


class LockedError(QortexException):
    def __init__(self, detail: str = "این مورد در حال ویرایش توسط کاربر دیگری است"):
        super().__init__(
            status_code=status.HTTP_423_LOCKED,
            detail=detail,
        )


class LicenseError(QortexException):
    def __init__(self, detail: str = "لایسنس شما اجازه این عملیات را نمی‌دهد"):
        super().__init__(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=detail,
        )


class ServiceUnavailableError(QortexException):
    def __init__(self, service: str = "سرویس"):
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"سرویس {service} در دسترس نیست، بعداً تلاش کنید",
        )

async def ensure_org_exists(db, org_id) -> None:
    from sqlalchemy import select

    from app.models.user import Organization

    found = await db.execute(select(Organization.id).where(Organization.id == org_id))
    if found.scalar_one_or_none() is None:
        raise NotFoundError("سازمان")
