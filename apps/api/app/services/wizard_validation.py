"""قواعد اعتبارسنجی ویزارد طرح در سرور — v8.4.2 (ممیزی R2 / H01: «اعتبارسنجی فقط در مرورگر»).

پیش‌تر قواعد طرح (عنوان، شناسهٔ متقاضی، محصول، سرمایه، بازهٔ نرخ تنزیل و تورم و …) فقط در مرورگر اجرا می‌شد؛
درخواست مستقیم API می‌توانست طرحِ ناقص را برای بررسی بفرستد. این ماژول همان lib/wizard/validation.ts است، خط‌به‌خط:
  • همان قواعد — سند «validationRules» فضای کاری (قواعدی که مدیر پلتفرم تعریف می‌کند)، و اگر نبود همان قواعد پیش‌فرض
    مرورگر (lib/generated/seed.ts)؛ با بازنویسی‌های سازمان (سند «orgValidationOverrides»: شدت/خاموش)؛
  • همان معنای مقایسه‌ها — Number() و String() جاوااسکریپت، undefined جدا از null، ضریب ۱۰۰ فیلدهای «درصد»؛
  • همان شاخص‌ها — NPV/IRR/BEP از finance_engine (برابر موتور مرورگر؛ test_engine_parity).
آزمون برابری (test_v842 › J08) هر دو پیاده‌سازی را روی یک مجموعهٔ طرح اجرا و خروجی را مقایسه می‌کند.
فقط شدت «error» مانع ارسال است (مثل summarize().canSubmit مرورگر)؛ «warning» و «info» مانع نیستند.
"""
from __future__ import annotations

import math
import re
from typing import Any

# = apps/panel/src/lib/generated/seed.ts › validationRules (آزمون برابری مراقب است)
DEFAULT_RULES: tuple[dict, ...] = (
    {"id": "vr1", "code": "title.required", "label": "عنوان طرح الزامی است", "field": "general.title", "check": "required", "severity": "error", "isActive": True, "hint": "مرحله ۱ — مشخصات کلی", "step": 1},
    {"id": "vr2", "code": "summary.minWords", "label": "خلاصه مدیریتی حداقل ۵۰ کلمه باشد", "field": "general.execSummary", "check": "minWords", "param": 50, "severity": "warning", "isActive": True, "hint": "مرحله ۱ — خلاصه مدیریتی", "step": 1},
    {"id": "vr3", "code": "applicant.nationalId", "label": "شماره ملی (حقیقی) یا شماره ثبت (حقوقی) الزامی است", "field": "applicant.individual.nationalId, applicant.legal.regNumber", "check": "requiredAny", "severity": "error", "isActive": True, "hint": "مرحله ۳ — مشخصات متقاضی", "step": 3},
    {"id": "vr4", "code": "products.atLeastOne", "label": "حداقل یک محصول/خدمت ثبت شود", "field": "products", "check": "minRows", "param": 1, "rowKey": "name", "severity": "error", "isActive": True, "hint": "مرحله ۴ — محصولات و ظرفیت", "step": 4},
    {"id": "vr5", "code": "invest.positive", "label": "سرمایه‌گذاری ثابت باید بزرگ‌تر از صفر باشد", "field": "finance.fixedCapitalItems", "check": "sumPositive", "severity": "error", "isActive": True, "hint": "مرحله ۱۳ — سرمایه و تأمین مالی", "step": 13},
    {"id": "vr6", "code": "discount.range", "label": "نرخ تنزیل باید بین ۵ تا ۶۰ درصد باشد", "field": "assumptions.discount", "check": "range", "param": [5, 60], "scale": 100, "severity": "error", "isActive": True, "hint": "مرحله ۱۹ — فرضیات مالی", "step": 19},
    {"id": "vr7", "code": "inflation.range", "label": "نرخ تورم باید بین ۰ تا ۱۰۰ درصد باشد", "field": "assumptions.inflation", "check": "range", "param": [0, 100], "scale": 100, "severity": "error", "isActive": True, "hint": "مرحله ۱۹ — فرضیات مالی", "step": 19},
    {"id": "vr8", "code": "market.share", "label": "سهم بازار هدف باید بین ۰ تا ۱۰۰ درصد باشد", "field": "market.targetSharePercent", "check": "range", "param": [0, 100], "severity": "error", "isActive": True, "hint": "مرحله ۹ — مطالعه بازار", "step": 9},
    {"id": "vr9", "code": "personnel.atLeastOne", "label": "حداقل یک ردیف نیروی انسانی ثبت شود", "field": "personnel", "check": "minRows", "param": 1, "rowKey": "position", "severity": "warning", "isActive": True, "hint": "مرحله ۶ — نیروی انسانی", "step": 6},
    {"id": "vr10", "code": "npv.nonNegative", "label": "NPV منفی — طرح در نرخ تنزیل فعلی توجیه اقتصادی ندارد", "field": "__kpi.npv", "check": "gte", "param": 0, "severity": "warning", "isActive": True, "hint": "مرحله ۱۹ — فرضیات مالی", "step": 19},
)

