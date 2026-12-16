"""v8.3.11 — RLS مرحلهٔ ۳: users، user_profiles، organizations، org_hierarchy_links (مهاجرت 038).

آزمون زنده روی PostgreSQL: infra/scripts/db-clean/tests/test_rls_live.py + rls_v8311_cases.py (دیدن، نوشتن، جریان ساخت سازمان،
پروفایل، پیوند سازمان‌ها، برگشت، اجرای مهاجرت با نقش مالکِ غیر superuser). این فایل بخش ایستا را می‌سنجد.
"""
from __future__ import annotations

from _src import source  # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
import ast
import importlib.util
import os
import re
import sys
import types
from pathlib import Path

ROOT = Path(os.environ.get("QX_REPO_ROOT") or Path(__file__).resolve().parents[3])
M038 = ROOT / "apps/api/alembic/versions/038_plus_rls_identity.py"
APP = ROOT / "apps/api/app"

# جدول‌های ماژول لایسنس، پرداخت و پیامک که به درخواست صاحب پروژه بیرون از RLS می‌مانند
UNTOUCHED = ("license_plans", "plan_categories", "addon_rates", "discount_codes", "payment_gateway_configs",
             "sms_provider_configs_v2", "phone_otps", "terms_acceptances")


def _load():
    calls: list[str] = []
    alembic = types.ModuleType("alembic")
    alembic.op = types.SimpleNamespace(  # type: ignore[attr-defined]
        execute=lambda s: calls.append(str(s)),
        get_bind=lambda: types.SimpleNamespace(exec_driver_sql=lambda q: types.SimpleNamespace(scalar=lambda: 1)))
    saved = sys.modules.get("alembic")
    sys.modules["alembic"] = alembic
    try:
        spec = importlib.util.spec_from_file_location("m038", M038)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)  # type: ignore[union-attr]
    finally:
        if saved is not None:
            sys.modules["alembic"] = saved
        else:
            sys.modules.pop("alembic", None)
    return m, calls


def test_038_chain_one_statement_and_scope():
    m, calls = _load()
    assert m.revision == "038_plus_rls_identity" and m.down_revision == "037_plus_org_security_settings"
    m.upgrade()
    up = list(calls)
    calls.clear()
    m.downgrade()
    for s in up + calls:                                  # asyncpg: یک فرمان در هر op.execute (بدنهٔ $$…$$ یکی است)
        bare = re.sub(r"\$\$.*?\$\$", "$$$$", s.strip().rstrip(";"), flags=re.S)
        assert ";" not in bare, s[:120]
    joined = "\n".join(up)
    assert not any(re.search(rf"\b{t}\b", joined) for t in UNTOUCHED)
    for t in m.TABLES:
        assert f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY" in joined
        for p in ("qx_read", "qx_insert", "qx_update", "qx_delete"):
            assert f"CREATE POLICY {p} ON {t}" in joined
    assert "CREATE TRIGGER qx_users_guard BEFORE UPDATE OF role, org_id ON users" in joined
    # PostgreSQL 16 «SET <پارامتر سفارشی>» را در تعریف تابع برای مالکِ غیر superuser نمی‌پذیرد
    assert not re.search(r"\bSET\s+qortex\.", joined)


def test_038_rules():
    m, _ = _load()
    # دیدن: خودش، سازمان‌های من، عضو سازمان‌های من، و فقط برای کاربر شناخته‌شده: وابسته به دادهٔ دیدنی
    for rel in ("support_agents", "tickets", "ticket_messages", "ticket_participants", "proposal_observers",
                "proposals", "proposal_comments"):
        assert f"FROM {rel} " in m.FN_RELATED
    unions = m.FN_RELATED.split("$$")[1].split("UNION")
    assert len(unions) == 9 and all("qx_current_user() <> ''" in u for u in unions)          # DENY: هیچ
    assert "ARRAY(SELECT qx_related_users())" in m.USERS_READ and "qx_related" not in m.USERS_MINE   # دیدن ≠ نوشتن
    assert m.USERS_READ.startswith("CASE WHEN qx_rls_open() THEN true")                  # ارزان‌ها اول
    assert "role <> 'super_admin'" in m.USERS_INSERT
    assert "NEW.role = 'super_admin'" in m.FN_USERS_GUARD and "qx_org_unclaimed(NEW.org_id)" in m.FN_USERS_GUARD
    assert "PERFORM set_config('qortex.bypass', prev, true)" in m.FN_UNCLAIMED          # bypass برمی‌گردد
    assert m.ORG_WRITE == "qx_org_member(id)"
    assert "requested_by_user_id::text = qx_current_user()" in m.LINK_INSERT


def _func_src(rel: str, name: str) -> str:
    src = source((APP / rel))
    node = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.AsyncFunctionDef) and n.name == name)
    return ast.get_source_segment(src, node) or ""


def test_cross_org_lookups_use_elevated():
    """جست‌وجوهایی که عمداً میان‌سازمانی‌اند، با زمینهٔ «در حال شناختن» (elevated) اجرا می‌شوند."""
    cases = {
        # v8.3.12: بی‌حساسیت به حروف (func.lower) — هر دو شکل همان جست‌وجوی میان‌سازمانیِ elevated است
        ("modules/iam/api/users.py", "invite_user"): ("func.lower(User.email) == email", "User.email == body.email"),
        ("modules/iam/api/user_management.py", "_apply_profile_update"): "User.phone_number == body.mobile_number",
        ("modules/identity/services/security_alerts.py", "_superadmins"): 'User.role == "super_admin"',
        ("modules/tickets/api/tickets.py", "_can_be_assignee"): "User.id == candidate_id",
        ("modules/entitlements/services/entitlement_guard.py", "count_seats"): "select(func.count())",
    }
    for (rel, fn), needle in cases.items():
        if isinstance(needle, tuple):
            src_fn = _func_src(rel, fn)
            needle = next((n for n in needle if n in src_fn), needle[0])
        try:
            body = _func_src(rel, fn)
        except StopIteration:      # نام تابع ویرایش پروفایل
            src = source((APP / rel))
            body = src[max(0, src.find(needle) - 600): src.find(needle) + 200]
        assert needle in body, (rel, fn)
        before = body[: body.find(needle)]
        assert "async with elevated(db):" in before, (rel, fn)


def test_licensing_module_untouched():
    """منطق ماژول لایسنس، پرداخت و پیامک دست نخورده است. تا v8.3.12 با md5 همان یک فایل؛ از v8.4.0 که ماژول
    به بستهٔ app/modules/licensing/api/licensing/ تفکیک شد، با اثرانگشتِ AST هر تابع، کلاس و ثابت (بی شمارهٔ خط و توضیح)
    در برابر نسخهٔ v8.3.12 (data/licensing_fingerprint.json). هر تغییر در منطق رد می‌شود؛ جابه‌جایی نه."""
    from _fingerprint import fingerprint, frozen
    assert fingerprint(APP / "modules/licensing/api/licensing.py") == frozen("licensing")
