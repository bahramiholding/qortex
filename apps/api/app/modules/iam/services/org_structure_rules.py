"""قاعده‌های ساختار سازمان (دپارتمان‌ها) — v8.4.0؛ منطق خالص، بی SQLAlchemy تا مستقیم آزموده شود.

پیش‌تر:
  • والدِ دپارتمان می‌توانست شناسهٔ دپارتمانِ سازمان دیگر باشد؛
  • در ویرایش، والد می‌توانست خودِ دپارتمان یا یکی از زیرشاخه‌هایش باشد و درخت حلقه می‌شد (نمایش درخت گیر می‌کرد)؛
  • انتساب عضو به دپارتمان و «دپارتمان پیش‌فرض» لینک دعوت، دپارتمانِ سازمان دیگر را می‌پذیرفت.
"""
from __future__ import annotations

MSG = {
    "foreign": "این دپارتمان در این سازمان نیست",
    "cycle": "دپارتمان نمی‌تواند زیرمجموعهٔ خودش یا زیرشاخه‌هایش باشد",
}


def department_problem(org_parents: dict, department_id, moving_id=None) -> str | None:
    """org_parents: {شناسهٔ دپارتمان: والد} فقط برای همین سازمان. department_id: دپارتمانی که قرار است
    استفاده شود (والد یا محل عضو). moving_id: دپارتمانی که والدش عوض می‌شود (فقط در ویرایش)."""
    if department_id is None:
        return None
    if department_id not in org_parents:
        return "foreign"
    if moving_id is None:
        return None
    seen = set()
    node = department_id
    while node is not None and node not in seen:   # از والدِ پیشنهادی به بالا؛ اگر به خودش رسید، حلقه است
        if node == moving_id:
            return "cycle"
        seen.add(node)
        node = org_parents.get(node)
    return None
