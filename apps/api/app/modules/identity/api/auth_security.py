
from __future__ import annotations

import base64
import hashlib
import hmac
import random
import secrets
import time
from dataclasses import dataclass

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import AuditAction, AuditService, AuditSeverity
from app.core.config import settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, ValidationError
from app.core.rate_limit import _lockout, rate_limit
from app.core.security import require_roles

router = APIRouter(prefix="/auth", tags=["امنیت ورود"])

LoginRateLimit = Depends(rate_limit(requests=5, window=60))
RegisterRateLimit = Depends(rate_limit(requests=3, window=300))
OtpRateLimit = Depends(rate_limit(requests=3, window=180))
ResetRateLimit = Depends(rate_limit(requests=3, window=600))


async def guard_login_attempt(request: Request, identifier: str) -> None:
    locked_for = await _lockout.seconds_remaining(identifier)
    if locked_for > 0:
        raise ForbiddenError(
            f"به دلیل تلاش‌های ناموفق، ورود تا {locked_for // 60 + 1} دقیقهٔ دیگر مسدود است"
        )


async def record_login_failure(
    request: Request, db: AsyncSession, identifier: str
) -> None:
    await _lockout.record_failure(identifier)
    await AuditService(db, request).log(
        action=AuditAction.LOGIN_FAILED,
        severity=AuditSeverity.MEDIUM,
        resource_type="auth",
        metadata={"identifier_hash": hashlib.sha256(identifier.encode()).hexdigest()[:16]},
    )


async def record_login_success(identifier: str) -> None:
    await _lockout.reset(identifier)


CAPTCHA_TTL = 300
CAPTCHA_OPS = ("+", "-", "×")
CAPTCHA_IMAGE_OPS = ("+", "×")
FA_DIGITS = "۰۱۲۳۴۵۶۷۸۹"


def _fa(n: int) -> str:
    return "".join(FA_DIGITS[int(d)] if d.isdigit() else d for d in str(n))


def _sign(payload: str, legacy: bool = False) -> str:
    # v8.3.9 (QX-SEC-11): کلید جدای کپچا (app/core/subkeys.py)؛ legacy=True فقط برای کپچاهای صادرشده پیش از
    # به‌روزرسانی (۵ دقیقه) در verify_captcha
    from app.core.subkeys import derive
    secret = settings.SECRET_KEY or "dev"
    key = secret.encode() if legacy else derive(secret, "captcha")
    return hmac.new(key, payload.encode(), hashlib.sha256).hexdigest()[:32]


@dataclass(frozen=True)
class Challenge:
    token: str
    question: str


class CaptchaOut(BaseModel):
    token: str
    question: str
    expires_in: int = CAPTCHA_TTL
    # v8.4.2 (ممیزی A03): سؤال به‌صورت تصویر PNG (data URI). متنِ سؤال دیگر فرستاده نمی‌شود، چون رباتی که
    # «۱۲ × ۴ = ؟» را با یک عبارت منظم می‌خواند، کپچا را بی هزینه حل می‌کرد. اگر Pillow یا قلم در دسترس نباشد،
    # مثل قبل متن می‌آید (هیچ فرم ورود و ثبت‌نامی از کار نمی‌افتد).
    image: str | None = None


CAPTCHA_FONT = __import__("pathlib").Path(__file__).resolve().parents[3] / "assets/fonts/Vazirmatn-Bold.ttf"   # app/assets (this file: app/modules/identity/api/)


