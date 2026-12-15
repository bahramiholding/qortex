
import asyncio
import os
import sys
from logging.config import fileConfig
from pathlib import Path

# v8.2: ریشهٔ سرویس (پوشهٔ والدِ alembic/ — در کانتینر /app) همیشه در مسیر import باشد،
# مستقل از اینکه alembic از کجا و چگونه اجرا شود (اسکریپت alembic، python -m alembic، cwd دیگر).
_SERVICE_ROOT = str(Path(__file__).resolve().parents[1])
if _SERVICE_ROOT not in sys.path:
    sys.path.insert(0, _SERVICE_ROOT)

from alembic import context  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402

from budget_svc import models  # noqa: E402,F401
from budget_svc.config import settings
from budget_svc.db import Base

config = context.config
if config.config_file_name:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata
VERSION_TABLE = config.get_main_option("version_table") or "budget_alembic_version"


def _url() -> str:
    return (os.environ.get("BUDGET_MIGRATION_DATABASE_URL") or os.environ.get("BUDGET_DATABASE_URL")
            or settings.database_url)


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True,
                      version_table=VERSION_TABLE)
    with context.begin_transaction():
        context.run_migrations()


def _do_run(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata,
                      version_table=VERSION_TABLE, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    engine = create_async_engine(_url())
    async with engine.connect() as conn:
        await conn.run_sync(_do_run)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
