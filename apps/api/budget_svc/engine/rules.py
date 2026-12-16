
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Callable, Iterable

from .money import ZERO, dec, q

SEVERITIES = ("error", "warning", "off")


class RuleSyntaxError(ValueError):
    pass


_TOKEN = re.compile(r"""
    (?P<ws>\s+)
  | (?P<code>(?:\d+\.){2,}\d+\*?)
  | (?P<num>\d+(?:\.\d+)?%?)
  | (?P<op><=|>=|==|!=|=|<|>|\+|-|\*|/|\(|\)|,)
  | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
""", re.VERBOSE)


@dataclass
class Tok:
    kind: str
    value: str


def tokenize(src: str) -> list[Tok]:
    src = src.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٫", "0123456789.")).replace("≤", "<=").replace("≥", ">=")
    out: list[Tok] = []
    pos = 0
    while pos < len(src):
        m = _TOKEN.match(src, pos)
        if not m:
            raise RuleSyntaxError(f"نویسهٔ نامعتبر در قاعده: «{src[pos:pos + 10]}»")
        pos = m.end()
        kind = m.lastgroup
        if kind == "ws":
            continue
        out.append(Tok(kind, m.group(kind)))
    out.append(Tok("eof", ""))
    return out


@dataclass
class Num:
    value: Decimal


@dataclass
class Var:
    name: str


@dataclass
class Agg:
    fn: str
    filters: dict[str, list[str]] = field(default_factory=dict)


@dataclass
class Call:
    fn: str
    args: list[Any]


@dataclass
class Bin:
    op: str
    left: Any
    right: Any


@dataclass
class Unary:
    op: str
    operand: Any


FILTER_KEYS = {"kind", "class", "cash", "code", "sustainable", "driver", "region", "carry_over", "tree"}
_FUNCS = {"abs": 1, "min": 2, "max": 2}
_CMP = {"=", "==", "!=", "<", "<=", ">", ">="}


