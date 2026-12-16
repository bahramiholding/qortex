"""قاعده‌های عضویت سازمان و هم‌خوانی «نقش حساب» با «نقش عضویت» — v8.3.12 (منطق خالص، بی SQLAlchemy).

دو منبع نقش در برنامه هست:
  • نقش حساب (users.role)                 — require_roles("org_admin") در users.py، proposals.py، …
  • نقش عضویت (organization_memberships)   — پشتیبان، دپارتمان، لینک دعوت، نقش‌های سفارشی، تیکت، دیدن پروفایل اعضا
پیش از v8.3.12 «کاربران و دسترسی‌ها» فقط نقش حساب را عوض می‌کرد و برگهٔ تیکت فقط نقش عضویت را؛ مدیرِ برکنارشده
اختیارهای عضویتی‌اش (از جمله ساخت لینک دعوت با نقش «مدیر سازمان» و دانلود پشتیبان سازمان) را نگه می‌داشت.
حالا هر تغییر در سازمانِ اصلیِ کاربر، آن دیگری را هم هم‌خوان می‌کند — همان رفتاری که حالت نمایشی از اول داشت
(apps/panel/src/app/(console)/app/users/page.tsx).

افزودن عضو (POST /tickets/orgs/{org_id}/members): مدیر سازمان پیش‌تر می‌توانست شناسهٔ «هر» کاربری از «هر» سازمانی را
بی‌خبرِ او عضو کند و بعد کد ملی، شماره و مشخصات شرکتی‌اش را ببیند و ویرایش کند. حالا عضو تازه فقط با رضایت خودش
می‌آید (لینک دعوت یا دعوت ناظر)؛ مدیر فقط کسی را می‌افزاید که سازمان اصلی‌اش همین است، یا عضویتی را برمی‌گرداند که
خودِ مدیران برداشته یا معلق کرده بودند. مدیر پلتفرم مثل قبل.
"""
from __future__ import annotations

ADMIN = "org_admin"
# نقش حسابِ مدیرِ برکنارشده؛ همان نقش پیش‌فرض ثبت‌نام (models/user.py) و دعوت (users.py › invite_user)
DEMOTED_ACCOUNT_ROLE = "viewer"
# عضویتی که مدیران برداشته یا معلق کرده‌اند (نه «left» که خودِ کاربر رفته است)
READDABLE_STATUSES = frozenset({"removed", "suspended"})

MEMBER_ADD_FORBIDDEN = ("این کاربر عضو این سازمان نیست. عضو تازه فقط با لینک دعوتِ همین سازمان می‌پیوندد؛ "
                        "از «دپارتمان و دعوت و API» یک لینک دعوت بسازید و برایش بفرستید.")
SELF_ROLE_FORBIDDEN = "نمی‌توانید نقش خودتان را تغییر دهید"


def member_add_allowed(actor_is_super: bool, target_primary_is_this_org: bool, prior_status: str | None) -> bool:
    """آیا مدیر می‌تواند این کاربر را عضو (یا دوباره عضو) این سازمان کند؟"""
    if actor_is_super:
        return True
    return bool(target_primary_is_this_org) or (prior_status in READDABLE_STATUSES)


def org_role_after_account_role(current_org_role: str, new_account_role: str) -> str:
    """نقش حساب در سازمان اصلی عوض شد ← نقش عضویت همان سازمان."""
    if new_account_role == ADMIN:
        return ADMIN
    if current_org_role == ADMIN:
        return "member"
    return current_org_role


def account_role_after_org_role(current_account_role: str, new_org_role: str) -> str:
    """نقش عضویت در «سازمان اصلی» کاربر عوض شد ← نقش حساب. مدیر پلتفرم هرگز عوض نمی‌شود."""
    if current_account_role == "super_admin":
        return current_account_role
    if new_org_role == ADMIN:
        return ADMIN
    if current_account_role == ADMIN:
        return DEMOTED_ACCOUNT_ROLE
    return current_account_role


