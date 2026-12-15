"""جداسازی سازمان‌ها در خود پایگاه‌داده (RLS) — حالت‌ها و قواعد در app/core/rls_ctx.py شرح داده شده‌اند."""
from __future__ import annotations

import contextlib
from typing import Any

from sqlalchemy import event, text
from sqlalchemy.orm import Session

from app.core.rls_ctx import ALLOWED_ORGS_SQL, DENY, RESOLVING, SET_SQL, rls_values, route_requires_user

_KEY = "qortex_rls"          # مقدارهای فعلی زمینه برای این نشست
_MODE = "qortex_rls_mode"    # "auth": مسیر کاربر واردشده می‌خواهد (تا شناخته شود ← DENY)
_SQL = text(SET_SQL)
_ALLOWED = text(ALLOWED_ORGS_SQL)

__all__ = ["apply_rls", "resolving", "elevated", "mark_request", "rls_values"]


def _sync(db: Any) -> Any:
    return getattr(db, "sync_session", db)


async def _set(db: Any, vals: dict[str, str]) -> None:
    _sync(db).info[_KEY] = vals
    if db.in_transaction():
        await db.execute(_SQL, vals)


def mark_request(db: Any, route: Any) -> None:
    """get_db: اگر مسیر کاربر واردشده می‌خواهد، تا apply_rls فقط ردیف‌های عمومی دیده شود."""
    if route_requires_user(route):
        _sync(db).info[_MODE] = "auth"


async def resolving(db: Any) -> None:
    """آغاز get_current_user: یافتن کاربر، کلید API و عضویت‌ها پیش از محدود شدن."""
    await _set(db, dict(RESOLVING))


async def apply_rls(db: Any, org_id: Any, user_id: Any, role: str) -> None:
    if role == "super_admin":
        await _set(db, rls_values(org_id, user_id, role))
        return
    await resolving(db)
    rows = (await db.execute(_ALLOWED, {"uid": str(user_id)})).scalars().all()
    await _set(db, rls_values(org_id, user_id, role, rows))


@contextlib.asynccontextmanager
async def elevated(db: Any):
    """فقط برای جست‌وجو با یک رازِ یک‌بارمصرف (مثل کد دعوت ناظر) که خودش مجوز است؛ پس از آن زمینهٔ قبلی برمی‌گردد."""
    prev = _sync(db).info.get(_KEY)
    await _set(db, dict(RESOLVING))
    try:
        yield
    finally:
        if prev is not None:
            await _set(db, prev)
        else:
            _sync(db).info.pop(_KEY, None)
            if db.in_transaction():
                await db.execute(_SQL, DENY if _sync(db).info.get(_MODE) == "auth" else
                                 {"org": "", "orgs": "", "uid": "", "bypass": ""})


@event.listens_for(Session, "after_begin")
def _reapply(session: Session, transaction: Any, connection: Any) -> None:
    vals = session.info.get(_KEY)
    if vals:
        connection.execute(_SQL, vals)
    elif session.info.get(_MODE) == "auth":
        connection.execute(_SQL, DENY)