class _Parser:
    def __init__(self, toks: list[Tok]):
        self.t = toks
        self.i = 0

    def peek(self, k: int = 0) -> Tok:
        return self.t[min(self.i + k, len(self.t) - 1)]

    def take(self, kind: str | None = None, value: str | None = None) -> Tok:
        tok = self.peek()
        if (kind and tok.kind != kind) or (value is not None and tok.value != value):
            raise RuleSyntaxError(f"انتظار «{value or kind}» ولی «{tok.value or 'پایان'}» آمد")
        self.i += 1
        return tok

    def accept(self, kind: str, value: str | None = None) -> bool:
        tok = self.peek()
        if tok.kind == kind and (value is None or tok.value == value):
            self.i += 1
            return True
        return False

    def parse(self):
        node = self.or_()
        self.take("eof")
        return node

    def or_(self):
        node = self.and_()
        while self.peek().kind == "name" and self.peek().value == "or":
            self.i += 1
            node = Bin("or", node, self.and_())
        return node

    def and_(self):
        node = self.not_()
        while self.peek().kind == "name" and self.peek().value == "and":
            self.i += 1
            node = Bin("and", node, self.not_())
        return node

    def not_(self):
        if self.peek().kind == "name" and self.peek().value == "not":
            self.i += 1
            return Unary("not", self.not_())
        return self.cmp()

    def cmp(self):
        node = self.add()
        if self.peek().kind == "op" and self.peek().value in _CMP:
            op = self.take().value
            op = "==" if op == "=" else op
            node = Bin(op, node, self.add())
        return node

    def add(self):
        node = self.mul()
        while self.peek().kind == "op" and self.peek().value in "+-" and len(self.peek().value) == 1:
            op = self.take().value
            node = Bin(op, node, self.mul())
        return node

    def mul(self):
        node = self.unary()
        while self.peek().kind == "op" and self.peek().value in ("*", "/"):
            op = self.take().value
            node = Bin(op, node, self.unary())
        return node

    def unary(self):
        if self.accept("op", "-"):
            return Unary("-", self.unary())
        return self.atom()

    def atom(self):
        tok = self.peek()
        if tok.kind == "num":
            self.i += 1
            v = tok.value
            return Num(Decimal(v[:-1]) / 100 if v.endswith("%") else Decimal(v))
        if tok.kind == "op" and tok.value == "(":
            self.i += 1
            node = self.or_()
            self.take("op", ")")
            return node
        if tok.kind == "name":
            self.i += 1
            name = tok.value
            if self.peek().kind == "op" and self.peek().value == "(":
                if name in ("sum", "count"):
                    return self.agg(name)
                if name in _FUNCS:
                    self.take("op", "(")
                    args = [self.or_()]
                    while self.accept("op", ","):
                        args.append(self.or_())
                    self.take("op", ")")
                    if len(args) != _FUNCS[name]:
                        raise RuleSyntaxError(f"تابع {name} {_FUNCS[name]} ورودی می‌گیرد")
                    return Call(name, args)
                raise RuleSyntaxError(f"تابع ناشناخته: {name}")
            if name in ("true", "false"):
                return Num(Decimal(1 if name == "true" else 0))
            return Var(name)
        raise RuleSyntaxError(f"عبارت ناقص نزدیک «{tok.value or 'پایان'}»")

    def _value(self) -> str:
        tok = self.peek()
        if tok.kind in ("name", "num", "code"):
            self.i += 1
            val = tok.value
            if tok.kind == "num" and self.peek().kind == "op" and self.peek().value == "*":
                self.i += 1
                val += "*"
            return val
        if tok.kind == "op" and tok.value == "*":
            self.i += 1
            return "*"
        raise RuleSyntaxError(f"مقدار فیلتر نامعتبر: «{tok.value}»")

    def agg(self, fn: str) -> Agg:
        self.take("op", "(")
        filters: dict[str, list[str]] = {}
        if self.accept("op", ")"):
            return Agg(fn, filters)
        while True:
            key = self.take("name").value
            if key not in FILTER_KEYS:
                raise RuleSyntaxError(f"فیلتر ناشناخته: {key}")
            self.take("op", "=")
            vals = [self._value()]
            while self.peek().kind == "op" and self.peek().value == ",":
                nxt, after = self.peek(1), self.peek(2)
                if nxt.kind == "name" and after.kind == "op" and after.value == "=":
                    break
                self.i += 1
                vals.append(self._value())
            filters.setdefault(key, []).extend(vals)
            if self.accept("op", ")"):
                break
            self.take("op", ",")
        return Agg(fn, filters)


def parse(expr: str):
    return _Parser(tokenize(expr)).parse()


@dataclass
class RuleLine:
    id: str
    code: str
    kind: str
    cls: str | None
    amount: Decimal
    is_cash: bool = True
    is_sustainable: bool = False
    driver: str | None = None
    region: str | None = None
    carry_over: bool = False
    tree: str = "economic"
    title: str = ""
    meta: dict = field(default_factory=dict)


def _match_code(code: str, pattern: str) -> bool:
    if pattern.endswith("*"):
        stem = pattern[:-1].rstrip(".")
        return not stem or code == stem or code.startswith(stem + ".")
    return code == pattern


def _bool(v: str) -> bool:
    return v.lower() in ("true", "1", "yes")


def _line_matches(line: RuleLine, filters: dict[str, list[str]]) -> bool:
    for key, vals in filters.items():
        if key == "code":
            if not any(_match_code(line.code, v) for v in vals):
                return False
        elif key == "kind":
            if line.kind not in vals:
                return False
        elif key == "class":
            if (line.cls or "") not in vals:
                return False
        elif key == "cash":
            if line.is_cash not in {_bool(v) for v in vals}:
                return False
        elif key == "sustainable":
            if line.is_sustainable not in {_bool(v) for v in vals}:
                return False
        elif key == "carry_over":
            if line.carry_over not in {_bool(v) for v in vals}:
                return False
        elif key == "driver":
            if (line.driver or "") not in vals:
                return False
        elif key == "region":
            if (line.region or "") not in vals:
                return False
        elif key == "tree":
            if line.tree not in vals:
                return False
    return True


