"""v8.3.10 — فاز ۱ برنامهٔ بلوغ معماری (بی دست زدن به ماژول لایسنس).

  RLS مرحلهٔ ۲  مهاجرت 036: تیکت‌ها، پشتیبانان، تنظیمات سراسری
                 (آزمون زنده روی PostgreSQL: infra/scripts/db-clean/tests/test_rls_live.py + rls_v8310_cases.py)
بقیهٔ بخش‌ها در همین فایل.
"""
from __future__ import annotations

from _src import resolve, source  # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
import ast
import importlib.util
import os
import sys
import types
from pathlib import Path

ROOT = Path(os.environ.get("QX_REPO_ROOT") or Path(__file__).resolve().parents[3])
M036 = ROOT / "apps/api/alembic/versions/036_plus_rls_tickets_config.py"

# جدول‌ها و فایل‌های ماژول لایسنس، پرداخت و پیامک — به درخواست صاحب پروژه در این دور دست نمی‌خورند
LICENSING_TABLES = ("license_plans", "plan_categories", "addon_rates", "discount_codes", "payment_gateway_configs",
                    "sms_provider_configs_v2", "phone_otps", "terms_acceptances", "licenses", "purchase_requests",
                    "payment_transactions")


def read(rel: str) -> str:
    return source((ROOT / rel))


def _load_036():
    calls: list[str] = []
    alembic = types.ModuleType("alembic")
    alembic.op = types.SimpleNamespace(  # type: ignore[attr-defined]
        execute=lambda s: calls.append(str(s)),
        get_bind=lambda: types.SimpleNamespace(exec_driver_sql=lambda q: types.SimpleNamespace(scalar=lambda: 1)))
    saved = sys.modules.get("alembic")
    sys.modules["alembic"] = alembic
    try:
        spec = importlib.util.spec_from_file_location("m036", M036)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)  # type: ignore[union-attr]
    finally:
        if saved is not None:
            sys.modules["alembic"] = saved
        else:
            sys.modules.pop("alembic", None)
    return m, calls


# ───────────────────────── RLS مرحلهٔ ۲
def test_036_chain_scope_and_one_statement_per_execute():
    m, calls = _load_036()
    assert m.down_revision == "035_plus_rls_coverage"
    downs = {}                                       # revision ← down_revision
    for p in (ROOT / "apps/api/alembic/versions").glob("[0-9][0-9][0-9]_*.py"):
        vals = {getattr(n.targets[0], "id", ""): getattr(n.value, "value", None)
                for n in ast.parse(source(p)).body if isinstance(n, ast.Assign)}
        downs[vals["revision"]] = vals["down_revision"]
    assert [r for r, d in downs.items() if d == "035_plus_rls_coverage"] == ["036_plus_rls_tickets_config"]
    # زنجیره یک‌خطی: هیچ دو مهاجرتی یک والد ندارند و فقط یک سر هست
    parents = [d for d in downs.values() if d]
    heads = [r for r in downs if r not in parents]                      # سرِ زنجیره همان تازه‌ترین شماره (037، 038، …)
    assert len(parents) == len(set(parents)) and heads == [max(downs)], heads
    assert len(m.NEW_TABLES) == 12 and not set(m.NEW_TABLES) & set(LICENSING_TABLES)
    assert m.NO_FORCE == ("ticket_participants",)
    m.upgrade()
    up = list(calls)
    calls.clear()
    m.downgrade()
    for s in up + calls:                                  # asyncpg: یک فرمان در هر op.execute
        body = s.split("$$")
        outside = body[0] + (body[2] if len(body) > 2 else "")
        assert outside.strip().rstrip(";").count(";") == 0, s[:120]
    joined = "\n".join(up)
    assert not any(f" {t} " in joined or f" {t}\n" in joined for t in LICENSING_TABLES)
    assert "SECURITY DEFINER SET search_path = public, pg_temp" in joined     # تابع شرکت‌کننده: بی ربودن search_path
    assert "ALTER TABLE ticket_participants NO FORCE ROW LEVEL SECURITY" in joined
    assert "ON CONFLICT (id) DO NOTHING" in joined                             # ردیف یکتای platform_toggles


