"""v8.4.0 — باگ‌های دور ۲۴ آذر ۱۴۰۵ و تفکیک سه ماژول بزرگ (لایسنس، مدیریت کاربران، تیکت).

هر آزمون روی v8.3.12 رد و روی v8.4.0 قبول می‌شود (tools/predeploy/regression/items.py، گروه Z).
جایی که بی FastAPI/SQLAlchemy ممکن است، خود تابع اجرا می‌شود (با جانشین کوچک پایگاه‌داده)؛ وگرنه سیم‌کشی با AST.
"""
from __future__ import annotations

import ast
import asyncio
import html
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

from _fingerprint import fingerprint, frozen
from _routes import route_table
from _src import package_files, resolve, source

BACK = Path(__file__).resolve().parents[1]
APP = BACK / "app"
ROOT = BACK.parents[1]
DATA = Path(__file__).parent / "data"
ROUTERS = APP / "routers"
SPLIT = ("licensing", "user_management", "tickets")


def _func(rel: str, name: str):
    for n in ast.walk(ast.parse(source(APP / rel))):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return n
    raise LookupError(f"{rel}::{name}")


def _fn_src(rel: str, name: str) -> str:
    return ast.unparse(_func(rel, name))


def _load(rel: str, modname: str):
    spec = importlib.util.spec_from_file_location(modname, APP / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _exec_fn(rel: str, name: str, env: dict):
    """تابع را از متن خودش می‌سازد (بی import کردن ماژولش) تا با جانشین‌ها اجرا شود."""
    node = _func(rel, name)
    mod = ast.Module(body=[node], type_ignores=[])
    ns = dict(env)
    exec(compile(ast.fix_missing_locations(mod), f"{rel}::{name}", "exec"), ns)
    return ns[name]


# ═══ Z01 — تعلیق در سازمان اصلی دسترسی را می‌بندد ═══════════════════════════════════════════════════════
def test_primary_suspension_rule():
    mr = _load("modules/iam/services/membership_rules.py", "qx_mr")
    blocked = mr.primary_access_blocked
    assert blocked("viewer", "org-a", "suspended") is True
    assert blocked("org_admin", "org-a", "suspended") is True
    assert blocked("super_admin", "org-a", "suspended") is False          # مدیر پلتفرم هرگز
    assert blocked("viewer", None, "suspended") is False                  # بی سازمان اصلی
    for st in ("active", None, "left", "removed"):
        assert blocked("viewer", "org-a", st) is False
    assert mr.PRIMARY_SUSPENDED_MSG and "سرور" not in mr.PRIMARY_SUSPENDED_MSG


def test_ensure_primary_access_runs_and_raises_with_given_status():
    """خودِ ensure_primary_access با یک پایگاه‌دادهٔ جانشین اجرا می‌شود (sqlalchemy و مدل‌ها جانشین دارند)."""
    mr = _load("modules/iam/services/membership_rules.py", "qx_mr2")

    class _Q:
        def where(self, *a):
            return self

    class _Res:
        def __init__(self, v):
            self.v = v

        def scalar_one_or_none(self):
            return self.v

    class _DB:
        def __init__(self, status):
            self.status, self.calls = status, 0

        async def execute(self, q):
            self.calls += 1
            return _Res(self.status)

    class _Col:
        def __eq__(self, o):
            return True
    fake_sqla = types.ModuleType("sqlalchemy")
    fake_sqla.select = lambda *a: _Q()
    fake_models = types.ModuleType("app.models.ticket")
    fake_models.OrganizationMembership = type("OM", (), {"status": _Col(), "user_id": _Col(), "org_id": _Col()})
    saved = {k: sys.modules.get(k) for k in ("sqlalchemy", "app.models.ticket")}
    sys.modules["sqlalchemy"], sys.modules["app.models.ticket"] = fake_sqla, fake_models
    try:
        user = types.SimpleNamespace(id="u1", org_id="org-a", role="viewer")
        asyncio.run(mr.ensure_primary_access(_DB("active"), user))                   # بی خطا
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as e:
            asyncio.run(mr.ensure_primary_access(_DB("suspended"), user, status_code=401))
        assert e.value.status_code == 401 and e.value.detail == mr.PRIMARY_SUSPENDED_MSG
        with pytest.raises(HTTPException) as e:
            asyncio.run(mr.ensure_primary_access(_DB("suspended"), user))
        assert e.value.status_code == 403
        db = _DB("suspended")
        asyncio.run(mr.ensure_primary_access(db, types.SimpleNamespace(id="s", org_id="org-a", role="super_admin")))
        assert db.calls == 0                                                          # مدیر پلتفرم: بی پرس‌وجو
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


def test_primary_suspension_enforced_on_every_entry_point():
    # نشست جاری: پیش از apply_rls (هنوز RESOLVING) و با ۴۰۱ تا فرانت تازه‌سازی کند و بیرون برود
    cu = _fn_src("core/security.py", "get_current_user")
    assert "ensure_primary_access(db, user_row, status_code=status.HTTP_401_UNAUTHORIZED)" in cu
    assert cu.index("ensure_primary_access(") < cu.index("apply_rls(")
    assert "ensure_primary_access(db, user_row)" in _fn_src("core/security.py", "_user_from_api_key")
    # ورود با رمز و با پیامک هر دو از finish_login می‌گذرند؛ پیش از صدور توکن
    fl = _fn_src("modules/identity/api/auth.py", "finish_login")
    assert fl.index("ensure_primary_access(db, user)") < fl.index("create_access_token(")
    rt = _fn_src("modules/identity/api/auth.py", "refresh_token")
    assert rt.index("ensure_primary_access(db, user)") < rt.index("create_access_token(")
    au = _fn_src("modules/budget_bridge/api/internal_budget.py", "acting_user")
    assert au.index("ensure_primary_access(db, row)") < au.index("apply_rls(")
    assert "finish_login(" in _fn_src("modules/licensing/api/licensing.py", "login_with_sms")


def test_cannot_suspend_self():
    d = _fn_src("modules/iam/api/user_management.py", "deactivate_user")
    assert "if user_id == user.user_id:" in d and "SELF_SUSPEND_FORBIDDEN" in d
    assert d.index("user_id == user.user_id") < d.index("target.is_active = False")


# ═══ Z02 — متنِ کاربر در ایمیل‌ها با گریز HTML ═══════════════════════════════════════════════════════════
@pytest.mark.parametrize("fn,extra", [("notify_new_ticket", ()), ("notify_new_message", ("<b>علی</b>",)),
                                      ("notify_status_change", ("<i>closed</i>",))])
def test_ticket_emails_escape_user_text(fn, extra):
    sent = []

    class _Email:
        async def send(self, to_email, subject, html_body):
            sent.append(html_body)

    f = _exec_fn("modules/tickets/services/ticket_service.py", fn, {"_email": _Email(), "_html": html, "logger": None})
    evil = '<a href="https://evil.example">اینجا</a>'
    ticket = types.SimpleNamespace(ticket_number="T-1", subject=evil, priority="<script>x</script>")
    recip = [types.SimpleNamespace(email="a@b.ir")]
    asyncio.run(f(None, ticket, recip, *extra))
    body = sent[0]
    assert "<a href" not in body and "<script>" not in body and "<b>" not in body and "<i>" not in body
    assert html.escape(evil) in body


def test_observer_invite_email_escapes_plan_title():
    s = _fn_src("modules/observers/services/observer_service.py", "_send_invite")
    assert "_html.escape(message)" in s


# ═══ Z03 — دپارتمان: همان سازمان و بی حلقه ═══════════════════════════════════════════════════════════════
def test_department_rules():
    osr = _load("modules/iam/services/org_structure_rules.py", "qx_osr")
    org = {"A": None, "B": "A", "C": "B", "D": None}       # A ← B ← C ، D
    p = osr.department_problem
    assert p(org, None) is None
    assert p(org, "X") == "foreign"                           # دپارتمانِ سازمان دیگر
    assert p(org, "A") is None and p(org, "C") is None
    assert p(org, "A", moving_id="A") == "cycle"              # والدِ خودش
    assert p(org, "C", moving_id="A") == "cycle"              # زیرِ نوه‌اش
    assert p(org, "B", moving_id="A") == "cycle"
    assert p(org, "D", moving_id="A") is None                 # جابه‌جاییِ درست
    assert p(org, "A", moving_id="C") is None
    loop = {"A": "B", "B": "A"}                               # دادهٔ خرابِ قدیمی: باید تمام شود، نه حلقهٔ بی‌پایان
    assert p(loop, "A", moving_id="Z") is None
    assert set(osr.MSG) == {"foreign", "cycle"}


def test_department_checks_are_wired():
    for fn, needle in (("create_department", "_org_department_or_422(db, org_id, body.parent_id)"),
                       ("update_department", "_org_department_or_422(db, org_id, body.parent_id, moving_id=department_id)"),
                       ("set_user_department", "_org_department_or_422(db, org_id, department_id)"),
                       ("create_referral_link", "_org_department_or_422(db, body.org_id, body.default_department_id)")):
        s = _fn_src("modules/iam/api/user_management.py", fn)
        assert needle in s, fn
    up = _fn_src("modules/iam/api/user_management.py", "update_department")
    assert up.index("_org_department_or_422(") < up.index("dept.parent_id = body.parent_id")


# ═══ Z04 و Z05 — دسته‌بندی تیکت و پیامِ گزارش تخلف از همان تیکت ═══════════════════════════════════════════
def test_ticket_category_must_be_global_or_target_org():
    class _Exc(Exception):
        def __init__(self, status_code=None, detail=None):
            self.status_code, self.detail = status_code, detail

    class _Q:
        def where(self, *a):
            return self

    class _Res:
        def __init__(self, row):
            self.row = row

        def first(self):
            return self.row

    def db_with(row):
        class _DB:
            async def execute(self, q):
                return _Res(row)
        return _DB()

    class _Cat:
        org_id = is_active = id = types.SimpleNamespace(__eq__=lambda s, o: True)
    f = _exec_fn("modules/tickets/api/tickets.py", "_category_or_422",
                 {"select": lambda *a: _Q(), "TicketCategory": _Cat, "QortexException": _Exc, "uuid": __import__("uuid"),
                  "AsyncSession": object})
    row = lambda org, active=True: types.SimpleNamespace(org_id=org, is_active=active)   # noqa: E731
    asyncio.run(f(db_with(None), None, "org-a"))                       # بی دسته‌بندی
    asyncio.run(f(db_with(row(None)), "c", "org-a"))                   # سراسری
    asyncio.run(f(db_with(row("org-a")), "c", "org-a"))                # همان سازمان
    for bad in (row("org-b"), row(None, active=False), None):
        with pytest.raises(_Exc) as e:
            asyncio.run(f(db_with(bad), "c", "org-a"))
        assert e.value.status_code == 422
    with pytest.raises(_Exc):
        asyncio.run(f(db_with(row("org-a")), "c", None))                # تیکت پلتفرمی با دسته‌بندیِ سازمانی


def test_ticket_category_check_wired_and_abuse_message_scoped():
    ct = _fn_src("modules/tickets/api/tickets.py", "create_ticket")
    assert "_category_or_422(db, body.category_id, body.target_org_id)" in ct
    assert ct.index("_category_or_422(") < ct.index("Ticket(")
    ut = _fn_src("modules/tickets/api/tickets.py", "update_ticket")
    assert ut.index("_category_or_422(db, body.category_id, ticket.target_org_id)") < ut.index("ticket.category_id = body.category_id")
    ra = _fn_src("modules/tickets/api/tickets.py", "report_abuse")
    assert "TicketMessage.id == body.message_id, TicketMessage.ticket_id == body.ticket_id" in ra
    assert ra.index("body.message_id is not None") < ra.index("TicketAbuseReport(")


# ═══ Z06 — پیوست تیکت با نیمرخ «پیوست تیکت» ══════════════════════════════════════════════════════════════
def test_ticket_attachment_uses_ticket_profile():
    v = _fn_src("modules/tickets/services/ticket_service.py", "validate_ticket_attachment")
    assert "kind='ticket'" in v and "۲۰MB" not in v
    ul = _load("core/upload_limits.py", "qx_ul")
    err = ul.validate(b"%PDF-" + b"x" * (2 * ul.MB), "application/pdf", "a.pdf", "ticket")
    assert "پیوست تیکت" in err and "طرح" not in err


# ═══ Z07 — موارد کوچکِ گزارش v8.3.12 (R1، R5، R9، R10، R11) ════════════════════════════════════════════
def test_small_open_items_closed():
    ba = _fn_src("modules/entitlements/api/entitlements.py", "buy_addons")
    guard = "user.role not in ('org_admin', 'super_admin')"
    assert guard in ba and ba.index(guard) < ba.index("PurchaseRequest(")                                  # R1
    assert 'testpaths = ["tests_predeploy"]' in (BACK / "pyproject.toml").read_text(encoding="utf-8")      # R5
    main = source(APP / "main.py")
    assert '"X-2FA-Required", "X-Phone-OTP-Required"' in main                                              # R9
    assert "Proposal.is_deleted == False" in _fn_src("modules/ai_analytics/api/analytics.py", "convert_proposal_kpis")      # R10
    assert "DEPLOY.md" not in (ROOT / "infra/scripts/db/create_app_role.sql").read_text(encoding="utf-8")          # R11


# ═══ Z08 — پیام همگانیِ مدیر سازمان فقط به اعضای همان سازمان ════════════════════════════════════════════
def test_org_broadcast_only_reaches_members():
    b = _fn_src("modules/iam/api/user_management.py", "broadcast_alert")
    assert "u in member_set" in b and "recipient_ids = body.user_ids\n" not in b


# ═══ Z09 — پیام‌های تازه ترجمهٔ انگلیسی دارند ═══════════════════════════════════════════════════════════
def test_new_messages_have_english():
    cat = json.loads((APP / "i18n_en.json").read_text(encoding="utf-8"))
    mr = _load("modules/iam/services/membership_rules.py", "qx_mr3")
    osr = _load("modules/iam/services/org_structure_rules.py", "qx_osr2")
    msgs = [mr.PRIMARY_SUSPENDED_MSG, mr.SELF_SUSPEND_FORBIDDEN, *osr.MSG.values(),
            "دسته‌بندی انتخاب‌شده برای این تیکت معتبر نیست", "فقط مدیر سازمان می‌تواند افزونه بخرد."]
    for m in msgs:
        assert m in cat and cat[m] and not any("؀" <= ch <= "ۿ" for ch in cat[m]), m


# ═══ Z10 — تفکیک سه ماژول بزرگ بی تغییر رفتار ═══════════════════════════════════════════════════════════
@pytest.mark.parametrize("name", SPLIT)
def test_router_split_keeps_every_function_and_route(name):
    """هر تابع، کلاس و ثابت (اثرانگشت AST) و جدول مسیرها به ترتیب ثبت، همانِ فایل یکپارچه است.
    اثرانگشت لایسنس از v8.3.12 است (منطقش دست نخورد)؛ دو دیگری از فایل یکپارچهٔ v8.4.0 پیش از تفکیک."""
    assert fingerprint(ROUTERS / f"{name}.py") == frozen(name)
    assert route_table(ROUTERS / f"{name}.py") == json.loads((DATA / "router_routes.json").read_text(encoding="utf-8"))[name]


@pytest.mark.parametrize("name", SPLIT)
def test_router_packages_are_small_and_complete(name):
    pkg = resolve(ROUTERS / name)   # restructure phase 4: the real package once it moved into its module
    assert (pkg / "__init__.py").is_file() and not (ROUTERS / f"{name}.py").exists(), "فایل یکپارچه و بسته با هم"
    files = [f for f in package_files(ROUTERS / f"{name}.py") if f.name != "__init__.py"]
    assert len(files) >= 5
    for f in files:
        n = len(f.read_text(encoding="utf-8").splitlines())
        assert n <= 500, f"{f.name}: {n} خط"
        tree = ast.parse(f.read_text(encoding="utf-8"))
        assert ast.get_docstring(tree), f"{f.name} توضیح ندارد"
    # همهٔ نام‌های فایل یکپارچه از خود بسته هم در دسترس است (import های بیرونی مثل قبل)
    init = ast.parse((pkg / "__init__.py").read_text(encoding="utf-8"))
    exported = {e.value for n in init.body if isinstance(n, ast.Assign) and n.targets[0].id == "__all__"
                for e in n.value.elts}
    defined = {k.lstrip("=") for k in frozen(name)} | {"router"}
    assert defined <= exported, defined - exported
    # router فقط یک بار ساخته می‌شود
    made = [f.name for f in files if "APIRouter(" in f.read_text(encoding="utf-8")]
    assert made == ["_common.py"], made


def test_static_routes_registered_before_ticket_id():
    """/tickets/{ticket_id} هر GET تک‌بخشی را می‌گیرد؛ مسیرهای ثابت باید پیش از آن ثبت شوند."""
    table = route_table(ROUTERS / "tickets.py")
    first_param = next(i for i, (m, p, _) in enumerate(table) if p == "/{ticket_id}" and m == "GET")
    for i, (m, p, fn) in enumerate(table):
        if p.count("/") == 1 and p not in ("", "/{ticket_id}") and m == "GET":
            assert i < first_param, (p, fn)


def test_cross_module_imports_still_resolve():
    """user_management از ماژول لایسنس می‌خواند؛ نام‌ها باید از خود بسته صادر شوند."""
    init = (resolve(ROUTERS / "licensing") / "__init__.py").read_text(encoding="utf-8")   # restructure phase 4: follow the alias
    for n in ("_consume_verified_ticket", "SMSOTPRequestIn", "request_sms_otp", "normalize_ir_mobile"):
        assert f'"{n}"' in init
    main = source(APP / "kernel/modules.py")   # restructure phase 2: routers mount from the module registry
    for n in SPLIT:
        assert f"app.include_router({n}.router" in main.replace("  ", " ").replace("licensing.router,", "licensing.router") \
            or f"{n}.router" in main