class Totals:

    def __init__(self, lines: Iterable[RuleLine], extra_vars: dict[str, Decimal] | None = None):
        self.lines = list(lines)
        self.vars: dict[str, Decimal] = {}
        self.vars["total_sources"] = self.sum({"kind": ["source"]})
        self.vars["total_uses"] = self.sum({"kind": ["use"]})
        self.vars["sustainable_revenue"] = self.sum({"kind": ["source"], "sustainable": ["true"]})
        self.vars["debt_service"] = (self.sum({"kind": ["use"], "code": ["6*"]})
                                     + self.sum({"kind": ["use"], "driver": ["loan_interest"]}))
        self.vars["shared_opex"] = self.sum({"kind": ["use"], "class": ["opex"]})
        if extra_vars:
            self.vars.update({k: dec(v) for k, v in extra_vars.items()})

    def matching(self, filters: dict[str, list[str]]) -> list[RuleLine]:
        return [l for l in self.lines if _line_matches(l, filters)]

    def sum(self, filters: dict[str, list[str]]) -> Decimal:
        return sum((l.amount for l in self.matching(filters)), ZERO)

    def count(self, filters: dict[str, list[str]]) -> Decimal:
        return Decimal(len(self.matching(filters)))


class _Eval:
    def __init__(self, totals: Totals):
        self.t = totals
        self.trace: list[dict] = []

    def ev(self, n) -> Decimal | bool | None:
        if isinstance(n, Num):
            return n.value
        if isinstance(n, Var):
            if n.name not in self.t.vars:
                raise RuleSyntaxError(f"متغیر ناشناخته: {n.name}")
            v = self.t.vars[n.name]
            self.trace.append({"term": n.name, "value": str(v)})
            return v
        if isinstance(n, Agg):
            v = self.t.sum(n.filters) if n.fn == "sum" else self.t.count(n.filters)
            label = f"{n.fn}(" + ", ".join(f"{k}={','.join(v2)}" for k, v2 in n.filters.items()) + ")"
            self.trace.append({"term": label, "value": str(v)})
            return v
        if isinstance(n, Call):
            args = [self.ev(a) for a in n.args]
            if any(a is None for a in args):
                return None
            if n.fn == "abs":
                return abs(args[0])
            return min(args) if n.fn == "min" else max(args)
        if isinstance(n, Unary):
            v = self.ev(n.operand)
            if n.op == "not":
                return not v
            return None if v is None else -v
        if isinstance(n, Bin):
            if n.op == "and":
                return bool(self.ev(n.left)) and bool(self.ev(n.right))
            if n.op == "or":
                return bool(self.ev(n.left)) or bool(self.ev(n.right))
            a, b = self.ev(n.left), self.ev(n.right)
            if a is None or b is None:
                return None
            if n.op == "+":
                return a + b
            if n.op == "-":
                return a - b
            if n.op == "*":
                return a * b
            if n.op == "/":
                return None if b == 0 else a / b
            if n.op == "==":
                return abs(a - b) <= 1 if (abs(a) > 1000 or abs(b) > 1000) else a == b
            if n.op == "!=":
                return not (abs(a - b) <= 1 if (abs(a) > 1000 or abs(b) > 1000) else a == b)
            return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[n.op]
        raise RuleSyntaxError("گره ناشناخته")


def evaluate(expr: str, totals: Totals) -> tuple[bool | None, list[dict], dict]:
    tree = parse(expr)
    e = _Eval(totals)
    sides = {}
    if isinstance(tree, Bin) and tree.op in _CMP | {"=="}:
        sides["left"] = e.ev(tree.left)
        sides["right"] = e.ev(tree.right)
        e2 = _Eval(totals)
        result = e2.ev(tree)
    else:
        result = e.ev(tree)
    if result is not None and not isinstance(result, bool):
        result = bool(result)
    return result, e.trace, {k: (str(q(v)) if isinstance(v, Decimal) else v) for k, v in sides.items()}


def validate_expression(expr: str) -> None:
    if expr.startswith("builtin:"):
        if expr.split(":", 1)[1] not in BUILTINS:
            raise RuleSyntaxError("بررسی نام‌دار ناشناخته")
        return
    parse(expr)


@dataclass
class RuleContext:
    projects: list[dict] = field(default_factory=list)
    source_lines: list[dict] = field(default_factory=list)
    capex_lines: list[dict] = field(default_factory=list)