def test_ticket_policy_mirrors_can_view_ticket():
    """هر راهی که services/ticket_service.py › can_view_ticket تیکت را نشان می‌دهد، در سیاست هم باشد (RLS تنگ‌تر از برنامه نشود)."""
    m, _ = _load_036()
    src = read("apps/api/app/modules/tickets/services/ticket_service.py")
    fn = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.AsyncFunctionDef) and n.name == "can_view_ticket")
    body = ast.unparse(fn)
    rules = {
        "ticket.created_by == user_id": "created_by::text = qx_current_user()",
        "ticket.assigned_to == user_id": "assigned_to::text = qx_current_user()",
        "TicketParticipant.user_id == user_id": "qx_ticket_participant(id)",
        "is_support_agent(db, user_id)": "target_scope = 'platform' AND qx_support_agent()",
        "get_active_membership(db, user_id, ticket.target_org_id)": "qx_org_member(target_org_id)",
        "system_role == 'super_admin'": "qx_rls_open()",
    }
    for app_rule, sql in rules.items():
        assert app_rule in body, f"قاعدهٔ برنامه عوض شده؛ سیاست 036 را هم ببینید: {app_rule}"
        assert sql in m.TICKET_EXPR, sql
    # list_tickets هم: سازنده، مسئول، سازمان‌های کارمندی، پلتفرم برای کارشناس — همه زیرمجموعهٔ سیاست
    lst = read("apps/api/app/modules/tickets/api/tickets.py")
    for cond in ("Ticket.created_by == user.user_id", "Ticket.assigned_to == user.user_id",
                 "Ticket.target_org_id.in_(staff_org_ids)", 'Ticket.target_scope == "platform"'):
        assert cond in lst


def test_platform_toggles_and_site_content_writes_stay_super_admin_only_in_code():
    """سیاست «نوشتن فقط مدیر پلتفرم» فقط وقتی بی‌خطر است که کد هم جز مدیر پلتفرم و کار سیستمی ننویسد."""
    plat = read("apps/api/app/modules/platform/api/platform.py")
    assert 'if user.role != "super_admin":' in plat.split("async def write_toggles")[1].split("row = await _row(db)")[0]
    site = read("apps/api/app/modules/site/api/site_content.py")
    for fn in ("async def write_site_content", "async def rollback"):
        part = site.split(fn)[1][:900] if fn in site else ""
        if part:
            assert 'user.role != "super_admin"' in part, fn
    tk = read("apps/api/app/modules/tickets/api/tickets.py")
    for fn in ("async def tag_support_agent", "async def untag_support_agent"):
        assert 'require_role("super_admin")' in tk.split(fn)[1][:600], fn
    um = read("apps/api/app/modules/iam/services/user_management_service.py")
    assert "db.add(Permission(" in um and "seed_permissions" in read("apps/api/app/main.py")   # فقط هنگام راه‌اندازی (سیستمی)


# ───────────────────────── سخت‌گیری کانتینرها
def test_containers_no_new_privileges_and_app_services_drop_all_caps():
    import re

    import yaml

    comp = yaml.safe_load(read("infra/compose/docker-compose.prod.yml"))["services"]
    app_images = {"api": "apps/api/Dockerfile", "worker": "apps/api/Dockerfile", "beat": "apps/api/Dockerfile",
                  "budget": "apps/api/Dockerfile", "web": "apps/panel/Dockerfile"}
    for name, svc in comp.items():
        assert svc.get("security_opt") == ["no-new-privileges:true"], name
        assert not svc.get("privileged") and svc.get("user") in (None,), name
        if name in app_images:
            assert svc.get("cap_drop") == ["ALL"], name
            # بی‌خطر فقط چون فرایند کاربر غیرroot است: آخرین USER در Dockerfile
            users = re.findall(r"^USER\s+(\S+)", read(app_images[name]), re.M)
            assert users and users[-1] not in ("root", "0"), (name, users)
        else:
            # db، redis و caddy با root آغاز می‌شوند و خودشان دسترسی را پایین می‌آورند؛ capabilityشان دست نمی‌خورد
            assert "cap_drop" not in svc, name
    assert set(comp) == set(app_images) | {"db", "redis", "caddy"}
    # هیچ اسکریپتی فرمانی را با root درون کانتینرهای برنامه اجرا نمی‌کند (cap_drop آن را می‌شکست)
    for sh in ROOT.glob("**/*.sh"):
        if "node_modules" in sh.parts:
            continue
        txt = sh.read_text(encoding="utf-8", errors="ignore")
        assert not re.search(r"exec\s+(-T\s+)?(-u|--user)\s+(root|0)\b", txt), sh


