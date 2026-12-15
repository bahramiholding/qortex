from __future__ import annotations
import asyncio
from logging.config import fileConfig
from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine
from app.core.config import settings
from app.core.database import Base
from app.models import import_all_models
import_all_models()

config = context.config
import os
MIGRATION_URL = os.environ.get("MIGRATION_DATABASE_URL") or settings.database_url
config.set_main_option("sqlalchemy.url", MIGRATION_URL.replace("%", "%%"))
if config.config_file_name is not None:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata


from app.core.migration_policy import compare_server_default, include_object


def do_run_migrations(connection):
    context.configure(connection=connection, target_metadata=target_metadata,
                      compare_type=True, compare_server_default=compare_server_default,
                      include_object=include_object)
    with context.begin_transaction():
        context.run_migrations()

async def run_async_migrations():
    eng = create_async_engine(MIGRATION_URL)
    async with eng.begin() as conn:
        await conn.run_sync(do_run_migrations)
    await eng.dispose()

def run_migrations_online():
    asyncio.run(run_async_migrations())

def run_migrations_offline():
    context.configure(url=MIGRATION_URL, target_metadata=target_metadata,
                      literal_binds=True, compare_type=True, include_object=include_object)
    with context.begin_transaction():
        context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