def _render_captcha_png(text: str) -> str | None:
    """متن سؤال → PNG با نویسه‌های چرخیده و جابه‌جا، خط‌ها و نقطه‌های نویز (data URI)؛ یا None اگر ممکن نشد."""
    try:
        import base64 as _b64
        import io
        import random as _r
        from PIL import Image, ImageDraw, ImageFont
        rng = _r.SystemRandom()
        W, H = 230, 70
        bg = (rng.randint(236, 250), rng.randint(236, 250), rng.randint(236, 250))
        img = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(img)
        for _ in range(5):   # خط‌های نویز زیر نویسه‌ها
            d.line([(rng.randint(0, W), rng.randint(0, H)), (rng.randint(0, W), rng.randint(0, H))],
                   fill=(rng.randint(90, 170), rng.randint(90, 170), rng.randint(90, 170)), width=rng.randint(1, 2))
        # «= ؟» در تصویر نمی‌آید (راهنمای زیر جعبه می‌گوید «حاصل را بنویسید»)؛ جا برای نویسه‌های درشت‌تر و خواناتر
        expr = text.split("=")[0].replace(" ", "")
        x = rng.randint(14, 30)
        for ch in expr:
            size = rng.randint(34, 40) if ch in "+-×" else rng.randint(30, 36)
            font = ImageFont.truetype(str(CAPTCHA_FONT), size)
            box = font.getbbox(ch)
            gw, gh = box[2] - box[0] + 8, box[3] - box[1] + 8
            glyph = Image.new("RGBA", (gw, gh), (0, 0, 0, 0))
            ImageDraw.Draw(glyph).text((4 - box[0], 4 - box[1]), ch, font=font,
                                       fill=(rng.randint(10, 70), rng.randint(10, 70), rng.randint(40, 110), 255))
            glyph = glyph.rotate(rng.uniform(-22, 22), expand=True, resample=Image.BICUBIC)
            y = max(0, min(H - glyph.height, (H - glyph.height) // 2 + rng.randint(-8, 8)))
            img.paste(glyph, (x, y), glyph)
            x += glyph.width + rng.randint(2, 9)
            if x > W - 20:
                break
        for _ in range(3):   # کمان‌های نویز روی نویسه‌ها (گوشه‌ها مرتب، وگرنه Pillow خطا می‌دهد)
            x0, x1 = sorted((rng.randint(-40, W + 40), rng.randint(-40, W + 40)))
            y0, y1 = sorted((rng.randint(-30, H + 30), rng.randint(-30, H + 30)))
            d.arc([x0, y0, x1 + 1, y1 + 1], rng.randint(0, 360), rng.randint(0, 360),
                  fill=(rng.randint(120, 185),) * 3, width=1)
        for _ in range(180):
            d.point((rng.randint(0, W - 1), rng.randint(0, H - 1)),
                    fill=(rng.randint(60, 200), rng.randint(60, 200), rng.randint(60, 200)))
        buf = io.BytesIO()
        img.save(buf, "PNG")
        return "data:image/png;base64," + _b64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:  # noqa: BLE001 — Pillow یا قلم نیست: کپچای متنی مثل قبل
        import logging
        logging.getLogger(__name__).warning("captcha: تصویر ساخته نشد؛ سؤال متنی فرستاده شد")
        return None


def issue_captcha() -> CaptchaOut:
    a, b = random.randint(2, 19), random.randint(2, 9)
    img_mode = bool(getattr(settings, "captcha_image", False))
    # v8.4.2: در حالت تصویر فقط + و × — ترتیبشان مهم نیست. تفریق را خوانندهٔ راست‌به‌چپ ممکن بود وارونه بخواند (۲ − ۱۸)
    op = random.choice(CAPTCHA_IMAGE_OPS if img_mode else CAPTCHA_OPS)
    if op == "+":
        answer = a + b
    elif op == "-":
        a, b = max(a, b), min(a, b)
        answer = a - b
    else:
        answer = a * b

    issued = int(time.time())
    nonce = secrets.token_urlsafe(8)
    payload = f"{answer}:{issued}:{nonce}"
    token = base64.urlsafe_b64encode(
        f"{issued}:{nonce}:{_sign(payload)}".encode()
    ).decode()
    question = f"{_fa(a)} {op} {_fa(b)} = ؟"
    image = _render_captcha_png(question) if img_mode else None
    if image is None:
        return CaptchaOut(token=token, question=question)          # متنی: همان شکل پاسخ پیش از v8.4.2
    return CaptchaOut(token=token, question="", image=image)


def verify_captcha(token: str, answer: str) -> None:
    if not token or answer is None:
        raise ValidationError("پاسخ سؤال امنیتی را وارد کنید")
    try:
        raw = base64.urlsafe_b64decode(token.encode()).decode()
        issued_s, nonce, sig = raw.split(":", 2)
        issued = int(issued_s)
    except Exception:
        raise ValidationError("سؤال امنیتی نامعتبر است؛ یکی تازه بگیرید") from None

    if time.time() - issued > CAPTCHA_TTL:
        raise ValidationError("مهلت سؤال امنیتی تمام شد — یکی تازه بگیرید")

    try:
        # ارقام فارسی (۰-۹) و عربی (٠-٩) هر دو به رقم لاتین برگردانده می‌شوند
        num = int(str(answer).strip().translate(str.maketrans(FA_DIGITS + "٠١٢٣٤٥٦٧٨٩", "0123456789" * 2)))
    except ValueError:
        raise ValidationError("پاسخ باید عدد باشد") from None

    payload = f"{num}:{issued}:{nonce}"
    if not (hmac.compare_digest(_sign(payload), sig) or hmac.compare_digest(_sign(payload, legacy=True), sig)):
        raise ValidationError("پاسخ سؤال امنیتی درست نیست")


CAPTCHA_HEADER = "X-Captcha-Required"
LOGIN_CAPTCHA_AFTER = 3  # پس از این تعداد ورود ناموفق برای یک حساب، ورود کپچا می‌خواهد


class CaptchaRequired(Exception):
    """سرور برای ادامه کپچا می‌خواهد → ۴۲۸ با سرآیند X-Captcha-Required (main.py)."""

    def __init__(self, message: str = "برای ادامه، پاسخ سؤال امنیتی را وارد کنید") -> None:
        self.message = message


async def _consume_nonce(token: str) -> None:
    """هر توکن کپچا فقط «یک بار» سنجیده می‌شود — درست یا غلط.

    توکن بی‌حالت (HMAC) بود: یک بار حل‌شده، تا ۵ دقیقه بارها قابل استفاده بود، و چون
    پاسخ‌ها کوچک‌اند (حداکثر ۱۷۱) با یک توکن می‌شد همهٔ پاسخ‌ها را امتحان کرد."""
    try:
        raw = base64.urlsafe_b64decode(token.encode()).decode()
        nonce = raw.split(":", 2)[1]
    except Exception:
        raise ValidationError("سؤال امنیتی نامعتبر است؛ یکی تازه بگیرید") from None
    try:
        from app.core.redis import get_redis
        r = await get_redis()
        fresh = await r.set(f"captcha:used:{nonce}", "1", nx=True, ex=CAPTCHA_TTL + 60)
    except Exception:
        import logging
        logging.getLogger(__name__).warning("captcha: ردیس در دسترس نبود — یک‌بارمصرف‌بودن بررسی نشد")
        return
    if not fresh:
        raise ValidationError("این سؤال امنیتی قبلاً استفاده شده — یکی تازه بگیرید")


async def require_captcha(token: str | None, answer: str | None) -> None:
    if not getattr(settings, "captcha_required", True):
        return
    if not token or answer is None or str(answer).strip() == "":
        raise CaptchaRequired()
    if len(token) > 200 or len(str(answer)) > 10:
        raise ValidationError("سؤال امنیتی نامعتبر است؛ یکی تازه بگیرید")
    await _consume_nonce(token)
    verify_captcha(token, str(answer))


@router.get("/captcha", response_model=CaptchaOut)
async def get_captcha(_rl=Depends(rate_limit(requests=20, window=60))) -> CaptchaOut:
    return issue_captcha()


class SecurityStatus(BaseModel):
    headers_enabled: bool
    input_sanitization: bool
    rate_limit_on_auth: bool
    adaptive_lockout: bool
    captcha_enabled: bool
    totp_available: bool
    audit_logging: bool
    sensitive_encryption: bool
    https_enforced: bool
    locked_identifiers: int
    failed_logins_24h: int


@router.get("/security-status", response_model=SecurityStatus)
async def security_status(
    request: Request,
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_roles("super_admin")),
) -> SecurityStatus:
    from sqlalchemy import func, select

    from app.core.audit import AuditLog

    since = time.time() - 86400
    failed = await db.execute(
        select(func.count()).select_from(AuditLog).where(
            AuditLog.action == AuditAction.LOGIN_FAILED,
            AuditLog.created_at >= func.to_timestamp(since),
        )
    )
    return SecurityStatus(
        headers_enabled=True,
        input_sanitization=True,
        rate_limit_on_auth=True,
        adaptive_lockout=True,
        captcha_enabled=bool(getattr(settings, "captcha_required", True)),
        totp_available=True,
        audit_logging=True,
        sensitive_encryption=bool(settings.SECRET_KEY),
        https_enforced=settings.is_production,
        locked_identifiers=await _lockout.locked_count(),
        failed_logins_24h=failed.scalar() or 0,
    )


