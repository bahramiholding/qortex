"""v8.4.1 — باگ‌های دور عصر ۲۴ آذر ۱۴۰۵ (آزمون عملکردی و امنیتیِ جریان‌ها).

هر آزمون روی v8.4.0 رد و روی v8.4.1 قبول می‌شود (tools/predeploy/regression/items.py، گروه H).
جایی که بی FastAPI/SQLAlchemy ممکن است، خودِ تابع از متن خودش ساخته و با جانشین‌های کوچک اجرا می‌شود؛ وگرنه سیم‌کشی با AST.
"""
from __future__ import annotations

import ast
import asyncio
import contextlib
import importlib.util
import json
import sys
import types
import uuid
from pathlib import Path

import pytest

from _src import source

BACK = Path(__file__).resolve().parents[1]
APP = BACK / "app"
ROOT = BACK.parents[1]
FE = ROOT / "apps/panel" / "src"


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
    """تابع از متن خودش ساخته می‌شود؛ دکوراتور مسیر و پیش‌فرض‌های Depends(...) کنار می‌روند (فقط بدنه آزموده می‌شود)."""
    import copy
    node = copy.deepcopy(_func(rel, name))
    node.decorator_list = []
    node.args.defaults = [ast.Constant(None) for _ in node.args.defaults]
    node.args.kw_defaults = [None if d is None else ast.Constant(None) for d in node.args.kw_defaults]
    ns = dict(env)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), f"{rel}::{name}", "exec"), ns)
    return ns[name]


@contextlib.contextmanager
def _modules(**mods):
    saved = {k: sys.modules.get(k) for k in mods}
    sys.modules.update(mods)
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


class _Any:
    """ستون یا جدولِ جانشین: هر مقایسه و فراخوانی خودش را برمی‌گرداند."""
    def __getattr__(self, _):
        return _Any()

    def __call__(self, *a, **k):
        return _Any()

    def __eq__(self, o):
        return _Any()

    __ne__ = __ge__ = __le__ = __gt__ = __lt__ = __eq__

    def __hash__(self):
        return 0


# ═══ H01 — گیرندهٔ دلخواهِ تیکت «سازمان» پاسخگو می‌شد ═══════════════════════════════════════════════════
def test_ticket_recipient_rule():
    tr = _load("modules/tickets/services/ticket_rules.py", "qx_tr")
    assert tr.org_ticket_recipient_ok("org_admin") and tr.org_ticket_recipient_ok("staff")
    for role in ("member", None, "", "viewer", "super_admin"):
        assert tr.org_ticket_recipient_ok(role) is False, role


def _authorize(memberships: dict, **kw):
    from app.core.exceptions import ForbiddenError

    async def get_active_membership(db, user_id, org_id):
        role = memberships.get((user_id, org_id))
        return None if role is None else types.SimpleNamespace(org_role=role, can_ticket_org=True, can_ticket_peers=True)

    async def get_or_create_org_settings(db, org_id):
        return types.SimpleNamespace(allow_member_to_member=True, require_category=False, auto_assign_to_org_admin=True)

    fn = _exec_fn("modules/tickets/services/ticket_service.py", "authorize_ticket_creation",
                  {"get_active_membership": get_active_membership, "get_or_create_org_settings": get_or_create_org_settings,
                   "ForbiddenError": ForbiddenError, "uuid": uuid})
    return asyncio.run(fn(None, actor_system_role="viewer", **kw))


def test_org_ticket_recipient_must_be_staff_of_that_org():
    """عضو سازمان «الف» پیش‌تر می‌توانست کاربرِ سازمان «ب» را گیرنده (و پاسخگو) کند؛ او یادداشت‌های داخلی را می‌دید."""
    from app.core.exceptions import ForbiddenError
    a, outsider, staff, member, org = "actor", "outsider", "staff1", "member1", "org-A"
    m = {(a, org): "member", (staff, org): "staff", (member, org): "member", (outsider, "org-B"): "org_admin"}
    base = dict(actor_id=a, target_scope="organization", target_org_id=org)
    _authorize(m, target_user_id=None, **base)                     # بی گیرنده: مثل قبل
    _authorize(m, target_user_id=staff, **base)                    # کارشناسِ همین سازمان: مجاز
    for bad in (outsider, member):
        with pytest.raises(ForbiddenError):
            _authorize(m, target_user_id=bad, **base)
    with pytest.raises(ForbiddenError):                            # تیکت پشتیبانی سامانه گیرندهٔ دلخواه ندارد
        _authorize(m, actor_id=a, target_scope="platform", target_org_id=None, target_user_id=outsider)
    _authorize(m, actor_id=a, target_scope="platform", target_org_id=None, target_user_id=None)


