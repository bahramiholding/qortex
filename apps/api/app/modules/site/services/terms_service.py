"""نسخهٔ جاریِ «قوانین و مقررات» — تنها مرجع: محتوای سایت (CMS) که سوپرادمین در «مدیریت سایت › صفحات
قانونی» می‌نویسد (site_content.content.legal[slug = terms]).

پیش از این، نسخه‌ای که هنگام ثبت‌نام و پذیرش دوباره ثبت می‌شد از seed فرانت (db.terms، «2.0») می‌آمد، در
حالی که متنی که کاربر واقعاً در /legal/terms می‌خواند از CMS بود. یعنی سند پذیرش به نسخه‌ای اشاره می‌کرد
که با متن دیده‌شده یکی نبود، و با تغییر متن در CMS نیاز به پذیرش دوباره ایجاد نمی‌شد.

قرارداد نسخه:
  • اگر سوپرادمین در CMS «شمارهٔ نسخه» داده باشد (legal[terms].version)، همان؛
  • وگرنه اثرانگشت محتوا: «h-» + ۱۰ نویسهٔ اول sha256 عنوان و بندها — هر تغییر متن نسخهٔ تازه می‌سازد؛
  • اگر CMS هنوز قوانینی ندارد، «default» (فرانت در این حالت متن پیش‌فرض DEFAULT_SITE را نشان می‌دهد).
requiresReaccept پیش‌فرض false است: پس از به‌روزرسانی سامانه، کاربرانِ موجود ناگهان «امضا نشده» نمی‌شوند.
سوپرادمین برای تغییر اساسی متن، کلید «کاربران قبلی دوباره بپذیرند» را در مدیریت سایت روشن می‌کند."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from typing import Any

DEFAULT_VERSION = "default"
VERSION_RE = re.compile(r"^[\w.\-]{1,40}$")


def _terms_page(content: dict[str, Any] | None) -> dict[str, Any] | None:
    legal = (content or {}).get("legal")
    if not isinstance(legal, list):
        return None
    for page in legal:
        if isinstance(page, dict) and page.get("slug") == "terms":
            return page
    return None


def fingerprint(page: dict[str, Any]) -> str:
    sections = [{"title": str(s.get("title", "")), "body": str(s.get("body", ""))}
                for s in (page.get("sections") or []) if isinstance(s, dict)]
    raw = json.dumps({"title": str(page.get("title", "")), "sections": sections}, ensure_ascii=False, sort_keys=True)
    return "h-" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:10]


def current_terms(content: dict[str, Any] | None, updated_at: datetime | None = None) -> dict[str, Any]:
    page = _terms_page(content)
    if page is None or not (page.get("sections") or []):
        return {"version": DEFAULT_VERSION, "title": None, "sections": None, "requires_reaccept": False,
                "updated_at": None, "source": "default"}
    explicit = str(page.get("version") or "").strip()
    version = explicit if explicit and VERSION_RE.match(explicit) else fingerprint(page)
    return {
        "version": version,
        "title": page.get("title"),
        "sections": [{"title": str(s.get("title", "")), "body": str(s.get("body", ""))}
                     for s in page["sections"] if isinstance(s, dict)],
        "requires_reaccept": page.get("requiresReaccept") is True,
        "updated_at": updated_at,
        "source": "cms",
    }


def validate_terms_version(content: dict[str, Any]) -> str | None:
    """پیام خطا اگر نسخهٔ دستیِ قوانین در CMS قالب نادرستی دارد."""
    page = _terms_page(content)
    if page is None:
        return None
    v = page.get("version")
    if v in (None, ""):
        return None
    if not isinstance(v, str) or not VERSION_RE.match(v.strip()):
        return "شمارهٔ نسخهٔ قوانین فقط حروف لاتین، رقم، نقطه، خط تیره و زیرخط (حداکثر ۴۰ نویسه) می‌پذیرد."
    return None


async def load_current_terms(db) -> dict[str, Any]:
    from sqlalchemy import select

    from app.modules.site.models.site_content import SiteContent
    row = (await db.execute(select(SiteContent).limit(1))).scalar_one_or_none()
    if row is None:
        return current_terms(None)
    return current_terms(row.content, row.updated_at)