# ───────────────────────── شناسهٔ درخواست و لاگ ممیزی
def _load_pure(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, resolve(ROOT / rel))   # restructure: follow a module alias
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)  # type: ignore[union-attr]
    return m


def test_correlation_id_header_is_validated_core_and_budget():
    import re

    c = _load_pure("apps/api/app/core/correlation.py", "qx_corr")
    uid = "3f2b8c1e-9a4d-4e7b-8c2a-1b2c3d4e5f60"
    assert c.safe_correlation_id(uid) == uid and c.safe_correlation_id("req-42") == "req-42"
    for bad in ("a" * 37, "x\nAUDIT: forged", "<script>", "", None, "a b"):
        out = c.safe_correlation_id(bad)
        assert out != bad and re.fullmatch(r"[0-9a-f-]{36}", out), bad
    mw = read("apps/api/app/middleware/security.py")
    assert "safe_correlation_id(request.headers.get(self.header_name))" in mw
    # ستون audit_logs.correlation_id همان اندازهٔ MAX_LEN است
    au = read("apps/api/app/core/audit.py")
    assert "correlation_id: Mapped[str | None] = mapped_column(String(36))" in au and c.MAX_LEN == 36
    # لایهٔ سنجهٔ هسته و بودجه (بیرونی‌ترین لایه) هم همان قاعده را دارد — اجرای واقعی ASGI
    import asyncio
    for rel in ("apps/api/app/core/metrics_lite.py", "apps/api/budget_svc/metrics_lite.py"):
        ml = _load_pure(rel, "qx_ml_" + rel.split("/")[0])
        seen: dict = {}

        async def app(scope, receive, send, ml=ml, seen=seen):
            seen["cid"] = ml.CORRELATION.get()
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b""})

        mw = ml.MetricsMiddleware(app, service="t")
        for raw, keep in ((b"req-42", True), (b"a" * 37, False), (b"x y", False), (b"<b>", False)):
            out: list = []

            async def send(msg, out=out):
                out.append(msg)

            async def receive():
                return {"type": "http.request"}
            asyncio.run(mw({"type": "http", "path": "/x", "method": "GET", "headers": [(b"x-correlation-id", raw)]},
                           receive, send))
            hdr = dict(out[0]["headers"])[b"x-correlation-id"].decode()
            assert (hdr == raw.decode()) is keep and hdr == seen["cid"] and re.fullmatch(r"[A-Za-z0-9._-]{1,36}", hdr), (rel, raw)


def test_audit_log_values_fit_their_columns():
    """مقدار بلندتر از ستون، کل تراکنش را می‌شکست (روی PostgreSQL: value too long ← current transaction is aborted)."""
    import re

    au = read("apps/api/app/core/audit.py")
    model = au.split("class AuditLog(Base):")[1].split("class AuditService")[0]
    sizes = {m.group(1): int(m.group(2)) for m in re.finditer(r"(\w+): Mapped\[[^\]]+\] = mapped_column\(String\((\d+)\)", model)}
    log = au.split("async def log(")[1].split("self.db.add(entry)")[0]
    for col, n in sizes.items():
        if col == "severity":           # فقط مقدارهای ثابت AuditSeverity
            continue
        if col == "user_agent":
            assert "ua[:500]" in au
            continue
        line = next(ln for ln in log.splitlines() if ln.strip().startswith(f"{col}="))
        assert f"[:{n}]" in line, (col, line)


ADMIN_AUDITED = {
    "backup.py": ("trigger_platform_backup", "trigger_org_backup", "set_org_backup_config"),
    "proposals.py": ("delete_proposal", "unlock_proposal"),
    "tickets.py": ("update_category",),
    "trash.py": ("update_trash_settings",),
    "user_management.py": ("remove_tag", "update_department", "delete_department", "set_user_department",
                           "toggle_referral_link", "delete_referral_link"),
    "validation.py": ("create_rule", "update_rule", "delete_rule", "clear_override"),
}