# = فیلدهای نوع «درصد» WIZ_STEPS (apps/panel/src/lib/generated/wizard-schema.ts)
PERCENT_FIELDS = frozenset({
    "assumptions.costRatio",
    "assumptions.discount",
    "assumptions.inflation",
    "assumptions.taxRate",
    "assumptions.utilization[0]",
    "assumptions.utilization[1]",
    "assumptions.utilization[2]",
    "assumptions.utilization[3]",
    "assumptions.utilization[4]",
    "costs.depreciationRate",
    "costs.insuranceRate",
    "costs.maintenanceRate",
    "finance.contingencyRate",
})

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
SUBMIT_BLOCKED = "طرح هنوز کامل نیست؛ پیش از ارسال برای بررسی این موارد را در ویزارد تکمیل کنید"


class _Undefined:
    """undefined جاوااسکریپت — جدا از null (None): Number(undefined) = NaN ولی Number(null) = 0."""
    __slots__ = ()

    def __repr__(self) -> str:
        return "undefined"


UNDEF = _Undefined()
_JS_WS = " \t\n\v\f\r                 　﻿"
# فقط رقم لاتین — Number("۱۲") در جاوااسکریپت NaN است (float پایتون رقم فارسی را می‌پذیرد)
_DEC = re.compile(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", re.ASCII)
_RADIX = re.compile(r"0([xXoObB])([0-9a-fA-F]+)")


def js_number(x: Any) -> float:
    """Number(x) جاوااسکریپت."""
    if x is UNDEF:
        return math.nan
    if x is None:
        return 0.0
    if isinstance(x, bool):
        return 1.0 if x else 0.0
    if isinstance(x, (int, float)):
        return float(x)
    if isinstance(x, str):
        s = x.strip(_JS_WS)
        if s == "":
            return 0.0
        if s in ("Infinity", "+Infinity"):
            return math.inf
        if s == "-Infinity":
            return -math.inf
        if _DEC.fullmatch(s):
            try:
                return float(s)
            except (ValueError, OverflowError):
                return math.inf if not s.startswith("-") else -math.inf
        m = _RADIX.fullmatch(s)
        if m:
            base = {"x": 16, "o": 8, "b": 2}[m.group(1).lower()]
            try:
                return float(int(m.group(2), base))
            except ValueError:
                return math.nan
        return math.nan
    if isinstance(x, list):
        return js_number(js_string(x))
    return math.nan


def _num_str(v: float) -> str:
    if math.isnan(v):
        return "NaN"
    if math.isinf(v):
        return "Infinity" if v > 0 else "-Infinity"
    if v == int(v) and abs(v) < 1e21:
        return str(int(v))
    return repr(v)


def js_string(x: Any) -> str:
    """String(x) جاوااسکریپت (برای شمردن کلمه و طول)."""
    if x is UNDEF:
        return "undefined"
    if x is None:
        return "null"
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, (int, float)):
        return _num_str(float(x))
    if isinstance(x, str):
        return x
    if isinstance(x, list):
        return ",".join("" if (e is None or e is UNDEF) else js_string(e) for e in x)
    return "[object Object]"


def _finite(v: float) -> bool:
    return not (math.isnan(v) or math.isinf(v))


def _strict_eq(a: Any, b: Any) -> bool:
    """=== جاوااسکریپت برای مقدارهای JSON."""
    if a is UNDEF or b is UNDEF:
        return a is b
    if a is None or b is None:
        return a is b
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    return a is b


def get_path(obj: Any, path: str) -> Any:
    """getPath مرورگر: path.split('.') و خواندن پله‌پله؛ نبودن ← undefined."""
    cur = obj
    for k in str(path).split("."):
        if cur is None or cur is UNDEF:
            return UNDEF
        if isinstance(cur, dict):
            cur = cur.get(k, UNDEF)
        elif isinstance(cur, (list, str)):   # arr["0"] / str["0"]؛ اندیس غیرمتعارف ("01") ← undefined
            cur = cur[int(k)] if re.fullmatch(r"0|[1-9]\d*", k) and int(k) < len(cur) else UNDEF
        else:
            cur = UNDEF
    return cur


def _values(row: Any) -> list:
    """Object.values(row)."""
    if isinstance(row, dict):
        return list(row.values())
    if isinstance(row, list):
        return list(row)
    if isinstance(row, str):
        return list(row)
    return []


def _present(x: Any) -> bool:
    """x !== '' && x != null"""
    return not (x is None or x is UNDEF or (isinstance(x, str) and x == ""))


def _words(s: Any) -> int:
    text = js_string("" if (s is None or s is UNDEF) else s).strip(_JS_WS)
    return len([w for w in re.split(r"[" + re.escape(_JS_WS) + "]+", text) if w])


def _utf16_len(s: str) -> int:
    return len(s.encode("utf-16-le")) // 2


def _num0(x: Any) -> float:
    v = js_number(x)
    return v if _finite(v) else 0.0