def test_frontend_never_sends_ticket_recipient():
    """رفتار رابط کاربری عوض نمی‌شود: فرم تیکت گیرنده نمی‌فرستد (فقط درخواست مستقیم به API رد می‌شود)."""
    page = (FE / "app/(console)/app/tickets/page.tsx").read_text(encoding="utf-8")
    call = page[page.index("await createTicket({"):]
    assert "targetUserId" not in call[:call.index("});")]


# ═══ H02 — سقف ۵ تلاشِ کد بازیابی ایمیلی با درخواست هم‌زمان دور زده می‌شد ══════════════════════════════
class _SlowRedis:
    """Redis جانشین که پیش از هر کار نوبت را می‌دهد (await) تا هم‌زمانیِ واقعی بازسازی شود."""
    def __init__(self, data: dict):
        self.d = dict(data)

    async def _yield(self):
        await asyncio.sleep(0)
        await asyncio.sleep(0)

    async def get(self, k):
        await self._yield()
        return self.d.get(k)

    async def set(self, k, v, ex=None):
        await self._yield()
        self.d[k] = v

    async def incr(self, k):
        self.d[k] = int(self.d.get(k, 0)) + 1          # اتمی، مثل Redis
        await self._yield()
        return self.d[k]

    async def expire(self, k, t):
        await self._yield()

    async def ttl(self, k):
        await self._yield()
        return 500

    async def delete(self, *ks):
        await self._yield()
        for k in ks:
            self.d.pop(k, None)


def _reset_env(redis, audits, user):
    from fastapi import HTTPException

    class _Audit:
        def __init__(self, db, request=None):
            pass

        async def log(self, *a, **k):
            audits.append(k)

    class _Res:
        def scalars(self):
            return self

        def first(self):
            return user

    class _DB:
        async def execute(self, q):
            return _Res()

        async def commit(self):
            pass

    async def _noop(*a, **k):
        return None

    env = {
        "HTTPException": HTTPException, "json": json, "hmac": __import__("hmac"), "MAX_ATTEMPTS": 5, "CODE_TTL": 600,
        "_key": lambda e: "pwreset:" + e, "_attempts_key": lambda e: "pwreset:" + e + ":a",
        "_mac": lambda e, c, legacy=False: f"{'L' if legacy else 'N'}:{e}:{c}",
        "AuditService": _Audit, "AuditAction": _Any(), "AuditSeverity": _Any(), "select": lambda *a: _Any(), "func": _Any(),
        "User": _Any(), "hash_password": lambda p: "hashed:" + p, "revoke_all_for_user": _noop, "clear_login_lockout": _noop,
    }
    fn = _exec_fn("modules/identity/api/password_reset.py", "reset_with_email_code", env)
    redis_mod = types.ModuleType("app.core.redis")

    async def get_redis():
        return redis
    redis_mod.get_redis = get_redis
    return fn, redis_mod, _DB()


def test_email_reset_attempt_limit_holds_under_parallel_requests():
    email, right = "a@b.c", "123456"
    redis = _SlowRedis({"pwreset:" + email: json.dumps({"mac": f"N:{email}:{right}", "attempts": 0})})
    audits: list = []
    user = types.SimpleNamespace(id="u1", email=email, org_id=None, is_active=True, hashed_password="old",
                                 refresh_token_hash="x")
    fn, redis_mod, db = _reset_env(redis, audits, user)

    async def guess(code):
        body = types.SimpleNamespace(email=email, code=code, new_password="New-Passw0rd!")
        try:
            return await fn(body, None, db)
        except Exception as e:  # noqa: BLE001
            return e

    async def burst():
        return await asyncio.gather(*(guess(f"{i:06d}") for i in range(30)))

    with _modules(**{"app.core.redis": redis_mod}):
        asyncio.run(burst())
        checked = [a for a in audits if (a.get("details") or {}).get("reason") == "wrong_code"]
        assert len(checked) <= 5, f"{len(checked)} حدسِ نادرست سنجیده شد (سقف ۵)"
        # پس از تمام شدن تلاش‌ها حتی کد درست هم پذیرفته نمی‌شود (باید کد تازه بگیرد)
        res = asyncio.run(guess(right))
        assert getattr(res, "status_code", None) in (400, 429) and user.hashed_password == "old"


