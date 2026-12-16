
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import asyncio
import json
import secrets
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditService, AuditSeverity
from app.core.crypto import decrypt_sensitive_data, encrypt_sensitive_data
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.core.security import CurrentUser, get_current_user
from app.services.entitlement_guard import feature_gate
from app.models.backup import BackupJob, OrgBackupConfig
from app.schemas.backup import BackupJobOut, OrgBackupConfigIn, OrgBackupConfigOut
from app.services import backup_service as svc
from app.services import gdrive_oauth
from app.services.user_management_service import require_org_admin_or_super

router = APIRouter(prefix="/backup", tags=["backup"], 
    dependencies=[Depends(feature_gate("backup"))],
)


@router.post("/platform", response_model=BackupJobOut, status_code=201)
async def trigger_platform_backup(
    request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> BackupJobOut:
    if user.role != "super_admin":
        raise ForbiddenError("فقط سوپرادمین اجازهٔ بک‌آپِ کل پلتفرم را دارد")
    job = await svc.create_platform_backup(db, triggered_by_user_id=user.user_id, triggered_by="manual")
    await AuditService(db, request).log("backup.platform.triggered", user_id=user.user_id,      # v8.3.10
                                        resource_type="backup_job", resource_id=str(job.id), severity=AuditSeverity.MEDIUM)
    await db.commit()
    return BackupJobOut.model_validate(job)


@router.get("/platform", response_model=list[BackupJobOut])
async def list_platform_backups(
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> list[BackupJobOut]:
    if user.role != "super_admin":
        raise ForbiddenError("فقط سوپرادمین اجازهٔ مشاهدهٔ بک‌آپ‌های پلتفرم را دارد")
    jobs = await svc.list_backups(db, scope="platform")
    return [BackupJobOut.model_validate(j) for j in jobs]


@router.post("/org/{org_id}", response_model=BackupJobOut, status_code=201)
async def trigger_org_backup(
    org_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> BackupJobOut:
    await require_org_admin_or_super(db, user, org_id)
    job = await svc.create_org_backup(db, org_id=org_id, triggered_by_user_id=user.user_id, triggered_by="manual")
    await AuditService(db, request).log("backup.org.triggered", user_id=user.user_id, org_id=org_id,        # v8.3.10
                                        resource_type="backup_job", resource_id=str(job.id), severity=AuditSeverity.MEDIUM)
    await db.commit()
    return BackupJobOut.model_validate(job)


@router.get("/org/{org_id}", response_model=list[BackupJobOut])
async def list_org_backups(
    org_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> list[BackupJobOut]:
    await require_org_admin_or_super(db, user, org_id)
    jobs = await svc.list_backups(db, scope="org", org_id=org_id)
    return [BackupJobOut.model_validate(j) for j in jobs]


@router.get("/{job_id}/download")
async def download_backup(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
):
    job = await db.get(BackupJob, job_id)
    if job is None:
        raise NotFoundError("بک‌آپ یافت نشد")
    if job.scope == "platform":
        if user.role != "super_admin":
            raise ForbiddenError("فقط سوپرادمین اجازهٔ دانلود بک‌آپ پلتفرم را دارد")
    else:
        await require_org_admin_or_super(db, user, job.org_id)

    if not job.local_file_path or not Path(job.local_file_path).exists():
        raise HTTPException(410, "فایل محلیِ این بک‌آپ دیگر در دسترس نیست (شاید فقط روی گوگل‌درایو بوده و از سرور پاک شده)")
    filename = Path(job.local_file_path).name
    return FileResponse(job.local_file_path, media_type="application/json", filename=filename)


def _cfg_out(org_id: uuid.UUID, cfg: OrgBackupConfig | None) -> OrgBackupConfigOut:
    if cfg is None:
        return OrgBackupConfigOut(
            org_id=org_id, destination="local", google_drive_folder_id=None, auto_backup_enabled=False,
            auto_backup_frequency="weekly", has_google_drive_connected=False,
            google_drive_available=gdrive_oauth.configured(),
        )
    return OrgBackupConfigOut(
        org_id=cfg.org_id, destination=cfg.destination, google_drive_folder_id=cfg.google_drive_folder_id,
        auto_backup_enabled=bool(cfg.auto_backup_enabled), auto_backup_frequency=cfg.auto_backup_frequency or "weekly",
        has_google_drive_connected=bool(cfg.google_drive_refresh_token_encrypted),
        google_drive_account=cfg.google_drive_account_email, google_drive_available=gdrive_oauth.configured(),
        google_drive_connected_at=getattr(cfg, "google_drive_connected_at", None),
        google_drive_expires_at=getattr(cfg, "google_drive_token_expires_at", None),
        google_drive_last_error=getattr(cfg, "google_drive_last_error", None),
        google_drive_needs_reconnect=bool(getattr(cfg, "google_drive_last_error", None))
        and not cfg.google_drive_refresh_token_encrypted,
    )


async def _org_cfg(db: AsyncSession, org_id: uuid.UUID) -> OrgBackupConfig | None:
    return (await db.execute(select(OrgBackupConfig).where(OrgBackupConfig.org_id == org_id))).scalar_one_or_none()


@router.put("/org/{org_id}/config", response_model=OrgBackupConfigOut)
async def set_org_backup_config(
    org_id: uuid.UUID, body: OrgBackupConfigIn, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> OrgBackupConfigOut:
    await require_org_admin_or_super(db, user, org_id)
    if body.destination not in ("local", "google_drive", "both"):
        raise ValidationError("destination باید 'local' یا 'both' باشد")
    if body.auto_backup_frequency not in ("daily", "weekly", "monthly"):
        raise ValidationError("auto_backup_frequency باید daily، weekly یا monthly باشد")

    cfg = await _org_cfg(db, org_id)
    if cfg is None:
        cfg = OrgBackupConfig(org_id=org_id)
        db.add(cfg)
    # گوگل‌درایو فقط با اتصال OAuth سمت سرور (دکمهٔ «اتصال گوگل‌درایو») — توکن از مرورگر پذیرفته نمی‌شود
    if body.destination in ("google_drive", "both") and not cfg.google_drive_refresh_token_encrypted:
        raise ValidationError("ابتدا با دکمهٔ «اتصال گوگل‌درایو» حساب گوگل را وصل کنید")

    cfg.destination = "both" if body.destination == "google_drive" else body.destination
    cfg.auto_backup_enabled = body.auto_backup_enabled
    cfg.auto_backup_frequency = body.auto_backup_frequency
    await AuditService(db, request).log("backup.config.updated", user_id=user.user_id, org_id=org_id,      # v8.3.10
                                        resource_type="org_backup_config", resource_id=str(org_id), severity=AuditSeverity.MEDIUM,
                                        details={"destination": cfg.destination, "auto": cfg.auto_backup_enabled,
                                                 "frequency": cfg.auto_backup_frequency})
    await db.commit()
    return _cfg_out(org_id, cfg)


@router.get("/org/{org_id}/config", response_model=OrgBackupConfigOut)
async def get_org_backup_config(
    org_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> OrgBackupConfigOut:
    await require_org_admin_or_super(db, user, org_id)
    return _cfg_out(org_id, await _org_cfg(db, org_id))


# ── گوگل‌درایو: OAuth سمت سرور ───────────────────────────────
_NONCE_KEY = "gdrive:oauth:"


@router.get("/org/{org_id}/google-drive/connect")
async def gdrive_connect(
    org_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> dict:
    """نشانی صفحهٔ رضایت گوگل. state امضاشده و nonce یک‌بارمصرف (Redis) + PKCE."""
    await require_org_admin_or_super(db, user, org_id)
    if not gdrive_oauth.configured():
        raise ValidationError("اتصال گوگل‌درایو روی این سامانه فعال نیست.")
    from app.core.redis import get_redis
    nonce = secrets.token_urlsafe(18)
    verifier, challenge = gdrive_oauth.pkce_pair()
    try:
        r = await get_redis()
        await r.set(_NONCE_KEY + nonce, json.dumps({"verifier": verifier, "org": str(org_id), "user": str(user.user_id)}),
                    ex=gdrive_oauth.STATE_TTL)
    except Exception as exc:
        raise HTTPException(503, "اتصال گوگل‌درایو الان ممکن نیست؛ کمی بعد دوباره تلاش کنید.") from exc
    state = gdrive_oauth.sign_state(str(org_id), str(user.user_id), nonce)
    return {"auth_url": gdrive_oauth.auth_url(state, challenge), "redirect_uri": gdrive_oauth.redirect_uri()}


@router.post("/org/{org_id}/google-drive/disconnect", response_model=OrgBackupConfigOut)
async def gdrive_disconnect(
    org_id: uuid.UUID, request: Request,
    user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db),
) -> OrgBackupConfigOut:
    await require_org_admin_or_super(db, user, org_id)
    cfg = await _org_cfg(db, org_id)
    revoked = False
    if cfg and cfg.google_drive_refresh_token_encrypted:
        try:
            revoked = await asyncio.to_thread(gdrive_oauth.revoke, decrypt_sensitive_data(cfg.google_drive_refresh_token_encrypted))
        except ValueError:
            revoked = False
        account = cfg.google_drive_account_email
        cfg.google_drive_refresh_token_encrypted = None
        cfg.google_drive_account_email = None
        cfg.google_drive_connected_at = None
        cfg.google_drive_token_expires_at = None
        cfg.google_drive_last_error = None
        cfg.destination = "local"
        await AuditService(db, request).log("backup.gdrive.disconnected", user_id=user.user_id, org_id=org_id,
                                            resource_type="backup_config", resource_id=str(org_id),
                                            severity=AuditSeverity.HIGH, details={"account": account, "revoked": revoked})
        await db.commit()
    return _cfg_out(org_id, cfg)


# مسیر بازگشت گوگل: مرورگر با هدایت می‌آید و توکن Bearer ندارد، پس بیرون از router (که gate لایسنس
# و احراز هویت دارد) است. اعتبارش از state امضاشده + nonce یک‌بارمصرف + بررسیِ دوبارهٔ مدیر بودن است.
public_router = APIRouter(prefix="/backup", tags=["backup"])


def _back(status: str, msg: str = "") -> RedirectResponse:
    from app.core.config import settings
    q = {"gdrive": status, **({"msg": msg[:300]} if msg else {})}
    return RedirectResponse(f"{str(settings.frontend_url).rstrip('/')}/app/backup?{urlencode(q)}", status_code=303)


@public_router.get("/google-drive/callback", include_in_schema=False)
async def gdrive_callback(
    request: Request, code: str | None = None, state: str | None = None, error: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    if error:
        return _back("error", "دسترسی در صفحهٔ گوگل تأیید نشد." if error == "access_denied" else f"گوگل: {error[:80]}")
    if not code or not state or len(code) > 2048 or len(state) > 2048:
        return _back("error", "پاسخ گوگل ناقص است.")
    try:
        st = gdrive_oauth.read_state(state)
    except gdrive_oauth.GDriveError as exc:
        return _back("error", str(exc))
    except Exception:  # noqa: BLE001 — کمربند ایمنی: state دستکاری‌شده هرگز نباید 500 بدهد
        return _back("error", "پاسخ گوگل نامعتبر است.")

    from app.core.redis import get_redis
    try:
        r = await get_redis()
        key = _NONCE_KEY + st["nonce"]
        try:
            raw = await r.getdel(key)             # یک‌بارمصرف و اتمی (Redis ≥ ۶٫۲)
        except Exception:  # noqa: BLE001 — ردیس قدیمی‌تر
            raw = await r.get(key)
            await r.delete(key)
    except Exception:  # noqa: BLE001 — هر خطای ردیس (اتصال، زمان) همان پیام را دارد
        return _back("error", "اتصال الان ممکن نیست؛ کمی بعد دوباره تلاش کنید.")
    if not raw:
        return _back("error", "این پیوند اتصال قبلاً استفاده شده یا منقضی است؛ دوباره «اتصال گوگل‌درایو» را بزنید.")
    info = json.loads(raw)
    if info.get("org") != st["org_id"] or info.get("user") != st["user_id"]:
        return _back("error", "پاسخ گوگل با درخواست اتصال نمی‌خواند.")

    from types import SimpleNamespace

    from app.models.user import Organization, User
    org_id = uuid.UUID(st["org_id"])
    actor = await db.get(User, uuid.UUID(st["user_id"]))
    if actor is None or not actor.is_active:
        return _back("error", "حساب درخواست‌دهنده فعال نیست.")
    try:
        await require_org_admin_or_super(db, SimpleNamespace(role=actor.role, user_id=actor.id), org_id)
    except ForbiddenError:
        return _back("error", "دیگر مدیر این سازمان نیستید.")
    org = await db.get(Organization, org_id)
    cfg = await _org_cfg(db, org_id)

    try:
        tok = await asyncio.to_thread(gdrive_oauth.exchange_code, code, info["verifier"])
        email = await asyncio.to_thread(gdrive_oauth.account_email, tok["access_token"])
        folder = await asyncio.to_thread(gdrive_oauth.ensure_folder, tok["access_token"],
                                         f"Qortex Backups — {org.name if org else org_id}"[:120],
                                         cfg.google_drive_folder_id if cfg else None)
    except gdrive_oauth.GDriveError as exc:
        return _back("error", str(exc))
    except (gdrive_oauth.requests.RequestException, KeyError, ValueError):
        return _back("error", "ارتباط سرور با گوگل برقرار نشد (شبکه یا دیوار آتش).")

    if cfg is None:
        cfg = OrgBackupConfig(org_id=org_id)
        db.add(cfg)
    cfg.google_drive_refresh_token_encrypted = encrypt_sensitive_data(tok["refresh_token"])
    cfg.google_drive_folder_id = folder
    cfg.google_drive_account_email = email
    now = datetime.now(UTC)
    ttl = gdrive_oauth.refresh_expiry_seconds(tok)
    cfg.google_drive_connected_at = now
    cfg.google_drive_token_expires_at = now + timedelta(seconds=ttl) if ttl else None
    cfg.google_drive_last_error = None
    if (cfg.destination or "local") == "local":
        cfg.destination = "both"                  # نسخهٔ محلی همیشه می‌ماند؛ درایو نسخهٔ دوم است
    await AuditService(db, request).log("backup.gdrive.connected", user_id=actor.id, org_id=org_id,
                                        resource_type="backup_config", resource_id=str(org_id),
                                        severity=AuditSeverity.HIGH,
                                        details={"account": email, "expires_in_s": ttl, "testing_mode": bool(ttl)})
    await db.commit()
    return _back("connected_testing" if ttl else "connected", email or "")