def _b09_continuing_first(t: Totals, rc: RuleContext) -> tuple[bool, list[dict]]:
    bad = []
    new_exists = any(not p.get("is_continuing") for p in rc.projects)
    for p in rc.projects:
        if p.get("is_continuing") and new_exists:
            need = dec(p.get("required_year_amount"), ZERO)
            got = dec(p.get("year_amount"), ZERO)
            if got < need:
                bad.append({"project_id": p["id"], "title": p.get("title"), "line_id": p.get("line_id"),
                            "message": "پروژهٔ ادامه‌دار کمتر از سهم امسالش اعتبار گرفته در حالی که پروژهٔ جدید تعریف شده"})
    return not bad, bad


def _b10_project_complete(t: Totals, rc: RuleContext) -> tuple[bool, list[dict]]:
    bad = []
    for l in rc.capex_lines:
        if dec(l.get("amount"), ZERO) > 0 and not l.get("has_projects") and not l.get("carry_over"):
            bad.append({"line_id": l["id"], "code": l.get("code"),
                        "message": "ردیف عمرانی بدون کارت پروژه"})
    for p in rc.projects:
        miss = []
        if not p.get("location"):
            miss.append("محل")
        if not p.get("duration_months"):
            miss.append("مدت")
        cby = p.get("cost_by_year") or {}
        if not cby:
            miss.append("تقسیم سالانه")
        elif sum((dec(v) for v in cby.values()), ZERO) != dec(p.get("total_cost"), ZERO):
            miss.append("Σ cost_by_year ≠ total_cost")
        if miss:
            bad.append({"project_id": p["id"], "line_id": p.get("line_id"), "title": p.get("title"),
                        "message": "پروژهٔ ناقص: " + "، ".join(miss)})
    return not bad, bad


def _b11_collection_rate(t: Totals, rc: RuleContext) -> tuple[bool, list[dict]]:
    bad = [{"line_id": l["id"], "code": l.get("code"), "message": "ردیف با سابقهٔ معوقات، نرخ وصول ندارد"}
           for l in rc.source_lines
           if l.get("has_arrears_history") and l.get("collection_rate") in (None, "")]
    return not bad, bad


def _b12_optimistic(t: Totals, rc: RuleContext) -> tuple[bool, list[dict]]:
    bad = [{"line_id": l["id"], "code": l.get("code"), "message": "برآورد خوش‌بینانه: " + "؛ ".join(l["realism"]["reasons"])}
           for l in rc.source_lines if (l.get("realism") or {}).get("optimistic")]
    return not bad, bad


BUILTINS: dict[str, Callable[[Totals, RuleContext], tuple[bool, list[dict]]]] = {
    "continuing_projects_first": _b09_continuing_first,
    "project_complete": _b10_project_complete,
    "collection_rate_set": _b11_collection_rate,
    "optimistic_estimate": _b12_optimistic,
}