def test_admin_actions_are_audited():
    n = 0
    for f, fns in ADMIN_AUDITED.items():
        t = ast.parse(read(f"apps/api/app/routers/{f}"))
        defs = {d.name: d for d in t.body if isinstance(d, ast.AsyncFunctionDef)}
        for fn in fns:
            d = defs[fn]
            src = ast.unparse(d)
            assert "AuditService(db" in src and ".log(" in src, (f, fn)
            if "AuditService(db, request)" in src:
                params = [a.arg for a in d.args.args + d.args.kwonlyargs]
                ann = {a.arg: ast.unparse(a.annotation) if a.annotation else "" for a in d.args.args + d.args.kwonlyargs}
                assert "request" in params and ann["request"] == "Request", (f, fn)
            n += 1
    assert n == 17


def test_no_new_admin_write_endpoint_without_audit():
    """هر مسیر نوشتنیِ مدیر (super_admin یا مدیر سازمان) لاگ ممیزی دارد؛ licensing.py به خواست صاحب پروژه بیرون است."""
    missing = []
    from _src import api_router_files   # v8.4.0: files inside router packages too; phase 4: and controllers in app/modules/*/api
    for name, p in api_router_files(ROOT / "apps/api/app"):
        if name == "licensing.py" or name.startswith(("licensing/", "modules/licensing/api/")):   # phase 4: same exclusion after the move
            continue
        t = ast.parse(source(p))
        for d in t.body:
            if not isinstance(d, ast.AsyncFunctionDef):
                continue
            if not any(isinstance(x, ast.Call) and getattr(x.func, "attr", "") in ("post", "put", "patch", "delete")
                       for x in d.decorator_list):
                continue
            body = ast.unparse(d)
            admin = any(k in body for k in ("super_admin", "require_role", "_require_org_admin", "require_org_admin_or_super",
                                            "require_permission", "org_admin"))
            audited = "AuditService" in body or "audit" in body.lower() or "_apply_profile_update" in body
            if admin and not audited:
                missing.append(f"{name}:{d.name}")
    assert not missing, missing


# ── ۲FA اجباری مدیران سازمان (QX-SEC-12) و رضایت هوش مصنوعی بیرونی (QX-LLM-01) ────────────────────────────────

def _func(rel: str, name: str) -> ast.AsyncFunctionDef | ast.FunctionDef:
    tree = ast.parse(read(rel))
    return next(n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)


def test_org_admin_mfa_gate_sits_between_sa_gate_and_rls():
    src = ast.get_source_segment(read("apps/api/app/core/security.py"), _func("apps/api/app/core/security.py", "get_current_user"))
    i_sa = src.index("admin_guard.mfa_blocked(")
    i_org = src.index("org_security.admin_mfa_required(")
    i_rls = src.index("await apply_rls(")
    assert i_sa < i_org < i_rls, "دروازهٔ سازمان باید پس از دروازهٔ مدیر پلتفرم و پیش از apply_rls (حالت RESOLVING) باشد"
    gate = src[src.rindex("if (", 0, i_org):i_rls]
    assert "not user_row.totp_secret" in gate and 'user_row.role != "super_admin"' in gate
    assert "admin_guard.mfa_path_open(request.url.path, request.method)" in gate, "مسیرهای حساب و راه‌اندازی ۲FA باید باز بمانند"
    assert "org_security.ORG_MFA_HEADER_VALUE" in gate and "admin_guard.MFA_HEADER" in gate
    # کلید API (برنامه‌ها) پیش از این دروازه برمی‌گردد و از آن اثر نمی‌گیرد
    assert src.index("_user_from_api_key(") < i_org