def test_email_reset_still_works_and_is_single_use():
    email, right = "a@b.c", "654321"
    redis = _SlowRedis({"pwreset:" + email: json.dumps({"mac": f"N:{email}:{right}", "attempts": 0})})
    audits: list = []
    user = types.SimpleNamespace(id="u1", email=email, org_id=None, is_active=True, hashed_password="old",
                                 refresh_token_hash="x")
    fn, redis_mod, db = _reset_env(redis, audits, user)
    body = types.SimpleNamespace(email=email, code=right, new_password="New-Passw0rd!")
    with _modules(**{"app.core.redis": redis_mod}):
        out = asyncio.run(fn(body, None, db))
        assert "message" in out and user.hashed_password == "hashed:New-Passw0rd!" and user.refresh_token_hash is None
        assert not [k for k in redis.d if k.startswith("pwreset:")]            # کد و شمارنده هر دو پاک شدند
        from fastapi import HTTPException
        with pytest.raises(HTTPException):
            asyncio.run(fn(body, None, db))                                     # یک‌بارمصرف


def test_new_reset_code_resets_attempt_counter():
    src = _fn_src("modules/identity/api/password_reset.py", "send_email_code")
    assert "_attempts_key(email)" in src and src.index("r.set(_key(email)") < src.index("_attempts_key(email)")


# ═══ H03 — کسی که حساب داشت با لینک دعوت عضو نمی‌شد ═════════════════════════════════════════════════════
def test_invite_join_decision():
    mr = _load("modules/iam/services/membership_rules.py", "qx_mr41")
    d = mr.invite_join_decision
    assert d(None) == "new" and d("left") == "rejoin" and d("active") == "already"
    for st in ("suspended", "removed", "weird", ""):
        assert d(st) == "blocked", st          # لینک تصمیمِ مدیر (تعلیق یا برداشتن) را برنمی‌گرداند
    assert "سرور" not in mr.INVITE_JOIN_BLOCKED


class _Membership:
    user_id = org_id = status = _Any()     # ستون‌ها برای where(...)؛ هر ردیف مقدار خودش را دارد

    def __init__(self, **kw):
        self.id = uuid.uuid4()
        self.status = "active"
        self.left_at = "x"
        self.__dict__.update(kw)


def _run_join(prior_status=None, user_org=None, default_role="member", seats_ok=True):
    from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
    org = uuid.uuid4()
    link = types.SimpleNamespace(id=uuid.uuid4(), org_id=org, default_org_role=default_role, default_department_id=None,
                                 created_by="admin", used_count=0, default_tag=None)
    prior = None if prior_status is None else _Membership(user_id="me", org_id=org, status=prior_status, org_role="member")
    user = types.SimpleNamespace(id="me", org_id=user_org, role="viewer")
    trace = {"elevated": 0, "inside": [], "added": [], "seat": 0}

    @contextlib.asynccontextmanager
    async def elevated(db):
        trace["elevated"] += 1
        yield

    class _Res:
        def __init__(self, v):
            self.v = v

        def scalar_one_or_none(self):
            return self.v

        def first(self):
            return None

    class _DB:
        async def execute(self, q):
            trace["inside"].append(trace["elevated"])
            return _Res(prior)

        async def get(self, model, pk):
            return user

        def add(self, row):
            trace["added"].append(row)

        async def flush(self):
            pass

    async def usable(db, code):
        trace["inside"].append(trace["elevated"])
        return link

    async def require_user_seat(db, org_id, role, exclude_user=None):
        trace["seat"] += 1
        if not seats_ok:
            raise ForbiddenError("ظرفیت")

    rls = types.ModuleType("app.core.rls"); rls.elevated = elevated
    eg = types.ModuleType("app.services.entitlement_guard"); eg.require_user_seat = require_user_seat
    um = types.ModuleType("app.models.user"); um.User = _Any()
    mr = _load("modules/iam/services/membership_rules.py", "qx_mr42")
    svc_pkg = sys.modules.get("app.services") or types.ModuleType("app.services")
    env = {"select": lambda *a: _Any(), "OrganizationMembership": _Membership, "UserOrgTag": _Any(),
           "_usable_referral_link": usable, "ConflictError": ConflictError, "ForbiddenError": ForbiddenError,
           "NotFoundError": NotFoundError, "ValidationError": ValidationError, "uuid": uuid}
    fn = _exec_fn("modules/iam/services/user_management_service.py", "join_referral_link", env)
    with _modules(**{"app.core.rls": rls, "app.services.entitlement_guard": eg, "app.models.user": um,
                     "app.services.membership_rules": mr, "app.services": svc_pkg}):
        setattr(svc_pkg, "entitlement_guard", eg)
        setattr(svc_pkg, "membership_rules", mr)
        try:
            out = asyncio.run(fn(_DB(), "Ab12Cd34", "me"))
        finally:
            for n in ("entitlement_guard", "membership_rules"):
                if hasattr(svc_pkg, n) and getattr(svc_pkg, n) in (eg, mr):
                    delattr(svc_pkg, n)
    return out, link, user, prior, trace


