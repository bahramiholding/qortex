"""قاعدهٔ «حلقه» در سلسله‌مراتب سازمان‌ها — v8.4.1 (منطق خالص، بی SQLAlchemy تا مستقیم آزموده شود).

پیش‌تر فقط تکرارِ همان پیوند (همان مادر و همان زیرمجموعه) رد می‌شد. اگر «الف» مادرِ «ب» بود، «ب» می‌توانست درخواست
مادریِ «الف» را هم بدهد (یا حلقه‌ای چندسطحی مثل الف ← ب ← ج ← الف بسازد). نتیجه: هر سازمانِ حلقه «زیرمجموعهٔ خودش»
می‌شد، فهرست زیرمجموعه‌ها و جست‌وجوی مدیر سازمان خودِ سازمان را دوباره می‌آورد و دو سازمان بی‌آنکه کسی بخواهد
دادهٔ هم را در جایگاه «مادر» می‌دیدند. همان خانوادهٔ باگ درخت دپارتمان (Z03).
"""
from __future__ import annotations

from typing import Iterable

CYCLE_FORBIDDEN = "این پیوند سلسله‌مراتب را حلقه می‌کند (یک سازمان نمی‌تواند مادرِ مادرِ خودش باشد)"


def link_creates_cycle(parent_id, child_id, ancestors_of_parent: Iterable) -> bool:
    """پیوند تازهٔ «parent ← child» حلقه می‌سازد اگر child خودِ parent یا یکی از بالادست‌های parent باشد."""
    if parent_id == child_id:
        return True
    return child_id in set(ancestors_of_parent)


# ── v8.4.2 (ممیزی I02): عمق ۱۰ قانونِ صریح است، نه فقط سقفِ پیاده‌سازی ─────────────────────────────────────
# سازمان مادر داده‌های زیرمجموعه‌ها را تا ۱۰ سطح پایین‌تر می‌بیند (RLS: ALLOWED_ORGS_SQL «t.depth < 10»؛ جست‌وجو و
# فهرست کاربران: get_descendant_org_ids(max_depth=10)). پیش‌تر پیوندی که زنجیره را ۱۱ سطحی می‌کرد پذیرفته می‌شد و
# سطح یازدهم بی‌صدا از دید مادر بیرون می‌ماند؛ و سنجش حلقهٔ v8.4.1 هم فقط ۱۰ سطح بالا را می‌دید (حلقهٔ ۱۲ سازمانی
# از چشمش می‌افتاد). حالا هر دو روی کل گراف سنجیده می‌شوند.
MAX_DEPTH = 10
DEPTH_EXCEEDED = ("این پیوند زنجیرهٔ سلسله‌مراتب را بیش از ۱۰ سطح می‌کند؛ "
                  "سازمان مادر داده‌های سطح‌های پایین‌تر از دهم را نمی‌بیند")


def _neighbors(edges: Iterable, reverse: bool = False) -> dict:
    out: dict = {}
    for parent, child in edges:
        a, b = (child, parent) if reverse else (parent, child)
        out.setdefault(a, []).append(b)
    return out


def _longest(adj: dict, start) -> int:
    """بلندترین مسیر (تعداد پیوند) از start؛ گرافِ بی‌حلقه. حلقهٔ قدیمی احتمالی بی‌پایان نمی‌چرخد."""
    memo: dict = {}
    on_path: set = set()

    def walk(node) -> int:
        if node in memo:
            return memo[node]
        if node in on_path:
            return 0
        on_path.add(node)
        best = max((1 + walk(n) for n in adj.get(node, ())), default=0)
        on_path.discard(node)
        memo[node] = best
        return best
    return walk(start)


def reaches(edges: Iterable, start, target) -> bool:
    """از start با پیوندهای مادر ← فرزند به target می‌رسیم؟ (بی سقف عمق)"""
    adj, seen, stack = _neighbors(edges), {start}, [start]
    while stack:
        for n in adj.get(stack.pop(), ()):
            if n == target:
                return True
            if n not in seen:
                seen.add(n)
                stack.append(n)
    return False


def depth_after_link(edges: Iterable, parent_id, child_id) -> int:
    """طول بلندترین زنجیره‌ای که پیوند تازهٔ «parent ← child» از آن می‌گذرد (بالای parent + ۱ + پایین child)."""
    edges = list(edges)
    return _longest(_neighbors(edges, reverse=True), parent_id) + 1 + _longest(_neighbors(edges), child_id)


def link_problem(edges: Iterable, parent_id, child_id) -> str | None:
    """پیام خطای پیوند تازه یا None. حلقه روی کل گراف؛ سپس عمق."""
    edges = list(edges)
    if parent_id == child_id or reaches(edges, child_id, parent_id):
        return CYCLE_FORBIDDEN
    if depth_after_link(edges, parent_id, child_id) > MAX_DEPTH:
        return DEPTH_EXCEEDED
    return None