def test_org_mfa_defaults_off_and_messages_are_translated():
    tree = ast.parse(read("apps/api/app/modules/iam/services/org_security.py"))   # sqlalchemy در این محیط نیست؛ ثابت‌ها از متن
    consts = {t.id: ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
              for t in n.targets if isinstance(t, ast.Name) and t.id.isupper()}
    osec = types.SimpleNamespace(**consts)
    assert osec.DEFAULTS == {"require_admin_2fa": False, "external_ai_allowed": True}, "پیش‌فرض‌ها همان رفتار پیشین است"
    assert osec.ORG_MFA_HEADER_VALUE == "org-setup-required"
    import json
    en = json.loads(read("apps/api/app/i18n_en.json"))
    for msg in (osec.ORG_MFA_MSG, osec.ENABLE_NEEDS_OWN_2FA):
        assert msg in en and en[msg].strip(), msg
    m037 = read("apps/api/alembic/versions/037_plus_org_security_settings.py")
    assert "require_admin_2fa BOOLEAN NOT NULL DEFAULT false" in m037 and "external_ai_allowed BOOLEAN NOT NULL DEFAULT true" in m037
    assert "FOR SELECT USING (true)" in m037, "تصمیم سازمان باید برای هر بینندهٔ طرح خوانده شود"
    assert not any(t in m037 for t in LICENSING_TABLES)


def test_put_refuses_enabling_without_own_2fa_and_audits():
    src = ast.get_source_segment(read("apps/api/app/modules/iam/api/user_management.py"),
                                 _func("apps/api/app/modules/iam/api/user_management.py", "put_org_security_settings"))
    assert src.index("require_org_admin_or_super(") < src.index("ENABLE_NEEDS_OWN_2FA") < src.index("db.add(row)")
    assert 'body.require_admin_2fa and not before["require_admin_2fa"] and user.role != "super_admin"' in src
    assert '"org.security_settings.updated"' in src and "AuditSeverity.HIGH if loosened" in src
    get_src = ast.get_source_segment(read("apps/api/app/modules/iam/api/user_management.py"),
                                     _func("apps/api/app/modules/iam/api/user_management.py", "get_org_security_settings"))
    assert "require_org_admin_or_super(" in get_src


def test_every_ai_request_carries_the_org_decision():
    sites = {"apps/api/app/modules/ai_analytics/api/ai.py": 3, "apps/api/app/modules/reports/api/reports.py": 1, "apps/api/app/tasks.py": 1,
             "apps/api/app/modules/ai_analytics/services/ai_service.py": 1}
    for rel, want in sites.items():
        tree = ast.parse(read(rel))
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "AIAnalysisRequest"]
        assert len(calls) == want, (rel, len(calls))
        for c in calls:
            assert any(k.arg == "external_ai_allowed" for k in c.keywords), f"{rel}:{c.lineno} تصمیم سازمان را نمی‌فرستد"


def test_ai_service_never_calls_openai_when_org_disallows(monkeypatch):
    import asyncio
    from app.services import ai_service as ais

    calls, store = [], {}

    class Cache:
        async def get(self, k):
            return store.get(k)

        async def set(self, k, v, ttl=None):
            store[k] = v

    class OpenAI:
        async def complete(self, **kw):
            calls.append(kw)
            return '{"summary": "x"}'

    monkeypatch.setattr(ais, "_ai_cache", Cache())
    monkeypatch.setattr(ais, "settings", types.SimpleNamespace(openai_api_key="sk-test", ai_cache_ttl=60))
    svc = ais.AIService.__new__(ais.AIService)
    svc._openai, svc._sanitizer, svc._fallback = OpenAI(), ais.DataSanitizer(), ais.RuleBasedAnalyzer()
    calc = {"kpis": {"npv": 1_000_000, "irr": 0.2, "payback_years": 3}, "annual_table": []}
    prop = {"title": "طرح آزمون", "products": []}

    def req(allowed, **kw):
        return ais.AIAnalysisRequest(proposal_id="p1", analysis_type=ais.AnalysisType.EXECUTIVE_SUMMARY,
                                     proposal_data=prop, calculation_result=calc, external_ai_allowed=allowed, **kw)

    r = asyncio.run(svc.analyze(req(False)))
    assert calls == [] and r.source == "rule_based_fallback" and not r.from_cache
    assert list(store) and all(k.endswith(":local") for k in store), store.keys()
    # نتیجهٔ OpenAI که پیش‌تر (پیش از خاموش شدن) در حافظه مانده، به سازمانِ خاموش داده نمی‌شود — و برعکس
    store.clear()
    asyncio.run(svc.analyze(req(True)))
    assert len(calls) == 1 and not any(k.endswith(":local") for k in store)
    r = asyncio.run(svc.analyze(req(False)))
    assert len(calls) == 1 and r.source == "rule_based_fallback" and not r.from_cache

    async def stream():
        return [c async for c in svc.stream_analysis(req(False))]
    out = asyncio.run(stream())
    assert len(calls) == 1 and out, "جریان (stream) هم نباید به OpenAI برود"


