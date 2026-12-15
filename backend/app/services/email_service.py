
from __future__ import annotations

import asyncio
import html
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_BASE_TEMPLATE = """<!DOCTYPE html>
<html dir="rtl" lang="fa">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <style>
    *{{box-sizing:border-box;margin:0;padding:0}}
    body{{font-family:'Tahoma','B Nazanin',sans-serif;background:#F1F5F9;color:#1E293B;direction:rtl}}
    .wrap{{max-width:600px;margin:32px auto;background:#fff;border-radius:16px;overflow:hidden;box-shadow:0 4px 20px rgba(0,0,0,.08)}}
    .header{{background:linear-gradient(135deg,#1F4E79,#2E75B6);padding:32px;text-align:center}}
    .header h1{{color:#fff;font-size:22px;margin-bottom:6px}}
    .header p{{color:#BDD7EE;font-size:13px}}
    .body{{padding:32px}}
    .body p{{font-size:14px;line-height:1.8;color:#334155;margin-bottom:12px}}
    .btn{{display:inline-block;background:#2E75B6;color:#fff;padding:12px 28px;border-radius:8px;text-decoration:none;font-size:14px;font-weight:bold;margin:16px 0}}
    .info-box{{background:#EEF4FB;border-right:4px solid #2E75B6;padding:16px;border-radius:8px;margin:16px 0}}
    .info-box p{{margin:0;color:#1F4E79}}
    .warning-box{{background:#FEF3CD;border-right:4px solid #F59E0B;padding:16px;border-radius:8px;margin:16px 0}}
    .footer{{background:#F8FAFC;padding:20px 32px;text-align:center;font-size:11px;color:#94A3B8;border-top:1px solid #E2E8F0}}
    .divider{{border:none;border-top:1px solid #E2E8F0;margin:20px 0}}
  </style>
</head>
<body>
<div class="wrap">
  <div class="header">
    <h1>Qortex</h1>
    <p>سیستم پروپوزال‌نویسی و ارزیابی سرمایه‌گذاری</p>
  </div>
  <div class="body">
    {content}
  </div>
  <div class="footer">
    این ایمیل به صورت خودکار ارسال شده است. لطفاً پاسخ ندهید.<br>
    Qortex | qortex.ir
  </div>
</div>
</body>
</html>"""


def _e(v: Any) -> str:
    return html.escape(str(v), quote=True)


def _render(content: str) -> str:
    return _BASE_TEMPLATE.format(content=content)


