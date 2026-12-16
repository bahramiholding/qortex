
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, getcontext, InvalidOperation
from typing import Any

getcontext().prec = 40

D = Decimal
ZERO = Decimal(0)
ONE = Decimal(1)


def dec(value: Any, default: Decimal | None = None) -> Decimal:
    if value is None or value == "":
        if default is None:
            raise ValueError("مقدار عددی خالی است")
        return default
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        raise ValueError("مقدار منطقی به‌جای عدد")
    try:
        if isinstance(value, float):
            return Decimal(repr(value))
        return Decimal(str(value).strip().replace(",", "").replace("٬", ""))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"عدد نامعتبر: {value!r}") from exc


def rial(x: Decimal | int | float | str) -> Decimal:
    return dec(x).quantize(ONE, rounding=ROUND_HALF_UP)


def q(x: Decimal, places: int = 6) -> Decimal:
    return dec(x).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def safe_div(a: Decimal, b: Decimal) -> Decimal | None:
    return None if b == 0 else a / b


def to_json_num(x: Decimal | None) -> str | None:
    if x is None:
        return None
    s = format(x.normalize(), "f") if x == x.to_integral_value() else format(x, "f")
    return s