def test_frontend_handles_org_mfa_reason():
    client = read("apps/panel/src/lib/api/client.ts")
    assert "'org-setup-required'" in client and "MfaReason" in client
    shell = read("apps/panel/src/components/shell/AppShell.tsx")
    assert "mfa=${reason === 'org' ? 'org' : 'required'}" in shell or "reason==='org'?'org':'required'" in shell.replace(" ", "")
    card = read("apps/panel/src/components/account/OrgSecuritySettings.tsx")
    assert "/security-settings" in card and 'data-testid="org-security"' in card
    settings_page = read("apps/panel/src/app/(console)/app/settings/page.tsx")
    assert "force2fa-live-note" in settings_page, "کلید محلیِ «اجبار ۲FA» در حالت سرور جای خود را به راهنما داده است"


# ── سنجه‌ها و پایش اختیاری (infra/monitoring) ───────────────────────────────────────────────────────

STACK = "infra/monitoring"


def test_metrics_route_label_is_bounded_and_worker_labelled():
    import asyncio
    import re
    for rel in ("apps/api/app/core/metrics_lite.py", "apps/api/budget_svc/metrics_lite.py"):
        ml = _load_pure(rel, "qx_ml2_" + rel.split("/")[0])
        ml.HTTP_REQUESTS._v.clear()

        def app_for(tpl):
            async def app(scope, receive, send):
                if tpl:
                    scope["route"] = types.SimpleNamespace(path=tpl)   # همان کاری که APIRoute.matches می‌کند
                await send({"type": "http.response.start", "status": 200 if tpl else 404, "headers": []})
                await send({"type": "http.response.body", "body": b""})
            return app

        async def receive():
            return {"type": "http.request"}

        async def send(msg):
            pass

        for i in range(200):   # ربات اسکن: ۲۰۰ نشانیِ ساختگیِ تازه
            asyncio.run(ml.MetricsMiddleware(app_for(None), service="t")(
                {"type": "http", "path": f"/api/v1/wp-admin-{i}/x{i}.php", "method": "GET", "headers": []}, receive, send))
        for pid in ("a1b2", "token-xyz", "42"):
            asyncio.run(ml.MetricsMiddleware(app_for("/api/v1/proposals/{proposal_id}"), service="t")(
                {"type": "http", "path": f"/api/v1/proposals/{pid}", "method": "GET", "headers": []}, receive, send))
        keys = set(ml.HTTP_REQUESTS._v)
        assert keys == {("t", "GET", "{unmatched}", "404"), ("t", "GET", "/api/v1/proposals/{proposal_id}", "200")}, keys
        assert ml.HTTP_REQUESTS.value("t", "GET", "{unmatched}", "404") == 200
        text = ml.render().decode()
        sample = re.compile(r'^[a-zA-Z_:][a-zA-Z0-9_:]*(\{([a-zA-Z_][a-zA-Z0-9_]*="(?:[^"\\]|\\.)*",?)*\})? -?[0-9.e+Inf]+$')
        for line in text.splitlines():
            if line and not line.startswith("#"):
                assert sample.match(line), line
                assert f'worker="{os.getpid()}"' in line, line


def _stack_yaml(rel: str):
    import yaml
    return yaml.safe_load(read(f"{STACK}/{rel}"))


def _defined_qortex_metrics() -> set[str]:
    import re
    names = {"qortex_process_start_time_seconds"}
    for rel in ("apps/api/app/core/metrics_lite.py", "apps/api/budget_svc/metrics_lite.py"):
        for kind, name in re.findall(r'= (Counter|Histogram)\("([a-z_]+)"', read(rel)):
            names |= {name} if kind == "Counter" else {f"{name}_bucket", f"{name}_count", f"{name}_sum"}
    return names


_PROMQL_WORDS = {"sum", "avg", "max", "min", "count", "topk", "rate", "increase", "histogram_quantile", "clamp_min",
                 "scalar", "by", "without", "and", "or", "unless", "on", "ignoring", "bool", "abs"}