# ── v8.4.0: تعلیق در «سازمان اصلی» واقعاً دسترسی را می‌بندد ─────────────────────────────────────────────
# پیش‌تر «تعلیق» فقط ردیف عضویت را suspended می‌کرد؛ ولی ورود، RLS (users.org_id همیشه جزو سازمان‌های مجاز بود)
# و فیلتر طرح‌ها همه با سازمان اصلی کار می‌کنند. پس عضوِ معلق‌شده در سازمان اصلی‌اش همچنان همه‌چیز را می‌دید و
# می‌نوشت. حالا هر مسیر ورود و هر درخواست (نشست، کلید API، سرویس بودجه) این قاعده را می‌سنجد.
PRIMARY_SUSPENDED_MSG = "دسترسی شما به سازمان معلق شده است؛ با مدیر سازمان تماس بگیرید"
SELF_SUSPEND_FORBIDDEN = "نمی‌توانید عضویت خودتان را معلق کنید"


def primary_access_blocked(account_role: str | None, primary_org_id, primary_membership_status: str | None) -> bool:
    """آیا عضویت کاربر در سازمان اصلی‌اش معلق است (و پس نباید هیچ دسترسی‌ای بگیرد)؟ مدیر پلتفرم هرگز."""
    if account_role == "super_admin" or primary_org_id is None:
        return False
    return primary_membership_status == "suspended"


async def primary_membership_status(db, user_id, primary_org_id) -> str | None:
    """وضعیت ردیف عضویتِ کاربر در سازمان اصلی‌اش (یا None). باید پیش از apply_rls (حالت RESOLVING) یا روی مسیر
    عمومی صدا زده شود تا RLS مانع خواندن نشود."""
    if primary_org_id is None:
        return None
    from sqlalchemy import select
    from app.models.ticket import OrganizationMembership
    return (await db.execute(select(OrganizationMembership.status).where(
        OrganizationMembership.user_id == user_id, OrganizationMembership.org_id == primary_org_id,
    ))).scalar_one_or_none()


async def ensure_primary_access(db, user_row, status_code: int = 403) -> None:
    """خطا برای کاربری که در سازمان اصلی‌اش معلق شده است. نشستِ جاری ۴۰۱ می‌گیرد تا فرانت یک بار تازه‌سازی کند،
    تازه‌سازی (۴۰۳) رد شود و کاربر با همین پیام به صفحهٔ ورود برود؛ ورود و تازه‌سازی ۴۰۳."""
    if user_row.role == "super_admin" or user_row.org_id is None:
        return
    status_ = await primary_membership_status(db, user_row.id, user_row.org_id)
    if primary_access_blocked(user_row.role, user_row.org_id, status_):
        from fastapi import HTTPException
        raise HTTPException(status_code=status_code, detail=PRIMARY_SUSPENDED_MSG)


# ── v8.4.1: پیوستنِ کاربرِ «از قبل ثبت‌نام‌کرده» با لینک دعوت ───────────────────────────────────────────────
# پیش‌تر لینک دعوت فقط در فرم ثبت‌نام کار می‌کرد؛ کسی که حساب داشت (مثلاً اول ثبت‌نام کرده و بعد لینک گرفته، یا
# عضو سازمان دیگری است) با همان لینک «این ایمیل قبلاً ثبت شده است» می‌گرفت و مدیر هم نمی‌توانست اضافه‌اش کند
# (MEMBER_ADD_FORBIDDEN می‌گفت «لینک دعوت بفرستید»). حالا خودِ کاربر، واردشده، لینک را می‌پذیرد — همان رضایتی که Y01
# می‌خواست. ولی لینک تصمیمِ مدیر را برنمی‌گرداند: عضوِ معلق یا برداشته‌شده فقط با «افزودن دوباره»ٔ خودِ مدیر برمی‌گردد.
INVITE_JOIN_BLOCKED = ("دسترسی شما به این سازمان را مدیر سازمان بسته است؛ "
                       "برای بازگشت با مدیر همان سازمان هماهنگ کنید")
INVITE_ALREADY_MEMBER = "شما از قبل عضو فعال این سازمان هستید"


def invite_join_decision(prior_status: str | None) -> str:
    """نتیجهٔ پذیرفتن لینک دعوت با توجه به ردیف عضویتِ پیشینِ همین کاربر در همان سازمان:
    new (ردیف ندارد) · rejoin (خودش رفته بود: left) · already (فعال است) · blocked (معلق، برداشته یا نامعلوم)."""
    if prior_status is None:
        return "new"
    if prior_status == "active":
        return "already"
    if prior_status == "left":
        return "rejoin"
    return "blocked"