def test_existing_user_without_org_joins_with_invite_link():
    (link, row, primary), link0, user, _, trace = _run_join(prior_status=None, user_org=None)
    assert primary is True and user.org_id == link0.org_id and link0.used_count == 1
    assert row.status == "active" and row.org_role == "member" and trace["added"] == [row] and trace["seat"] == 1
    assert trace["elevated"] == 1 and all(x == 1 for x in trace["inside"])    # فقط درون «در حال شناختن»


def test_member_of_another_org_joins_as_secondary_and_keeps_primary():
    own = uuid.uuid4()
    (link, row, primary), link0, user, _, _ = _run_join(prior_status=None, user_org=own)
    assert primary is False and user.org_id == own and user.role == "viewer" and link0.used_count == 1


def test_invite_link_never_undoes_suspension_or_removal():
    from app.core.exceptions import ConflictError, ForbiddenError
    for st in ("suspended", "removed"):
        with pytest.raises(ForbiddenError):
            _run_join(prior_status=st)
    with pytest.raises(ConflictError):
        _run_join(prior_status="active")
    (link, row, primary), link0, _, prior, trace = _run_join(prior_status="left")   # خودش رفته بود: برمی‌گردد
    assert row is prior and prior.status == "active" and prior.left_at is None and trace["added"] == []
    with pytest.raises(ForbiddenError):
        _run_join(prior_status=None, seats_ok=False)                            # سقف کاربرِ لایسنس


def test_join_endpoint_is_wired_for_signed_in_users():
    src = source(APP / "modules/iam/api/user_management.py")
    tree = ast.parse(src)
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == "join_with_referral_link")
    dec = ast.unparse(fn.decorator_list[0])
    assert "'/referral-links/redeem'" in dec and "rate_limit(" in dec
    body = ast.unparse(fn)
    assert "Depends(get_current_user)" in body and "svc.join_referral_link(" in body and "AuditService(" in body
    j = _fn_src("modules/iam/services/user_management_service.py", "join_referral_link")
    assert "async with elevated(db)" in j and "invite_join_decision(" in j and "require_user_seat(" in j
    # فرانت: کارت پیوستن در داشبوردِ بی‌سازمان و در صفحهٔ لینک برای کسی که واردشده است؛ و قرارداد API
    assert "<JoinInviteCard />" in (FE / "app/(console)/app/dashboard/page.tsx").read_text(encoding="utf-8")
    reg = (FE / "app/(auth)/register/page.tsx").read_text(encoding="utf-8")
    assert "refCode && session" in reg and "JoinInviteCard initialCode={refCode}" in reg
    assert "'/user-mgmt/referral-links/redeem'" in (FE / "lib/api/endpoints.ts").read_text(encoding="utf-8")
    card = (FE / "components/org/CreateOrgCard.tsx").read_text(encoding="utf-8")
    assert "با همان لینک ثبت‌نام کنید" not in card       # راهنمای نادرست برای کسی که حساب دارد


# ═══ H04 — سقف استفادهٔ لینک دعوت بی قفل ردیف ══════════════════════════════════════════════════════════
def test_referral_link_row_is_locked_on_every_use():
    u = _fn_src("modules/iam/services/user_management_service.py", "_usable_referral_link")
    assert ".with_for_update()" in u and "used_count >= link.max_uses" in u
    assert "_usable_referral_link(db, code)" in _fn_src("modules/iam/services/user_management_service.py", "redeem_referral_link")
    assert "_usable_referral_link(db, code)" in _fn_src("modules/iam/services/user_management_service.py", "join_referral_link")


# ═══ H05 — حلقه در سلسله‌مراتب سازمان‌ها ═════════════════════════════════════════════════════════════════
def test_hierarchy_cycle_rule():
    r = _load("modules/org_hierarchy/services/org_hierarchy_rules.py", "qx_ohr")
    a, b, c, d = "A", "B", "C", "D"
    assert r.link_creates_cycle(a, a, []) is True                    # خودش
    assert r.link_creates_cycle(b, a, [a]) is True                   # الف مادرِ ب است؛ ب ← الف حلقه
    assert r.link_creates_cycle(c, a, [b, a]) is True                # الف ← ب ← ج؛ ج ← الف حلقهٔ سه‌تایی
    assert r.link_creates_cycle(a, d, [b, c]) is False
    assert r.link_creates_cycle(b, c, [a]) is False                  # دو مادر برای یک سازمان (DAG) مجاز


