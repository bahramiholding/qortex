"""تیکتینگ و عضویت سازمانی — /api/v1/tickets/* (v8.4.0: تفکیک‌شده از routers/tickets.py).

هر تابع عیناً از فایل یکپارچه به یکی از فایل‌های زیر رفته است؛ مسیرها، ترتیبشان و رفتارشان همان است:

  _common.py      شیء router و کمکی‌های مشترک (یافتن تیکت، نام‌ها، نقش کارشناس، پاسخگو، دسته‌بندی)
  memberships.py  عضویت سازمانی: افزودن، فهرست، ویرایش نقش، برداشتن، ترک سازمان، سازمان‌های من
                  (نشانی‌ها زیر /tickets/orgs/… برای سازگاری با فرانت همان ماند)
  administration.py تنظیمات تیکت سازمان، پشتیبانان پلتفرم و دسته‌بندی‌ها
  moderation.py   گزارش تخلف
  tickets_core.py ساخت، فهرست، جزئیات، ویرایش، وضعیت، پاسخگو، ناظر، تاریخچه و حذف تیکت
  messages.py     پیام‌ها و پیوست‌ها

مسیرهای ثابت (/categories، /support-agents، …) پیش از «/{ticket_id}» ثبت می‌شوند؛ ترتیب import همین را نگه می‌دارد."""
from __future__ import annotations

# ترتیب import همان ترتیب ثبت مسیرها در فایل یکپارچهٔ پیشین است (FastAPI اولین مسیرِ منطبق را برمی‌دارد).
from . import _common, memberships, administration, moderation, tickets_core, messages  # noqa: F401

from ._common import (
    router,
    STAFF_LIKE_ROLES,
    _get_ticket_or_404,
    _names_of,
    _to_ticket_out,
    _require_org_admin_or_super,
    _staff_like_context,
    _can_be_assignee,
    _category_or_422,
    _ensure_participant,
)
from .memberships import (
    add_member,
    list_members,
    _with_member_identity,
    update_member,
    _forbid_primary_org,
    remove_member,
    leave_org,
    my_organizations,
)
from .administration import (
    get_org_settings,
    update_org_settings,
    tag_support_agent,
    list_support_agents,
    untag_support_agent,
    create_category,
    list_categories,
    update_category,
)
from .moderation import (
    report_abuse,
    list_abuse_reports,
    review_abuse_report,
)
from .tickets_core import (
    create_ticket,
    list_tickets,
    get_ticket,
    update_ticket,
    change_status,
    assignable_users,
    add_watcher,
    list_watchers,
    remove_watcher,
    ticket_history,
    delete_ticket,
)
from .messages import (
    add_message,
    upload_attachments,
    get_attachment_url,
    download_attachment,
)

__all__ = [
    "router",
    "STAFF_LIKE_ROLES",
    "_get_ticket_or_404",
    "_names_of",
    "_to_ticket_out",
    "_require_org_admin_or_super",
    "_staff_like_context",
    "_can_be_assignee",
    "_category_or_422",
    "_ensure_participant",
    "add_member",
    "list_members",
    "_with_member_identity",
    "update_member",
    "_forbid_primary_org",
    "remove_member",
    "leave_org",
    "my_organizations",
    "get_org_settings",
    "update_org_settings",
    "tag_support_agent",
    "list_support_agents",
    "untag_support_agent",
    "create_category",
    "list_categories",
    "update_category",
    "report_abuse",
    "list_abuse_reports",
    "review_abuse_report",
    "create_ticket",
    "list_tickets",
    "get_ticket",
    "update_ticket",
    "change_status",
    "assignable_users",
    "add_watcher",
    "list_watchers",
    "remove_watcher",
    "ticket_history",
    "delete_ticket",
    "add_message",
    "upload_attachments",
    "get_attachment_url",
    "download_attachment",
]
