"""نسخهٔ «قوانین و مقررات» فقط از CMS سرور می‌آید، نه از seed فرانت (دور پنجم)."""
from _src import source  # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
import ast
import copy
from pathlib import Path

import pytest

from app.services.terms_source import DEFAULT_VERSION, current_terms, fingerprint, validate_terms_version

BACK = Path(__file__).resolve().parents[1]
FRONT = BACK.parents[1] / "apps/panel" / "src"

CMS = {"legal": [
    {"slug": "privacy", "title": "حریم خصوصی", "sections": [{"title": "a", "body": "b"}]},
    {"slug": "terms", "title": "قوانین و مقررات", "sections": [
        {"title": "پذیرش شرایط", "body": "با ثبت‌نام…"}, {"title": "حساب", "body": "مسئولیت رمز…"}]},
]}


def test_no_cms_means_default_version():
    for content in (None, {}, {"legal": []}, {"legal": [{"slug": "terms", "title": "x", "sections": []}]}):
        t = current_terms(content)
        assert t["version"] == DEFAULT_VERSION and t["source"] == "default" and t["requires_reaccept"] is False


def test_fingerprint_changes_with_text_and_is_stable():
    a = current_terms(CMS)
    assert a["source"] == "cms" and a["version"].startswith("h-") and len(a["version"]) == 12
    assert current_terms(copy.deepcopy(CMS))["version"] == a["version"], "همان متن → همان نسخه"
    edited = copy.deepcopy(CMS)
    edited["legal"][1]["sections"][1]["body"] += " (به‌روز)"
    assert current_terms(edited)["version"] != a["version"], "هر تغییر متن → نسخهٔ تازه"
    other = copy.deepcopy(CMS)
    other["legal"][0]["sections"][0]["body"] = "تغییر حریم خصوصی"
    assert current_terms(other)["version"] == a["version"], "تغییر صفحهٔ دیگر نسخهٔ قوانین را عوض نمی‌کند"
    assert a["requires_reaccept"] is False, "پیش‌فرض: کاربران موجود پس از ارتقا ناگهان «امضا نشده» نشوند"
    c = copy.deepcopy(CMS); c["legal"][1]["requiresReaccept"] = True
    assert current_terms(c)["requires_reaccept"] is True


def test_explicit_version_and_reaccept_flag():
    c = copy.deepcopy(CMS)
    c["legal"][1].update(version="3.1", requiresReaccept=False)
    t = current_terms(c)
    assert t["version"] == "3.1" and t["requires_reaccept"] is False
    c["legal"][1]["version"] = "نسخه ۳"            # نامعتبر → اثرانگشت، و ذخیره رد می‌شود
    assert current_terms(c)["version"] == fingerprint(c["legal"][1])
    assert validate_terms_version(c)
    c["legal"][1]["version"] = "3.1-beta_2"
    assert validate_terms_version(c) is None


def _fn(path: Path, name: str) -> str:
    for n in ast.walk(ast.parse(source(path))):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return ast.unparse(n)
    raise AssertionError(name)


@pytest.mark.parametrize("path,fn", [("app/modules/iam/api/user_management.py", "register"),
                                     ("app/modules/iam/api/user_management.py", "accept_terms"),
                                     ("app/modules/licensing/api/licensing.py", "register_with_sms")])
def test_server_side_routes_use_cms_version(path, fn):
    body = _fn(BACK / path, fn)
    assert "load_current_terms(db)" in body, f"{fn} باید نسخه را از CMS سرور بخواند"
    if fn == "accept_terms":
        assert "ConflictError" in body, "پذیرش در کنسول فقط نسخهٔ جاری را می‌پذیرد"
    else:
        # ثبت‌نام هرگز به‌خاطر نسخهٔ قوانین رد نشود؛ نسخهٔ دیده‌شده یا نسخهٔ جاری CMS ثبت شود
        seg = body.split("load_current_terms(db)")[1].split("\n", 2)[:2]
        assert not any(("409" in x or "ConflictError" in x) for x in seg)
        assert "TermsAcceptance(" in body and "body.terms_version or cur_terms['version']" in body


def test_public_endpoint_and_audit_on_publish():
    src = source((BACK / "app/modules/site/api/site_content.py"))
    assert '@router.get("/terms/current"' in src and '"terms.published"' in src and "validate_terms_version" in src


@pytest.mark.skipif(not FRONT.exists(), reason="پوشهٔ frontend در این محیط نیست")
def test_frontend_no_longer_sends_seed_version():
    reg = source((FRONT / "app/(auth)/register/page.tsx"))
    assert "currentTerms(db.terms)" not in reg and "fetchCurrentTerms()" in reg
    svc = source((FRONT / "lib/api/terms-service.ts"))
    assert "'/site/terms/current'" in source((FRONT / "lib/api/endpoints.ts"))
    assert "d.terms = [serverTermsToDoc(t)]" in svc
    shell = source((FRONT / "components/shell/AppShell.tsx"))
    assert "useServerTerms();" in shell
