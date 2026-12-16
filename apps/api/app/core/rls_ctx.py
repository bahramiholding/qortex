"""زمینهٔ جداسازی سازمان‌ها (RLS) — منطق خالص، بی‌وابستگی به SQLAlchemy تا مستقیم آزموده شود.

چهار حالت برای هر تراکنش (مقدارهای set_config که سیاست‌های مهاجرت 024 و 035 می‌خوانند):

  کاربر عادی   qortex.org_id = سازمان اصلی، qortex.org_ids = همهٔ سازمان‌های مجاز، qortex.bypass = ''
               «سازمان‌های مجاز» = سازمان اصلی + سازمان‌هایی که کاربر عضو فعالشان است + زیرمجموعه‌های پذیرفته‌شدهٔ
               همهٔ این‌ها در سلسله‌مراتب (تا ۱۰ سطح). کنترل ریزتر (نقش، مالکیت) همچنان در خود برنامه است؛
               RLS فقط تضمین می‌کند کاربر هرگز دادهٔ سازمانی بیرون از این مجموعه را نبیند یا ننویسد.
  مدیر پلتفرم  qortex.bypass = 'on' (صریح؛ پیش‌تر با خالی گذاشتن زمینه)
  مسیر واردشده پیش از شناختن کاربر  qortex.org_id = 'deny' ← فقط ردیف‌های عمومی (بی‌سازمان). اگر روزی مسیری
               که کاربر می‌خواهد پیش از get_current_user به پایگاه برسد، به‌جای همه‌چیز هیچ‌چیز نمی‌بیند (fail-closed).
  مسیر عمومی و کار پس‌زمینه  هیچ تنظیمی ← همه (ورود، ثبت‌نام، بازگشت درگاه، Celery). این مسیرها کاربری ندارند
               که بشود به سازمانش محدودشان کرد؛ کنترلشان در خود کد است.
"""
from __future__ import annotations

from typing import Any, Iterable

SET_SQL = ("SELECT set_config('qortex.org_id', :org, true), set_config('qortex.org_ids', :orgs, true), "
           "set_config('qortex.user_id', :uid, true), set_config('qortex.bypass', :bypass, true)")

DENY: dict[str, str] = {"org": "deny", "orgs": "", "uid": "", "bypass": ""}
# هنگام شناختن کاربر (یافتن کلید API، عضویت‌ها) — فقط درون get_current_user و تا apply_rls
RESOLVING: dict[str, str] = {"org": "", "orgs": "", "uid": "", "bypass": "on"}

# سازمان‌های مجاز یک کاربر در یک پرس‌وجو. در حالت RESOLVING اجرا می‌شود (پیش از محدود شدن).
ALLOWED_ORGS_SQL = """
WITH RECURSIVE base AS (
    SELECT m.org_id FROM organization_memberships m
     WHERE m.user_id = CAST(:uid AS uuid) AND m.status = 'active'
    UNION
    SELECT u.org_id FROM users u WHERE u.id = CAST(:uid AS uuid) AND u.org_id IS NOT NULL
), tree(org_id, depth) AS (
    SELECT org_id, 0 FROM base
    UNION
    SELECT l.child_org_id, t.depth + 1
      FROM org_hierarchy_links l JOIN tree t ON l.parent_org_id = t.org_id
     WHERE l.status = 'accepted' AND t.depth < 10
)
SELECT DISTINCT org_id FROM tree WHERE org_id IS NOT NULL
"""

# وابستگی‌هایی که «این مسیر کاربر واردشده می‌خواهد» را نشان می‌دهند (با نام، تا import چرخه‌ای نشود)
USER_DEPENDENCIES: set[tuple[str, str]] = {
    ("app.core.security", "get_current_user"),
    ("app.routers.internal_budget", "acting_user"),
}


def rls_values(org_id: Any, user_id: Any, role: str, allowed_orgs: Iterable[Any] = ()) -> dict[str, str]:
    if role == "super_admin":
        return {"org": "", "orgs": "", "uid": str(user_id) if user_id else "", "bypass": "on"}
    orgs: list[str] = []
    for o in (org_id, *allowed_orgs):
        s = str(o) if o else ""
        if s and s not in orgs:
            orgs.append(s)
    return {"org": str(org_id) if org_id else "none", "orgs": ",".join(orgs), "uid": str(user_id), "bypass": ""}


def _is_user_dep(call: Any) -> bool:
    return (getattr(call, "__module__", ""), getattr(call, "__name__", "")) in USER_DEPENDENCIES


def route_requires_user(route: Any) -> bool:
    """آیا این مسیر (APIRoute) در درخت وابستگی‌هایش کاربر واردشده می‌خواهد؟ (نتیجه برای هر مسیر کش می‌شود)"""
    if route is None:
        return False
    cached = getattr(route, "_qx_requires_user", None)
    if cached is not None:
        return cached
    found = False
    stack = list(getattr(getattr(route, "dependant", None), "dependencies", None) or [])
    seen: set[int] = set()
    while stack and not found:
        dep = stack.pop()
        if id(dep) in seen:
            continue
        seen.add(id(dep))
        if _is_user_dep(getattr(dep, "call", None)):
            found = True
            break
        stack.extend(getattr(dep, "dependencies", None) or [])
    try:
        route._qx_requires_user = found        # روی خود مسیر (شناسهٔ id پس از جمع‌آوری زباله تکراری می‌شود)
    except Exception:
        pass
    return found