_EXPORTER_PREFIX = ("node_", "pg_", "redis_")


def _promql_metrics(expr: str) -> set[str]:
    import re
    s = re.sub(r'"(?:[^"\\]|\\.)*"', '""', expr)            # رشته‌ها
    pairs = {"(": ")", "{": "}", "[": "]"}
    stack = []
    for ch in s:
        if ch in pairs:
            stack.append(pairs[ch])
        elif ch in pairs.values():
            assert stack and stack.pop() == ch, f"پرانتز نامتوازن: {expr}"
    assert not stack, f"پرانتز نامتوازن: {expr}"
    s = re.sub(r"\{[^}]*\}", "", s)                          # انتخابگر برچسب‌ها
    s = re.sub(r"\[[^\]]*\]", "", s)                         # بازهٔ زمانی
    s = re.sub(r"\b(by|without|on|ignoring)\s*\([^)]*\)", "", s)   # نام برچسب‌های گروه‌بندی
    words = set(re.findall(r"[a-zA-Z_:][a-zA-Z0-9_:]*", s)) - _PROMQL_WORDS
    return {w for w in words if not re.fullmatch(r"e\d*|Inf|NaN", w)}


def _all_exprs() -> list[tuple[str, str]]:
    import json
    out = [(r["alert"], r["expr"]) for g in _stack_yaml("prometheus/alerts.yml")["groups"] for r in g["rules"]]
    dash = json.loads(read(f"{STACK}/grafana/dashboards/qortex-overview.json"))
    out += [(p["title"], t["expr"]) for p in dash["panels"] for t in p["targets"]]
    return out


def test_alert_rules_and_dashboard_use_real_metrics():
    import re
    defined = _defined_qortex_metrics()
    for name, expr in _all_exprs():
        for m in _promql_metrics(expr):
            if m.startswith("qortex_"):
                assert m in defined, f"{name}: سنجهٔ {m} در metrics_lite نیست"
            else:
                assert m == "up" or m.startswith(_EXPORTER_PREFIX), f"{name}: نام ناشناخته {m}"
        if "qortex_http_requests_total" in expr or "qortex_events_total" in expr:
            assert re.search(r"\b(sum|topk)\b", expr), f"{name}: شمارنده‌های چندورکری بی sum جمع زده نشده‌اند"
        for lbl in re.findall(r"([a-z_]+)\s*(?:=~|!=|=)", re.sub(r'"(?:[^"\\]|\\.)*"', '""', expr)):
            if "qortex_" in expr and lbl not in ("job", "route", "status", "event", "outcome", "operation", "le", "worker",
                                                  "service", "method", "mode", "fstype"):
                raise AssertionError(f"{name}: برچسب ناشناخته {lbl}")
    rules = [r for g in _stack_yaml("prometheus/alerts.yml")["groups"] for r in g["rules"]]
    assert len({r["alert"] for r in rules}) == len(rules) >= 15
    for r in rules:
        assert r["labels"]["severity"] in ("warning", "critical") and r["annotations"]["summary"].strip()
        assert "for" not in r or re.fullmatch(r"\d+[smh]", r["for"]), r
    # مسیر ورود در هشدار، الگوی واقعی مسیرهای FastAPI است
    login_rx = next(e for n, e in _all_exprs() if n == "QortexLoginFailuresSpike")
    assert '@router.post("/login"' in read("apps/api/app/modules/identity/api/auth.py") and 'prefix="/auth"' in read("apps/api/app/modules/identity/api/auth.py")
    lic = read("apps/api/app/modules/licensing/api/licensing.py")
    assert '"/auth/sms/login"' in lic and '"/auth/sms/verify-otp"' in lic and 'prefix="/licensing"' in lic
    assert "/api/v1/auth/login|/api/v1/licensing/auth/sms/(login|verify-otp)" in login_rx


