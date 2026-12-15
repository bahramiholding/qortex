
from __future__ import annotations

import asyncio
import re
import sys

from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from budget_svc.config import settings


async def main() -> int:
    import os
    url = make_url(os.environ.get("BUDGET_MIGRATION_DATABASE_URL") or settings.database_url)
    name = url.database or ""
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", name):
        print(f"نام پایگاه داده نامعتبر: {name!r}", file=sys.stderr)
        return 1
    admin = create_async_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    async with admin.connect() as c:
        exists = (await c.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": name})).first()
        if not exists:
            await c.execute(text(f'CREATE DATABASE "{name}"'))
            print(f"پایگاه دادهٔ {name} ساخته شد")
    await admin.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
