
from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from typing import Any

from app.core.celery_app import celery_app

logger = logging.getLogger(__name__)


def _run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(
    bind=True,
    name="app.tasks.calculate_proposal_task",
    max_retries=3,
    default_retry_delay=10,
)
def calculate_proposal_task(self, proposal_id: str) -> dict[str, Any]:
    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.models.proposal import Proposal
        from app.routers.proposals import _build_engine
        from datetime import UTC, datetime
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
            proposal = result.scalar_one_or_none()
            if not proposal:
                return {"error": "proposal not found"}

            engine = _build_engine(proposal)
            calc_result = engine.calculate()
            kpis = calc_result["kpis"]

            proposal.kpi_npv = kpis.get("npv")
            proposal.kpi_irr = kpis.get("irr")
            proposal.kpi_payback = kpis.get("payback_period_years")
            proposal.kpi_total_investment = kpis.get("total_investment")
            proposal.kpi_ror = kpis.get("ror")
            proposal.calculation_result = calc_result
            proposal.calculated_at = datetime.now(UTC)
            await db.commit()

            return {"status": "done", "proposal_id": proposal_id}

    try:
        return _run_async(_run())
    except Exception as exc:
        logger.error(f"calculate_proposal_task failed: {exc}")
        raise self.retry(exc=exc)


@celery_app.task(
    bind=True,
    name="app.tasks.run_ai_analysis_task",
    max_retries=2,
    default_retry_delay=30,
)
def run_ai_analysis_task(
    self,
    proposal_id: str,
    analysis_type: str = "full_report",
) -> dict[str, Any]:
    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.models.proposal import Proposal
        from app.services.ai_service import AIAnalysisRequest, AnalysisType, ai_service
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            result = await db.execute(select(Proposal).where(Proposal.id == proposal_id))
            proposal = result.scalar_one_or_none()
            if not proposal or not proposal.calculation_result:
                return {"error": "proposal not ready"}

            prop_dict = {
                c.name: getattr(proposal, c.name)
                for c in proposal.__table__.columns
                if c.name != "calculation_result"
            }

            from app.services import org_security
            request = AIAnalysisRequest(
                proposal_id=proposal_id,
                analysis_type=AnalysisType(analysis_type),
                proposal_data=prop_dict,
                calculation_result=proposal.calculation_result,
                external_ai_allowed=await org_security.external_ai_allowed(db, proposal.org_id),   # v8.3.10
            )
            results = await ai_service.analyze_full(request)
            return {
                "status": "done",
                "analyses": list(results.keys()),
            }

    try:
        return _run_async(_run())
    except Exception as exc:
        logger.error(f"run_ai_analysis_task failed: {exc}")
        raise self.retry(exc=exc)


@celery_app.task(name="app.tasks.send_email_task")
def send_email_task(to_email: str, subject: str, html_body: str) -> bool:
    async def _run():
        from app.services.email_service import email_service
        return await email_service.send(to_email, subject, html_body)

    return _run_async(_run())


@celery_app.task(name="app.tasks.cleanup_deleted_files")
def cleanup_deleted_files() -> dict[str, int]:
    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.models.document import Document
        from app.services.storage_service import storage_service
        from datetime import UTC, datetime, timedelta
        from sqlalchemy import select

        cutoff = datetime.now(UTC) - timedelta(days=30)
        deleted_count = 0
        error_count = 0

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Document).where(
                    Document.is_deleted == True,
                    Document.created_at < cutoff,
                )
            )
            docs = result.scalars().all()

            for doc in docs:
                try:
                    await storage_service.delete(doc.storage_key)
                    await db.delete(doc)
                    deleted_count += 1
                except Exception as e:
                    logger.warning(f"خطا در حذف {doc.storage_key}: {e}")
                    error_count += 1

            await db.commit()

        logger.info(f"cleanup: {deleted_count} حذف شد، {error_count} خطا")
        return {"deleted": deleted_count, "errors": error_count}

    return _run_async(_run())


@celery_app.task(name="app.tasks.check_expiring_licenses_task")
def check_expiring_licenses_task() -> dict[str, int]:
    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.services.licensing_admin_service import check_expiring_licenses

        async with AsyncSessionLocal() as db:
            count = await check_expiring_licenses(db)
            await db.commit()
        logger.info(f"license-expiry-check: {count} لایسنس نوتیف شد")
        return {"notified": count}

    return _run_async(_run())


@celery_app.task(name="app.tasks.auto_backup_orgs_task")
def auto_backup_orgs_task() -> dict[str, int]:
    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.models.backup import OrgBackupConfig
        from app.services.backup_service import create_org_backup
        from sqlalchemy import select

        today_is_weekly_day = datetime.now(UTC).weekday() == 4

        count = 0
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(OrgBackupConfig).where(
                OrgBackupConfig.scope == "org",
                OrgBackupConfig.auto_backup_enabled == True,
            ))
            configs = result.scalars().all()
            for cfg in configs:
                if cfg.auto_backup_frequency == "weekly" and not today_is_weekly_day:
                    continue
                try:
                    await create_org_backup(db, org_id=cfg.org_id, triggered_by_user_id=None, triggered_by="auto")
                    count += 1
                except Exception as exc:
                    logger.warning(f"بک‌آپ خودکار سازمان {cfg.org_id} ناموفق بود: {exc}")
            await db.commit()
        logger.info(f"auto-backup: {count} سازمان بک‌آپ گرفته شد")
        return {"backed_up": count}

    return _run_async(_run())


@celery_app.task(name="app.tasks.auto_backup_platform_task")
def auto_backup_platform_task() -> dict[str, str]:
    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.services.backup_service import create_platform_backup

        async with AsyncSessionLocal() as db:
            job = await create_platform_backup(db, triggered_by_user_id=None, triggered_by="auto")
            await db.commit()
        logger.info(f"auto-backup-platform: وضعیت {job.status}")
        return {"status": job.status}

    return _run_async(_run())


@celery_app.task(name="app.tasks.run_due_reports_task")
def run_due_reports_task() -> dict[str, Any]:
    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.services.report_scheduler import run_due_reports

        async with AsyncSessionLocal() as db:
            return await run_due_reports(db)

    summary = _run_async(_run())
    logger.info("scheduled reports run", extra=summary)
    return summary


@celery_app.task(name="app.tasks.archive_audit_logs_task")
def archive_audit_logs_task() -> dict[str, Any]:
    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.services.audit_retention import archive_old_logs, prune_archives

        async with AsyncSessionLocal() as db:
            result = await archive_old_logs(db)
            await db.commit()
        result["pruned"] = len(prune_archives())
        return result

    summary = _run_async(_run())
    logger.info("audit archive", extra={"archived": summary.get("archived", 0)})
    return summary


@celery_app.task(name="app.tasks.access_review_notify_task")
def access_review_notify_task() -> dict[str, int]:
    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.services.access_review import notify_due_orgs

        async with AsyncSessionLocal() as db:
            result = await notify_due_orgs(db)
            await db.commit()
        return result

    return _run_async(_run())


@celery_app.task(name="app.tasks.run_due_erasures_task")
def run_due_erasures_task() -> dict[str, Any]:
    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.services.privacy_service import run_due_erasures

        async with AsyncSessionLocal() as db:
            result = await run_due_erasures(db)
            await db.commit()
        return result

    summary = _run_async(_run())
    logger.info("erasure run", extra=summary)
    return summary
