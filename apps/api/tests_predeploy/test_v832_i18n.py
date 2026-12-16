"""v8.3.2 — زبان پیام‌های ثبت‌نام، ورود، کد پیامکی و بازیابی رمز.

- پیام ۴۲۲ فارسیِ کامل با نام فیلد (نه متن انگلیسی Pydantic) و ترجمهٔ انگلیسیِ کاملش
- LangMiddleware پیامِ پاسخ موفقِ کوچک را هم ترجمه می‌کند و به بقیهٔ داده دست نمی‌زند
- هر پیام کاربرپسندِ مسیرهای ورود و ثبت‌نام ترجمهٔ انگلیسی کامل دارد؛ پیام تمام‌انگلیسی به کاربر نمی‌رسد
"""
from __future__ import annotations

from _src import source  # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
import ast
import asyncio
import importlib.util
import json
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
FA = re.compile(r"[؀-ۿ]")


def _mod(name, rel):
    spec = importlib.util.spec_from_file_location(name, APP / rel)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


I18N = _mod("t832_i18n", "core/i18n.py")
VM = _mod("t832_vm", "core/validation_messages.py")
PP = _mod("t832_pp", "core/password_policy.py")
CAT = I18N.catalog()


def en(s: str) -> str:
    return I18N.translate_with(CAT, s)


# ── ۴۲۲ ───────────────────────────────────────────────────────────────
def test_validation_message_has_field_label_and_persian_text():
    m = VM.message_for({"type": "string_too_short", "loc": ("body", "full_name"), "msg": "x", "ctx": {"min_length": 2}})
    assert m == "نام و نام خانوادگی: دست‌کم 2 نویسه لازم است."
    m = VM.message_for({"type": "missing", "loc": ("body", "code"), "msg": "Field required"})
    assert m == "کد تأیید: این فیلد الزامی است."


def test_validator_own_persian_message_is_kept_without_prefix():
    msg = "Value error, پذیرش «قوانین و مقررات» برای ثبت‌نام الزامی است"
    assert VM.message_for({"type": "value_error", "loc": ("body", "accepted_terms"), "msg": msg}) == \
        "پذیرش «قوانین و مقررات» برای ثبت‌نام الزامی است"
    pw = "Value error, رمز عبور: " + "، ".join(PP.password_issues("abc"))
    out = VM.message_for({"type": "value_error", "loc": ("body", "password"), "msg": pw})
    assert out.startswith("رمز عبور: ") and not out.startswith("رمز عبور: رمز عبور")


def test_english_pydantic_email_error_becomes_persian():
    m = VM.message_for({"type": "value_error", "loc": ("body", "email"),
                        "msg": "value is not a valid email address: An email address must have an @-sign."})
    assert m == "ایمیل: نشانی ایمیل معتبر نیست."
    assert not re.search(r"[A-Za-z]{3}", m)


def test_summary_is_first_specific_message_and_generic_when_empty():
    errs = VM.localize([{"type": "missing", "loc": ("body", "email"), "msg": "Field required"},
                        {"type": "missing", "loc": ("body", "password"), "msg": "Field required"}])
    assert VM.summary(errs) == "ایمیل: این فیلد الزامی است."
    assert errs[1]["field"] == "password"
    assert VM.summary([]) == VM.GENERIC


def test_every_validation_message_translates_fully_to_english():
    types = [("missing", {}), ("string_too_short", {"min_length": 2}), ("string_too_long", {"max_length": 100}),
             ("string_pattern_mismatch", {}), ("int_parsing", {}), ("bool_parsing", {}), ("greater_than_equal", {"ge": 1}),
             ("less_than_equal", {"le": 9}), ("uuid_parsing", {}), ("literal_error", {}), ("date_parsing", {}),
             ("json_invalid", {}), ("list_type", {}), ("too_long", {}), ("extra_forbidden", {}), ("whatever_new", {}),
             ("value_error", {})]
    bad = []
    for field in [*VM.FIELD_LABELS, "unknown_field"]:
        for t, ctx in types:
            msg = "value is not a valid email address: x" if t == "value_error" else "x"
            s = VM.message_for({"type": t, "loc": ("body", field), "msg": msg, "ctx": ctx})
            if FA.search(en(s)):
                bad.append((s, en(s)))
    for pw in ("", "abc", "x" * 200, "abcdefgh", "ABCDEFGH1", "Abcdefg1", "abcdefgh\x01A1!"):
        issues = PP.password_issues(pw)
        if issues:
            s = "رمز عبور: " + "، ".join(issues)
            if FA.search(en(s)):
                bad.append((s, en(s)))
    assert not bad, bad[:5]


def test_main_validation_handler_uses_localized_messages():
    src = source((APP / "main.py"))
    h = src[src.index("async def validation_handler"):src.index("@app.exception_handler(CaptchaRequired)")]
    assert "localize(exc.errors())" in h and "summary(errors)" in h and 'e["msg"]' not in h