def test_monitoring_stack_is_separate_hardened_and_quiet():
    import json
    import re
    c = _stack_yaml("docker-compose.monitoring.yml")
    prod = _stack_yaml("../compose/docker-compose.prod.yml")
    assert c["name"] == "qortex-monitoring" and not set(c["services"]) & set(prod["services"]), "سرویس مشترک با تولید"
    assert c["networks"]["app"]["external"] is True
    raw = read(f"{STACK}/docker-compose.monitoring.yml")
    assert raw.count("<<: *hardening") == len(c["services"]) == 6
    assert 'security_opt: ["no-new-privileges:true"]' in raw and 'cap_drop: ["ALL"]' in raw
    for name, svc in c["services"].items():
        assert re.fullmatch(r"[\w./-]+:v?\d+(\.\d+)+", svc["image"]), f"{name}: نسخهٔ تصویر ثابت نیست"
        for port in svc.get("ports", []):
            assert port.startswith("127.0.0.1:"), f"{name}: درگاه بیرون باز است"
    assert [n for n, s in c["services"].items() if s.get("ports")] == ["grafana"]
    # update.sh و install.sh فایل پایش را نمی‌خوانند
    for sh in ("infra/scripts/update.sh", "infra/scripts/install.sh", "infra/scripts/backup.sh"):
        assert "monitoring" not in read(sh) and "infra/monitoring" not in read(sh), sh
    am = _stack_yaml("alertmanager/alertmanager.yml")
    assert am["route"]["receiver"] == "none" and am["receivers"] == [{"name": "none"}], "پیش‌فرض: بی پیام"
    prom = _stack_yaml("prometheus/prometheus.yml")
    jobs = {j["job_name"]: j for j in prom["scrape_configs"]}
    assert {"qortex-core", "qortex-budget", "node", "postgres", "redis"} <= set(jobs)
    assert jobs["qortex-core"]["static_configs"][0]["targets"] == ["api:8000"]
    assert jobs["qortex-budget"]["static_configs"][0]["targets"] == ["budget:8100"]
    for j in ("qortex-core", "qortex-budget"):
        assert jobs[j]["authorization"]["credentials_file"].startswith("/prometheus/."), "رمز /metrics در فایل، نه در پیکربندی"
    # /metrics بیرون نمی‌رود: Caddy فقط /api/v1/* را به api می‌دهد
    caddy = read("infra/caddy/Caddyfile")
    assert "/metrics" not in caddy and "handle /api/v1/* {" in caddy
    ds = _stack_yaml("grafana/provisioning/datasources/prometheus.yml")["datasources"]
    dash = json.loads(read(f"{STACK}/grafana/dashboards/qortex-overview.json"))
    uid = next(d["uid"] for d in ds if d["type"] == "prometheus")
    assert all(p["datasource"]["uid"] == uid for p in dash["panels"]) and dash["uid"] == "qortex-overview"
    gr = c["services"]["grafana"]["environment"]
    assert gr["GF_USERS_ALLOW_SIGN_UP"] == "false" and gr["GF_AUTH_ANONYMOUS_ENABLED"] == "false"
    assert "${GRAFANA_ADMIN_PASSWORD:?" in raw, "بی رمز Grafana بالا نمی‌آید (نه admin/admin)"
    up = read(f"{STACK}/up.sh")
    assert up.index(" pull") < up.index("CREATE ROLE qortex_monitor") < up.index("mon up -d")
    assert "NOBYPASSRLS" in up and "NOSUPERUSER" in up and "GRANT pg_monitor TO qortex_monitor" in up
    assert "mon down" in up and "down -v" not in up
    assert ".env" in read(".gitignore").splitlines()


def test_monitoring_compose_validates_with_docker_cli(tmp_path):
    import shutil
    import subprocess
    docker = shutil.which("docker")
    if not docker:
        import pytest
        pytest.skip("docker CLI در این محیط نیست")
    env = {**os.environ, "GRAFANA_ADMIN_PASSWORD": "x" * 40, "QX_PG_MONITOR_PASSWORD": "y" * 40,
           "QX_APP_NETWORK": "qortex-plus_default", "QX_REDIS_PASSWORD": "z"}
    r = subprocess.run([docker, "compose", "-f", str(ROOT / STACK / "docker-compose.monitoring.yml"), "config", "-q"],
                       env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    env.pop("GRAFANA_ADMIN_PASSWORD")
    r = subprocess.run([docker, "compose", "-f", str(ROOT / STACK / "docker-compose.monitoring.yml"), "config", "-q"],
                       env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode != 0, "بی رمز Grafana نباید پیکربندی پذیرفته شود"