def test_hierarchy_cycle_check_runs_on_request_and_accept():
    from app.core.exceptions import ValidationError
    r = _load("modules/org_hierarchy/services/org_hierarchy_rules.py", "qx_ohr2")
    graph = {"B": ["A"], "C": ["B"]}                                  # الف ← ب ← ج

    async def get_ancestor_org_ids(db, org):
        out, frontier = [], [org]
        while frontier:
            nxt = [p for o in frontier for p in graph.get(o, []) if p not in out]
            out += nxt
            frontier = nxt
        return out
    pkg = sys.modules.get("app.services") or types.ModuleType("app.services")
    fn = _exec_fn("modules/org_hierarchy/services/org_hierarchy_service.py", "_forbid_cycle",
                  {"get_ancestor_org_ids": get_ancestor_org_ids, "ValidationError": ValidationError, "uuid": uuid})
    with _modules(**{"app.services.org_hierarchy_rules": r, "app.services": pkg}):
        setattr(pkg, "org_hierarchy_rules", r)
        try:
            asyncio.run(fn(None, "C", "D"))                             # ج ← د: مجاز
            for parent, child in (("C", "A"), ("B", "A"), ("A", "A")):
                with pytest.raises(ValidationError):
                    asyncio.run(fn(None, parent, child))
        finally:
            if getattr(pkg, "org_hierarchy_rules", None) is r:
                delattr(pkg, "org_hierarchy_rules")
    req = _fn_src("modules/org_hierarchy/services/org_hierarchy_service.py", "request_link")
    assert "_forbid_cycle(db, parent_id, child_id)" in req
    resp = _fn_src("modules/org_hierarchy/services/org_hierarchy_service.py", "respond_link")
    assert "_forbid_cycle(db, link.parent_org_id, link.child_org_id)" in resp
    assert resp.index("_forbid_cycle(") < resp.index("link.status = ")


# ═══ H06 — میانگین NPV سازمان طرح‌های حذف‌شده را هم می‌شمرد ═══════════════════════════════════════════════
def test_org_stats_average_npv_ignores_deleted_plans():
    src = _fn_src("modules/iam/api/users.py", "org_stats")
    avg = src[src.index("func.avg(Proposal.kpi_npv)"):]
    assert "Proposal.is_deleted == False" in avg[:avg.index(")).scalar_one()")]
    assert "if avg_npv is not None" in src


# ═══ H07 — بازگشت پس از ورود (?next=) به سایت دیگر ════════════════════════════════════════════════════════
def test_login_redirect_only_to_same_site():
    login = (FE / "app/(auth)/login/page.tsx").read_text(encoding="utf-8")
    assert "safeNextPath(params.get('next'))" in login and "params.get('next') ||" not in login
    auth = (FE / "lib/auth.ts").read_text(encoding="utf-8")
    assert "export function safeNextPath(" in auth


# ═══ H08 — پیام‌های تازه ترجمه دارند ═══════════════════════════════════════════════════════════════════
def test_new_messages_have_english():
    cat = json.loads((APP / "i18n_en.json").read_text(encoding="utf-8"))
    tr = _load("modules/tickets/services/ticket_rules.py", "qx_tr2")
    ohr = _load("modules/org_hierarchy/services/org_hierarchy_rules.py", "qx_ohr3")
    mr = _load("modules/iam/services/membership_rules.py", "qx_mr43")
    for m in (tr.PLATFORM_TARGET_USER_FORBIDDEN, tr.ORG_RECIPIENT_FORBIDDEN, ohr.CYCLE_FORBIDDEN,
              mr.INVITE_JOIN_BLOCKED, mr.INVITE_ALREADY_MEMBER):
        assert m in cat and cat[m] and not any("؀" <= ch <= "ۿ" for ch in cat[m]), m
    fe = (ROOT / "packages/i18n/src/catalog.ts").read_text(encoding="utf-8")   # phase 5 path
    for m in ("پیوستن به سازمان با لینک دعوت", "لینک یا کد دعوت", "پیوستن به سازمان", "به سازمان پیوستید.",
              "کد یا لینک دعوت معتبر نیست.", "وارد شوید تا با همین لینک عضو شوید", "از قبل حساب دارید؟"):
        assert f'"{m}":' in fe, m