DEFAULT_RULES: list[dict[str, Any]] = [
    {"code": "B01", "title": "توازن منابع و مصارف نقدی", "scope": "budget",
     "expr": "sum(kind=source, cash=true) = sum(kind=use, cash=true)", "sev": ("error", "error", "error")},
    {"code": "B02", "title": "توازن ردیف‌های غیرنقدی", "scope": "budget",
     "expr": "sum(kind=source, cash=false) = sum(kind=use, cash=false)", "sev": ("error", "error", "error")},
    {"code": "B03", "title": "حداقل سهم عمرانی", "scope": "budget",
     "expr": "sum(class=capex) / sum(kind=use) >= 0.40", "sev": ("error", "off", "off"),
     "threshold": "0.40", "legal_ref": "قانون شهرداری، مقررات مالی"},
    {"code": "B04", "title": "جاری از محل درآمد پایدار", "scope": "budget",
     "expr": "sum(class=opex) <= sustainable_revenue", "sev": ("warning", "warning", "warning"),
     "legal_ref": "قانون درآمد پایدار و هزینهٔ شهرداری‌ها (۱۴۰۱)"},
    {"code": "B05", "title": "فروش دارایی و وام فقط برای عمرانی", "scope": "budget",
     "expr": "sum(kind=source, code=2*,3*) <= sum(class=capex) + sum(kind=use, code=6*)",
     "sev": ("error", "warning", "warning")},
    {"code": "B06", "title": "سقف سهم حقوق از جاری", "scope": "budget",
     "expr": "sum(kind=use, code=4.01*) / sum(class=opex) <= 0.60", "sev": ("warning", "warning", "off"),
     "threshold": "0.60"},
    {"code": "B07", "title": "سقف خدمت بدهی", "scope": "budget",
     "expr": "debt_service / sum(kind=source, code=1*) <= 0.15", "sev": ("warning", "warning", "warning"),
     "threshold": "0.15"},
    {"code": "B08", "title": "پوشش هزینهٔ مشترک با شارژ", "scope": "budget",
     "expr": "sum(kind=source, code=1.01*) / shared_opex >= 1.00", "sev": ("off", "warning", "off")},
    {"code": "B09", "title": "اولویت پروژه‌های ادامه‌دار", "scope": "budget",
     "expr": "builtin:continuing_projects_first", "sev": ("warning", "warning", "warning")},
    {"code": "B10", "title": "پروژهٔ کامل", "scope": "budget",
     "expr": "builtin:project_complete", "sev": ("error", "error", "warning")},
    {"code": "B11", "title": "نرخ وصول وارد شده", "scope": "budget",
     "expr": "builtin:collection_rate_set", "sev": ("error", "error", "warning")},
    {"code": "B12", "title": "برآورد خوش‌بینانه", "scope": "budget",
     "expr": "builtin:optimistic_estimate", "sev": ("warning", "warning", "warning")},
    {"code": "B13", "title": "سقف اعتبار پیش‌بینی‌نشده", "scope": "budget",
     "expr": "sum(kind=use, code=4.99*) / sum(kind=use) <= 0.03", "sev": ("warning", "warning", "warning"),
     "threshold": "0.03"},
    {"code": "E01", "title": "تعهد بیش از مانده", "scope": "execution",
     "expr": "commitment <= available", "sev": ("error", "error", "error")},
    {"code": "E02", "title": "سقف جابه‌جایی بدون تصویب", "scope": "change",
     "expr": "transfer_ytd <= 0.10 * approved", "sev": ("warning", "warning", "warning"), "threshold": "0.10"},
    {"code": "E03", "title": "متمم بدون منبع", "scope": "change",
     "expr": "delta_uses = delta_sources", "sev": ("error", "error", "error")},
]


def rules_preset(profile_kind: str) -> list[dict[str, Any]]:
    col = 0 if profile_kind == "municipality" else 1 if profile_kind == "estate_service" else 2
    return [
        {"code": r["code"], "title": r["title"], "scope": r["scope"], "expr": r["expr"],
         "severity": r["sev"][col], "enabled": r["sev"][col] != "off",
         "threshold": r.get("threshold"), "legal_ref": r.get("legal_ref")}
        for r in DEFAULT_RULES
    ]


def run_rules(rules: list[dict], totals: Totals, rc: RuleContext | None = None) -> list[dict]:
    rc = rc or RuleContext()
    out = []
    for r in rules:
        if r.get("scope", "budget") != "budget" or not r.get("enabled", True) or r.get("severity") == "off":
            continue
        expr = r["expr"]
        item = {"code": r["code"], "title": r.get("title", ""), "severity": r["severity"],
                "legal_ref": r.get("legal_ref"), "expr": expr}
        try:
            if expr.startswith("builtin:"):
                ok, offenders = BUILTINS[expr.split(":", 1)[1]](totals, rc)
                item.update(status="pass" if ok else "fail", offenders=offenders, trace=[], sides={})
            else:
                res, trace, sides = evaluate(expr, totals)
                item.update(status="na" if res is None else ("pass" if res else "fail"),
                            trace=trace, sides=sides, offenders=[])
        except RuleSyntaxError as exc:
            item.update(status="error", detail=str(exc), trace=[], sides={}, offenders=[])
        out.append(item)
    return out


def blocking(results: list[dict]) -> list[dict]:
    return [r for r in results if r["severity"] == "error" and r["status"] in ("fail", "error")]