# ── LangMiddleware ──────────────────────────────────────────────────
def _call(status, payload, lang, ctype=b"application/json"):
    body = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode()

    async def app(scope, receive, send):
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", ctype), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})

    out = []

    async def send(msg):
        out.append(msg)

    asyncio.run(I18N.LangMiddleware(app)({"type": "http", "headers": [(b"x-lang", lang.encode())]}, None, send))
    return out[0]["status"], out[1]["body"]


def test_success_message_translated_for_english_only():
    _, b = _call(200, {"message": "کد تأیید پیامک شد.", "expires_in_seconds": 300}, "en")
    assert json.loads(b) == {"message": "A verification code was sent by SMS.", "expires_in_seconds": 300}
    _, b = _call(200, {"message": "کد تأیید پیامک شد."}, "fa")
    assert json.loads(b)["message"] == "کد تأیید پیامک شد."


def test_success_body_untouched_when_nothing_to_translate():
    raw = b'{"a":1,"items":[{"message":"\xd9\x85\xd8\xaa\xd9\x86"}],"message":"ok"}'
    _, b = _call(200, raw, "en")
    assert b == raw                                    # بایت‌به‌بایت همان (فهرست و فیلدهای دیگر دست نمی‌خورند)
    _, b = _call(200, [{"message": "پیام کاربر"}], "en")
    assert json.loads(b) == [{"message": "پیام کاربر"}]


def test_large_success_body_not_buffered_or_changed():
    payload = {"message": "کد تأیید پیامک شد.", "pad": "x" * 9000}
    _, b = _call(200, payload, "en")
    assert json.loads(b)["message"] == "کد تأیید پیامک شد."


def test_error_detail_and_field_errors_translated():
    errs = VM.localize([{"type": "missing", "loc": ("body", "email"), "msg": "Field required"}])
    _, b = _call(422, {"detail": VM.summary(errs), "errors": errs}, "en")
    d = json.loads(b)
    assert d["detail"] == "Email: This field is required." and d["errors"][0]["message"] == d["detail"]


# ── پوشش ترجمهٔ پیام‌های مسیر ورود و ثبت‌نام ────────────────────────────
AUTH_FILES = ["modules/identity/api/auth.py", "modules/identity/api/auth_security.py", "modules/identity/api/password_reset.py", "modules/iam/api/user_management.py",
              "modules/licensing/api/licensing.py", "modules/identity/services/phone_otp_rules.py", "core/phone.py", "core/password_policy.py",
              "core/security.py", "core/rate_limit.py", "core/validation_messages.py", "main.py"]


def _user_strings(path: Path):
    # v8.4.0: هر فایلِ بستهٔ تفکیک‌شده جدا (docstring هر فایل، docstring ماژول است نه پیام کاربر)
    from _src import package_files
    for f in package_files(path):
        yield from _user_strings_one(f.read_text(encoding="utf-8"))


def _user_strings_one(text: str):
    tree = ast.parse(text)
    skip = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body \
                and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            skip.add(id(n.body[0].value))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in (
                "debug", "info", "warning", "error", "exception", "critical"):
            skip |= {id(a) for a in ast.walk(n)}
        if isinstance(n, ast.JoinedStr):
            skip |= {id(v) for v in n.values}
            s = "".join(v.value if isinstance(v, ast.Constant) else "۵" for v in n.values)
            if FA.search(s):
                yield n.lineno, s
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip and FA.search(n.value) \
                and len(n.value) < 400 and "\n" not in n.value.strip():
            yield n.lineno, n.value


def test_auth_flow_messages_all_have_english():
    bad = []
    for rel in AUTH_FILES:
        for ln, s in _user_strings(APP / rel):
            if re.fullmatch(r"[\w.:\-/ ]+", s) or "کد تایید شما" in s or re.fullmatch(r"\[.*\]", s):
                continue                                # کلید، متن پیامک، الگوی regex
            if s.lstrip().startswith(("<h2>", "<!DOCTYPE")) or s.startswith("کد بازیابی رمز — "):
                continue                                # بدنه/موضوع ایمیل و صفحهٔ انتقال به درگاه
            if FA.search(en(s)):
                bad.append(f"{rel}:{ln} {s}")
    assert not bad, "\n".join(bad)


def test_no_english_only_error_reaches_persian_user_in_auth():
    src = source((APP / "core/security.py"))
    assert '"Not authenticated"' not in src
    for rel in AUTH_FILES:
        tree = ast.parse(source((APP / rel)))
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and ast.unparse(n.func).endswith("HTTPException"):
                for a in [*n.args, *[k.value for k in n.keywords if k.arg == "detail"]]:
                    if isinstance(a, ast.Constant) and isinstance(a.value, str) and " " in a.value:
                        assert FA.search(a.value), f"{rel}:{n.lineno} {a.value!r}"


def test_captcha_messages_say_question_not_image():
    src = source((APP / "modules/identity/api/auth_security.py"))
    msgs = re.findall(r'ValidationError\("([^"]+)"\)', src)
    assert msgs and all("تصویر" not in m for m in msgs), msgs