class EmailService:

    def __init__(self):
        self._enabled = bool(settings.smtp_user and settings.smtp_password)
        if not self._enabled:
            logger.warning("SMTP تنظیم نشده — ایمیل‌ها فقط لاگ می‌شوند")

    async def send(
        self,
        to_email: str,
        subject: str,
        html_body: str,
    ) -> bool:
        if not self._enabled:
            logger.info(
                f"[EMAIL MOCK] To: {to_email} | Subject: {subject}",
                extra={"to": to_email, "subject": subject},
            )
            return True

        try:
            await asyncio.to_thread(
                self._send_sync, to_email, subject, html_body
            )
            logger.info("ایمیل ارسال شد", extra={"to": to_email, "subject": subject})
            return True
        except Exception as exc:
            logger.error(f"خطا در ارسال ایمیل به {to_email}: {exc}")
            return False

    def _send_sync(self, to: str, subject: str, html: str) -> None:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = " ".join(subject.splitlines())
        to = " ".join(to.splitlines())
        msg["From"] = settings.email_from
        msg["To"] = to
        msg.attach(MIMEText(html, "html", "utf-8"))

        # ۴۶۵ = SSL مستقیم (بیشتر میزبان‌های ایرانی و ایمیل دامنه)؛ ۵۸۷/۲۵ = STARTTLS
        if int(settings.smtp_port) == 465:
            import ssl
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, context=ssl.create_default_context(), timeout=30) as server:
                server.login(settings.smtp_user, settings.smtp_password)
                server.sendmail(settings.email_from, to, msg.as_string())
            return
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
            server.ehlo()
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(settings.email_from, to, msg.as_string())


    async def send_welcome(self, to_email: str, full_name: str) -> bool:
        content = f"""
        <p>سلام <strong>{_e(full_name)}</strong> عزیز،</p>
        <p>خوش آمدید! حساب کاربری شما در Qortex با موفقیت ایجاد شد.</p>
        <div class="info-box">
          <p>با Qortex می‌توانید طرح‌های سرمایه‌گذاری حرفه‌ای تهیه کنید،
          محاسبات مالی COMFAR را اجرا کنید و با هوش مصنوعی تحلیل دقیق دریافت کنید.</p>
        </div>
        <p>برای شروع، وارد حساب خود شوید:</p>
        <a href="https://app.qortex.ir" class="btn">ورود به پنل</a>
        """
        return await self.send(to_email, f"خوش آمدید به Qortex، {full_name}", _render(content))

    async def send_proposal_approved(
        self, to_email: str, full_name: str, proposal_title: str
    ) -> bool:
        content = f"""
        <p>سلام <strong>{_e(full_name)}</strong>،</p>
        <p>طرح <strong>{_e(proposal_title)}</strong> با موفقیت تأیید شد! 🎉</p>
        <div class="info-box">
          <p>طرح شما تمام مراحل بررسی را با موفقیت طی کرده و وضعیت آن به «تأیید شده» تغییر یافت.</p>
        </div>
        <a href="https://app.qortex.ir/proposals" class="btn">مشاهده طرح</a>
        """
        return await self.send(to_email, f"✅ طرح '{proposal_title}' تأیید شد", _render(content))

    async def send_proposal_rejected(
        self, to_email: str, full_name: str, proposal_title: str, reason: str
    ) -> bool:
        content = f"""
        <p>سلام <strong>{_e(full_name)}</strong>،</p>
        <p>طرح <strong>{_e(proposal_title)}</strong> در مرحله بررسی رد شد.</p>
        <div class="warning-box">
          <p><strong>دلیل:</strong> {_e(reason)}</p>
        </div>
        <p>می‌توانید طرح را ویرایش و مجدداً ارسال کنید.</p>
        <a href="https://app.qortex.ir/proposals" class="btn">ویرایش طرح</a>
        """
        return await self.send(to_email, f"❌ طرح '{proposal_title}' رد شد", _render(content))

    async def send_revision_requested(
        self, to_email: str, full_name: str, proposal_title: str, notes: str
    ) -> bool:
        content = f"""
        <p>سلام <strong>{_e(full_name)}</strong>،</p>
        <p>برای طرح <strong>{_e(proposal_title)}</strong> درخواست اصلاح ثبت شده است.</p>
        <div class="info-box">
          <p><strong>موارد اصلاح:</strong><br>{_e(notes)}</p>
        </div>
        <a href="https://app.qortex.ir/proposals" class="btn">ویرایش طرح</a>
        """
        return await self.send(to_email, f"⚠️ درخواست اصلاح: '{proposal_title}'", _render(content))

    async def send_user_invited(
        self, to_email: str, full_name: str, org_name: str,
        temp_password: str, inviter_name: str
    ) -> bool:
        content = f"""
        <p>سلام <strong>{_e(full_name)}</strong>،</p>
        <p><strong>{_e(inviter_name)}</strong> شما را به سازمان <strong>{_e(org_name)}</strong>
        در Qortex دعوت کرده است.</p>
        <div class="info-box">
          <p><strong>ایمیل:</strong> {_e(to_email)}<br>
          <strong>رمز موقت:</strong> {_e(temp_password)}</p>
        </div>
        <div class="warning-box">
          <p>بعد از اولین ورود، حتماً رمز عبور خود را تغییر دهید.</p>
        </div>
        <a href="https://app.qortex.ir/login" class="btn">ورود به سیستم</a>
        """
        return await self.send(to_email, f"دعوت به {org_name} در Qortex", _render(content))

    async def send_security_alert(
        self, to_email: str, full_name: str, event: str, ip: str
    ) -> bool:
        content = f"""
        <p>سلام <strong>{_e(full_name)}</strong>،</p>
        <p>یک رویداد امنیتی روی حساب شما ثبت شد:</p>
        <div class="warning-box">
          <p><strong>رویداد:</strong> {_e(event)}<br>
          <strong>IP:</strong> {_e(ip)}</p>
        </div>
        <p>اگر این عملیات توسط شما انجام نشده، فوراً رمز عبور خود را تغییر دهید.</p>
        <a href="https://app.qortex.ir/settings/security" class="btn">تغییر رمز عبور</a>
        """
        return await self.send(to_email, "⚠️ هشدار امنیتی Qortex", _render(content))


email_service = EmailService()