def _sum_of(v: Any) -> float:
    if isinstance(v, list):
        total = 0.0
        for row in v:                 # row && typeof row === 'object' (آرایه و شیء، حتی خالی)
            total += sum(_num0(x) for x in _values(row)) if isinstance(row, (dict, list)) else _num0(row)
        return total
    if isinstance(v, dict):
        return sum(_num0(x) for x in v.values())
    return _num0(v)


def range_of(param: Any) -> tuple[float, float] | None:
    if isinstance(param, list) and len(param) >= 2:
        return js_number(param[0]), js_number(param[1])
    if isinstance(param, dict) and "min" in param and "max" in param:
        return js_number(param["min"]), js_number(param["max"])
    return None


def _scale(rule: dict) -> float:
    s = js_number(rule.get("scale", UNDEF))
    if _finite(s) and s != 0:
        return s
    if math.isinf(s):
        return s
    return 100.0 if rule.get("field") in PERCENT_FIELDS else 1.0


def _param(rule: dict) -> float:
    p = rule.get("param", UNDEF)
    return js_number(0 if (p is None or p is UNDEF) else p)


def _passes(rule: dict, v: Any) -> bool:
    check = rule.get("check")
    if check == "required":           # v !== '' && v != null && !(Array.isArray(v) && v.length === 0)
        return _present(v) and not (isinstance(v, list) and len(v) == 0)
    if check == "requiredAny":
        return isinstance(v, list) and any(_present(x) for x in v)
    if check == "minWords":
        return _words(v) >= _param(rule)
    if check == "minLength":
        return _utf16_len(js_string("" if (v is None or v is UNDEF) else v).strip(_JS_WS)) >= _param(rule)
    if check == "minRows":
        if not isinstance(v, list):
            return False
        return len([row for row in v if any(_present(x) for x in _values(row))]) >= _param(rule)
    if check == "sumPositive":
        return _sum_of(v) > 0
    if check == "range":
        p = range_of(rule.get("param"))
        n = js_number(v) * _scale(rule)
        return _finite(n) and (p is None or (n >= p[0] and n <= p[1]))
    if check == "gte":
        n = js_number(v)
        return _finite(n) and n >= _param(rule)
    if check == "lte":
        n = js_number(v)
        return _finite(n) and n <= _param(rule)
    return True


def run_validation(draft: Any, rules: list, kpis: dict | None = None) -> list[dict]:
    """runValidation مرورگر. kpis=None یعنی «شاخص نیامده» (مثل undefined در مرورگر)."""
    out: list[dict] = []
    for r in rules:
        if not isinstance(r, dict) or not r.get("isActive"):
            continue
        only = r.get("onlyIf")
        if only and isinstance(only, dict) and not _strict_eq(get_path(draft, only.get("key", "")), only.get("equals", UNDEF)):
            continue
        field = str(r.get("field", ""))
        is_kpi = field.startswith("__kpi.")
        if is_kpi:
            value = (kpis.get(field[6:], UNDEF) if isinstance(kpis, dict) else UNDEF)
        elif r.get("check") == "requiredAny":
            value = [get_path(draft, k.strip()) for k in field.split(",")]
        else:
            value = get_path(draft, field)
        kpi_missing = is_kpi and kpis is not None and (value is None or value is UNDEF) \
            and r.get("check") in ("gte", "lte", "range")
        if kpi_missing or not _passes(r, value):
            out.append({k: r.get(k) for k in ("id", "code", "label", "field", "severity", "hint", "step")})
    return out


def effective_rules(rules: Any, overrides: Any) -> list[dict]:
    """قانون‌ها با بازنویسی سازمان — effectiveRule مرورگر و نگاشت صفحهٔ ویزارد (isActive !== false)."""
    out: list[dict] = []
    for r in rules if isinstance(rules, list) else []:
        if not isinstance(r, dict):
            continue
        ov = overrides.get(str(r.get("code") or "")) if isinstance(overrides, dict) else None
        severity, active = r.get("severity"), r.get("isActive", UNDEF)
        if ov and isinstance(ov, dict):
            severity = ov.get("severity") or severity
            if ov.get("disabled"):
                active = False
        out.append({**r, "severity": severity, "isActive": active is not False})
    return out


def blocking(findings: list[dict]) -> list[dict]:
    """summarize().errors — فقط شدت error مانع ارسال است."""
    return [f for f in findings if f.get("severity") == "error"]


def blocked_message(errors: list[dict], limit: int = 6) -> str:
    """پیام فارسی با فهرست «…»؛ ترجمهٔ انگلیسی با الگوهای i18n_en.json (هر برچسب جداگانه ترجمه می‌شود)."""
    labels = [str(e.get("label") or e.get("code") or "").replace("«", "").replace("»", "") for e in errors]
    labels = [x for x in labels if x]
    if not labels:
        return SUBMIT_BLOCKED
    more = len(labels) - limit
    text = "، ".join(f"«{x}»" for x in labels[:limit]) + (f"، و {str(more).translate(_FA_DIGITS)} مورد دیگر" if more > 0 else "")
    return f"{SUBMIT_BLOCKED}: {text}"
