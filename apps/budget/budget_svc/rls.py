from __future__ import annotations

from typing import Any

from sqlalchemy import event, text
from sqlalchemy.orm import Session

_KEY = "qortex_rls_org"
_SQL = text("SELECT set_config('qortex.org_id', :org, true)")


async def apply_rls(db: Any, org_id: Any) -> None:
    sync = getattr(db, "sync_session", db)
    if not org_id:
        sync.info.pop(_KEY, None)
        return
    sync.info[_KEY] = str(org_id)
    if db.in_transaction():
        await db.execute(_SQL, {"org": str(org_id)})


@event.listens_for(Session, "after_begin")
def _reapply(session: Session, transaction: Any, connection: Any) -> None:
    org = session.info.get(_KEY)
    if org:
        connection.execute(_SQL, {"org": org})
