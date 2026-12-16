"""قرارداد API میان هسته و سرویس بودجه — v8.4.1.

دو سرویس جدا (apps/api/app/modules/budget_bridge/api/internal_budget.py و apps/api/budget_svc) با JSON حرف می‌زنند و هیچ طرحِ
مشترکی (schema) میانشان نبود؛ آزمون‌های بودجه هستهٔ جعلی‌ای دارند که هر بدنه‌ای را می‌پذیرد. نتیجه: هشدارهای پایش
بودجه (M01…M06) با نام رویداد «budget.alert.m02» فرستاده می‌شد ولی الگوی هسته رقم را نمی‌پذیرفت (۴۲۲) و هیچ هشداری
به کاربر نمی‌رسید. این آزمون قرارداد را از متنِ دو طرف می‌خواند و هر ناهمخوانی را رد می‌کند:

  • هر کلیدی که بودجه از پاسخ /internal/budget/context می‌خواند، هسته می‌فرستد
  • هر مسیری که core_client صدا می‌زند، در روتر داخلی هسته هست
  • هر فیلدی که بودجه در بدنهٔ usage، refund و events می‌گذارد، در مدل ورودی هسته هست
  • هر نام رویداد و شدتی که بودجه می‌فرستد، با الگوی هسته جور است
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CORE = ROOT / "apps/api/app/modules/budget_bridge/api/internal_budget.py"
BUD = ROOT / "apps/api/budget_svc"


def _tree(p: Path):
    return ast.parse(p.read_text(encoding="utf-8"))


def _fn(tree, name):
    return next(n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)


def _dict_keys(d: ast.Dict) -> dict[str, object]:
    """کلیدهای یک dict ثابت؛ مقدارِ dict تو در تو هم باز می‌شود."""
    out: dict[str, object] = {}
    for k, v in zip(d.keys, d.values):
        if isinstance(k, ast.Constant):
            if isinstance(v, ast.Dict):
                out[k.value] = _dict_keys(v)
            elif isinstance(v, ast.ListComp) and isinstance(v.elt, ast.Dict):
                out[k.value] = [_dict_keys(v.elt)]
            else:
                out[k.value] = None
    return out


def _model_fields(tree, cls: str) -> dict[str, str | None]:
    """فیلدهای یک مدل Pydantic و الگوی (pattern) هر کدام."""
    node = next(n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == cls)
    out: dict[str, str | None] = {}
    for st in node.body:
        if isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name):
            pat = None
            if isinstance(st.value, ast.Call):
                for kw in st.value.keywords:
                    if kw.arg == "pattern" and isinstance(kw.value, ast.Constant):
                        pat = kw.value.value
            out[st.target.id] = pat
    return out


def _core_context() -> dict:
    fn = _fn(_tree(CORE), "user_context")
    ret = next(n for n in ast.walk(fn) if isinstance(n, ast.Return) and isinstance(n.value, ast.Dict))
    keys = _dict_keys(ret.value)
    # org و departments متغیرند؛ شکلشان از همان تابع خوانده می‌شود
    for n in ast.walk(fn):
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Dict) and isinstance(n.targets[0], ast.Name) \
                and n.targets[0].id == "org":
            keys["org"] = _dict_keys(n.value)
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.ListComp) and isinstance(n.targets[0], ast.Name) \
                and n.targets[0].id == "departments":
            keys["departments"] = [_dict_keys(n.value.elt)]
    return keys


def test_budget_reads_only_what_core_context_sends():
    ctx = _core_context()
    src = (BUD / "auth.py").read_text(encoding="utf-8")
    body = ast.unparse(_fn(ast.parse(src), "get_principal"))
    reads = {
        "user": set(re.findall(r"\bu\.get\('(\w+)'\)", body)) | set(re.findall(r"\bu\['(\w+)'\]", body)),
        "feature": set(re.findall(r"\bfeature\.get\('(\w+)'\)", body)),
        "org": set(re.findall(r"\(org or \{\}\)\.get\('(\w+)'\)", body)) | set(re.findall(r"\borg\.get\('(\w+)'\)", body)),
        "_top": set(re.findall(r"\bctx\.get\('(\w+)'\)", body)) | set(re.findall(r"\bctx\['(\w+)'\]", body)),
    }
    reads["_top"].discard("detail")   # فقط در پاسخ خطا (۴۰۱) خوانده می‌شود، نه در قرارداد پاسخ موفق
    assert reads["user"] and reads["feature"] and reads["_top"], reads
    assert reads["_top"] <= set(ctx), reads["_top"] - set(ctx)
    for part in ("user", "feature", "org"):
        assert reads[part] <= set(ctx[part]), (part, reads[part] - set(ctx[part]))
    # بودجه سهمیه را همان‌طور که هسته می‌سازد به فرانت می‌دهد؛ کلیدهای اصلی سهمیه هم ثابت بمانند
    quota_src = ast.unparse(_fn(_tree(CORE), "budget_quota"))
    for k in ("unlimited", "budgets", "users", "calcs", "exports"):
        assert f"'{k}'" in quota_src, k


def test_every_core_client_path_exists_in_core():
    routes = set()
    for n in ast.walk(_tree(CORE)):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in n.decorator_list:
                if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in ("get", "post"):
                    routes.add((d.func.attr.upper(), "/api/v1/internal/budget" + d.args[0].value))
    client = (BUD / "core_client.py").read_text(encoding="utf-8")
    used = {("GET", p) for p in re.findall(r'self\._get\("([^"]+)"', client)}
    used |= {("POST", p) for p in re.findall(r'c\.post\("([^"]+)"', client)}
    assert len(used) >= 5 and used <= routes, used - routes


def test_usage_and_refund_bodies_match_core_models():
    core = _tree(CORE)
    usage, refund = _model_fields(core, "_Usage"), _model_fields(core, "_Refund")
    client = ast.parse((BUD / "core_client.py").read_text(encoding="utf-8"))
    cu = _fn(client, "consume_usage")
    sent = set()
    for n in ast.walk(cu):   # فقط بدنهٔ درخواست (payload)، نه dictِ خطای پاسخ
        if isinstance(n, ast.AnnAssign) and ast.unparse(n.target) == "payload" and isinstance(n.value, ast.Dict):
            sent |= set(_dict_keys(n.value))
        if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant) and ast.unparse(n.value) == "payload":
            sent.add(n.slice.value)
    assert sent and sent <= set(usage), sent - set(usage)
    rf = _fn(client, "refund_usage")
    sent_rf = set().union(*(set(_dict_keys(kw.value)) for n in ast.walk(rf) if isinstance(n, ast.Call)
                            for kw in n.keywords if kw.arg == "json" and isinstance(kw.value, ast.Dict)))
    assert sent_rf and sent_rf <= set(refund), sent_rf - set(refund)
    # «kind» فقط calc یا export است و بودجه هم فقط همین دو را می‌فرستد
    kinds = set(re.findall(r'\bmeter\(p, "(\w+)"\)', "".join(p.read_text(encoding="utf-8") for p in BUD.rglob("*.py"))))
    assert kinds and all(re.fullmatch(usage["kind"], k) for k in kinds), kinds


def _event_payloads() -> list[tuple[str, ast.Dict]]:
    out = []
    for p in (BUD / "routers.py", BUD / "services/execution_service.py"):
        for n in ast.walk(_tree(p)):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "emit_event" \
                    and n.args and isinstance(n.args[0], ast.Dict):
                out.append((p.name, n.args[0]))
    return out


def _alert_codes() -> set[str]:
    txt = "".join(p.read_text(encoding="utf-8") for p in (BUD / "engine/monitor.py", BUD / "services/execution_service.py"))
    return set(re.findall(r'"code": "([A-Z]\d\d)"', txt))


def _emitted_actions() -> set[str]:
    src = (BUD / "routers.py").read_text(encoding="utf-8")
    acts = set(re.findall(r'_emit\(p, b, "(budget\.[^"]+)"', src)) | set(re.findall(r'_notify_stage\(p, b, "(budget\.[^"]+)"', src))
    # f"budget.change_{c.status}": وضعیت‌های پایانیِ اصلاحیه
    if 'f"budget.change_{c.status}"' in src:
        acts |= {f"budget.change_{s}" for s in ("approved", "rejected")}
    # f"budget.alert.{row.code.lower()}": همهٔ کدهای هشدار پایش
    exe = (BUD / "services/execution_service.py").read_text(encoding="utf-8")
    if 'f"budget.alert.{row.code.lower()}"' in exe:
        acts |= {f"budget.alert.{c.lower()}" for c in _alert_codes()}
    return acts


def test_event_payloads_match_core_model():
    core = _tree(CORE)
    ev, notice = _model_fields(core, "BudgetEvent"), _model_fields(core, "_Notice")
    payloads = _event_payloads()
    assert len(payloads) == 2, [p for p, _ in payloads]
    for where, d in payloads:
        keys = _dict_keys(d)
        assert set(keys) <= set(ev), (where, set(keys) - set(ev))
        assert {"org_id", "action"} <= set(keys), where
        notify = keys.get("notify")
        assert isinstance(notify, list) and set(notify[0]) <= set(notice), (where, notify)


def test_every_emitted_action_and_severity_is_accepted_by_core():
    """H11: «budget.alert.m02» با الگوی پیشین هسته (بی رقم) رد می‌شد و هیچ هشدار پایش بودجه‌ای به کاربر نمی‌رسید."""
    core = _tree(CORE)
    ev, notice = _model_fields(core, "BudgetEvent"), _model_fields(core, "_Notice")
    acts = _emitted_actions()
    assert len(_alert_codes()) >= 6 and len(acts) >= 12, acts
    bad = sorted(a for a in acts if not re.fullmatch(ev["action"], a))
    assert not bad, f"هسته این رویدادها را رد می‌کند: {bad}"
    src = "".join(ast.unparse(d) for _, d in _event_payloads()) + (BUD / "routers.py").read_text(encoding="utf-8")
    sev_event = set(re.findall(r"severity=\"(\w+)\"", src)) | {"low", "medium", "high"}
    assert all(re.fullmatch(ev["severity"], s) for s in sev_event), sev_event
    for s in ("info", "warning", "critical"):
        assert re.fullmatch(notice["severity"], s)
