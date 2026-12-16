
from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from fastapi import Request

from app.core.config import settings


class Base(DeclarativeBase):
    pass


def _create_engine():
    kwargs = {
        "echo": settings.debug,
        "pool_pre_ping": True,
        "pool_size": settings.database_pool_size,
        "max_overflow": settings.database_max_overflow,
    }

    import os as _os
    # کارگر Celery هر کار را در یک event loop تازه اجرا می‌کند (app/tasks.py › _run_async)؛
    # اتصال‌های asyncpgِ استخر به loop قبلی بسته‌اند و کار دوم با «attached to a different loop» می‌افتاد.
    if _os.environ.get("DB_NULLPOOL", "").lower() in ("1", "true", "yes") or (
            settings.app_env == "development" and "pytest" in __import__("sys").modules):
        kwargs["poolclass"] = NullPool
        kwargs.pop("pool_size", None)
        kwargs.pop("max_overflow", None)

    return create_async_engine(settings.database_url, **kwargs)


engine = _create_engine()

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


async def get_db(request: Request = None) -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        if request is not None:
            # v8.3.9: مسیری که کاربر واردشده می‌خواهد تا شناخته شدن کاربر هیچ دادهٔ سازمانی نمی‌بیند (RLS بسته)
            from app.core.rls import mark_request
            mark_request(session, request.scope.get("route"))
        try:
            yield session
            if request is not None:
                from app.core.activity import record_activity
                await record_activity(session, request)
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def init_db() -> None:
    async with engine.begin() as conn:
        if settings.app_env == "development":
            await conn.run_sync(Base.metadata.create_all)

        await conn.execute(text("SELECT 1"))


async def close_db() -> None:
    await engine.dispose()
