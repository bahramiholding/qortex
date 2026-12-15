
from __future__ import annotations

import argparse
import asyncio
import sys
import uuid

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.licensing import License
from app.models import user, user_management  # noqa: F401 — ثبت مدل‌ها در metadata

KEY = "budget"


async def _run(org_id: uuid.UUID, revoke: bool) -> int:
    async with AsyncSessionLocal() as db:
        lic = (await db.execute(
            select(License).where(License.org_id == org_id, License.status == "active")
            .order_by(License.expires_at.desc()).limit(1)
        )).scalar_one_or_none()
        if lic is None:
            print("این سازمان لایسنس فعالی ندارد؛ اول لایسنس بدهید.", file=sys.stderr)
            return 1
        feats = set(lic.extra_features or [])
        if revoke:
            feats.discard(KEY)
        else:
            feats.add(KEY)
        lic.extra_features = sorted(feats)
        await db.commit()
        print(f"لایسنس {lic.id}: بودجه {'غیرفعال' if revoke else 'فعال'} شد.")
        return 0


def main() -> None:
    ap = argparse.ArgumentParser(description="فعال‌سازی ماژول بودجه برای یک سازمان")
    ap.add_argument("--org", required=True, type=uuid.UUID)
    ap.add_argument("--revoke", action="store_true")
    a = ap.parse_args()
    sys.exit(asyncio.run(_run(a.org, a.revoke)))


if __name__ == "__main__":
    main()
