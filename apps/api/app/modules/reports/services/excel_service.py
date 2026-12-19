
from __future__ import annotations

import io
import re
from functools import lru_cache
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from app.services._xlsx_builder import build_blank_workbook
from app.services.qortex_schema import OUTPUT_ROWS, SHEETS
from app.core.branding import brand_workbook

YEARLY_ALIAS = {
    "cost": "variableCost",
    "grossProfit": "net",
    "netProfit": "netAfterTax",
    "discounted": "discountedCashFlow",
    "cumulative": "cumulativeDiscounted",
}
_INDEX_RE = re.compile(r"^([^\[]*)((?:\[\d+\])*)$")


def _parts(path: str) -> list[Any]:
    out: list[Any] = []
    for seg in str(path).split("."):
        m = _INDEX_RE.match(seg)
        if not m:
            out.append(seg)
            continue
        if m.group(1):
            out.append(m.group(1))
        out.extend(int(n) for n in re.findall(r"\d+", m.group(2)))
    return out


def get_path(obj: Any, path: str) -> Any:
    cur = obj
    for k in _parts(path):
        if cur is None:
            return None
        try:
            cur = cur[k]
        except (KeyError, IndexError, TypeError):
            return None
    return cur


def set_path(obj: dict, path: str, value: Any) -> None:
    parts = _parts(path)
    cur: Any = obj
    for i, k in enumerate(parts[:-1]):
        nxt = parts[i + 1]
        want_list = isinstance(nxt, int)
        if isinstance(k, int):
            while len(cur) <= k:
                cur.append([] if want_list else {})
            if not isinstance(cur[k], (dict, list)):
                cur[k] = [] if want_list else {}
            cur = cur[k]
        else:
            if not isinstance(cur.get(k), (dict, list)):
                cur[k] = [] if want_list else {}
            cur = cur[k]
    last = parts[-1]
    if isinstance(last, int):
        while len(cur) <= last:
            cur.append(None)
        cur[last] = value
    else:
        cur[last] = value


_NUM_TRANS = str.maketrans({"٫": ".", "/": ".", "٬": "", ",": "", "،": "", "\u200c": "", " ": ""})


class Unparsable(ValueError):
    """مقدار عددیِ نامفهوم — به‌جای دورریختنِ بی‌صدا در گزارش ورود اعلام می‌شود."""


def coerce(value: Any, kind: str) -> Any:
    if value is None or value == "":
        return None
    if kind == "bool":
        return str(value).strip() in ("بله", "true", "True", "1")
    if kind in ("number", "percent"):
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
        raw = str(value).strip()
        pct = raw.endswith(("%", "٪")) or raw.startswith(("%", "٪"))
        txt = raw.strip("%٪ ").translate(_NUM_TRANS)
        if txt.startswith("−"):
            txt = "-" + txt[1:]
        try:
            # float() ارقام فارسی/عربی را می‌فهمد؛ «٫» و «٪» را نه — قبلاً «۲۵٫۵» و «۲۵٪» بی‌صدا حذف می‌شد
            num = float(txt)
        except ValueError:
            raise Unparsable(raw) from None
        if pct and kind == "percent":
            num /= 100.0  # فیلدهای درصدی اعشاری‌اند (۰٫۲۳)؛ «۲۳٪» یعنی ۰٫۲۳
        return num
    return str(value).strip()


def _coerce_report(value: Any, kind: str, where: str, invalid: list) -> Any:
    try:
        return coerce(value, kind)
    except Unparsable as exc:
        invalid.append({"cell": where, "value": str(exc)[:60]})
        return None


def fmt_out(value: Any, kind: str) -> Any:
    if value is None or value == "":
        return None
    if kind == "bool":
        return "بله" if value else "خیر"
    return value


def assert_no_formulas(wb) -> None:
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    raise RuntimeError(
                        f"فرمول در {ws.title}!{cell.coordinate} — قالب Qortex باید بدون فرمول بماند"
                    )


def _find_key_rows(ws) -> dict[str, int]:
    return {c.value: c.row for c in ws["D"] if isinstance(c.value, str) and c.value}


def _find_table(ws, path: str) -> tuple[int | None, dict[int, str]]:
    prefix = f"{path}[]."
    key_row: int | None = None
    cols: dict[int, str] = {}
    for row in ws.iter_rows():
        for cell in row:
            if isinstance(cell.value, str) and cell.value.startswith(prefix):
                if key_row is None:
                    key_row = cell.row
                if cell.row == key_row:
                    cols[cell.column] = cell.value[len(prefix):]
    return key_row, cols


def build_workbook(draft: dict, kpis: dict | None = None) -> bytes:
    wb = build_blank_workbook()
    data_cells: set[tuple[str, int, int]] = set()

    for spec in SHEETS:
        if spec.get("derived"):
            continue
        ws = wb[spec["id"]]
        key_rows = _find_key_rows(ws)
        for blk in spec["blocks"]:
            if blk["kind"] != "field":
                continue
            row = key_rows.get(blk["key"])
            if not row:
                continue
            ws.cell(row=row, column=2, value=fmt_out(get_path(draft, blk["key"]), blk["type"]))
            data_cells.add((ws.title, row, 2))

        for blk in spec["blocks"]:
            if blk["kind"] != "table":
                continue
            key_row, cols = _find_table(ws, blk["path"])
            if key_row is None:
                continue
            rows = get_path(draft, blk["path"]) or []
            types = {c["key"]: c["type"] for c in blk["cols"]}
            for i, item in enumerate(rows[: blk["rows"]]):
                for col_idx, col_key in cols.items():
                    ws.cell(
                        row=key_row + 2 + i,
                        column=col_idx,
                        value=fmt_out(get_path(item, col_key), types.get(col_key, "text")),
                    )
                    data_cells.add((ws.title, key_row + 2 + i, col_idx))

    if kpis:
        ws = wb["۲۱_خروجی"]
        key_rows = _find_key_rows(ws)
        flat = {
            "kpi.npv": kpis.get("npv"),
            "kpi.irr": kpis.get("irr"),
            "kpi.bep": kpis.get("bep"),
            "kpi.pbp": kpis.get("pbp"),
            "kpi.ror": kpis.get("ror"),
            "kpi.invest": kpis.get("invest"),
            "kpi.fixedCapital": (kpis.get("investment") or {}).get("fixedCapital"),
            "kpi.workingCapital": (kpis.get("investment") or {}).get("workingCapital"),
            "kpi.headcount": kpis.get("headcount"),
            "kpi.employmentRatio": kpis.get("employmentRatio"),
            "kpi.bcgQuadrant": kpis.get("bcgQuadrant"),
            "kpi.esgTotal": kpis.get("esgTotal"),
        }
        for key, _label in OUTPUT_ROWS:
            row = key_rows.get(key)
            if row and flat.get(key) is not None:
                ws.cell(row=row, column=2, value=flat[key])

        key_row, cols = _find_table(ws, "kpi.yearly")
        if key_row is not None:
            for i, year in enumerate((kpis.get("yearly") or [])[:15]):
                for col_idx, col_key in cols.items():
                    val = year.get(YEARLY_ALIAS.get(col_key, col_key))
                    if val is not None:
                        ws.cell(row=key_row + 2 + i, column=col_idx, value=val)

    from app.core.content_guard import defuse_workbook
    defuse_workbook(wb)  # قبلاً متنِ کاربری که با «=» شروع می‌شد خروجی را با خطای ۵۰۰ می‌شکست
    assert_no_formulas(wb)
    buf = io.BytesIO()
    brand_workbook(wb, skip=lambda title, r, c: (title, r, c) in data_cells)
    from app.core.content_guard import defuse_workbook as _defuse
    _defuse(wb)  # متن کاربرِ «=…» فرمول زنده نشود
    wb.save(buf)
    return buf.getvalue()


def template_bytes() -> bytes:
    from app.core.i18n import get_lang
    return _template_bytes(get_lang())


@lru_cache(maxsize=2)
def _template_bytes(lang: str) -> bytes:
    wb = build_blank_workbook()
    assert_no_formulas(wb)
    buf = io.BytesIO()
    brand_workbook(wb)
    from app.core.content_guard import defuse_workbook as _defuse
    _defuse(wb)  # متن کاربرِ «=…» فرمول زنده نشود
    wb.save(buf)
    return buf.getvalue()


def parse_workbook(raw: bytes) -> tuple[dict, dict]:
    from app.core.exceptions import ValidationError
    from app.core.safe_xlsx import UnsafeFile, inspect_xlsx
    try:
        inspect_xlsx(raw)
    except UnsafeFile as exc:
        raise ValidationError(str(exc)) from exc
    wb = load_workbook(io.BytesIO(raw), data_only=True, read_only=False)
    from app.core.i18n import restore_sheet_titles
    restore_sheet_titles(wb, [sp["id"] for sp in SHEETS])
    draft: dict = {}
    filled: list[str] = []
    missing: list[str] = []
    total = 0
    invalid: list[dict] = []

    for spec in SHEETS:
        if spec.get("derived"):
            continue
        if spec["id"] not in wb.sheetnames:
            missing.append(spec["id"])
            continue
        ws = wb[spec["id"]]
        key_rows = _find_key_rows(ws)
        count = 0

        for blk in spec["blocks"]:
            if blk["kind"] != "field":
                continue
            row = key_rows.get(blk["key"])
            if not row:
                continue
            val = _coerce_report(ws.cell(row=row, column=2).value, blk["type"], f"{ws.title}!B{row}", invalid)
            if val is not None:
                set_path(draft, blk["key"], val)
                count += 1

        for blk in spec["blocks"]:
            if blk["kind"] != "table":
                continue
            key_row, cols = _find_table(ws, blk["path"])
            if key_row is None:
                continue
            next_key = ws.max_row + 1
            for row in ws.iter_rows(min_row=key_row + 1):
                for cell in row:
                    if isinstance(cell.value, str) and "[]." in cell.value \
                            and not cell.value.startswith(f"{blk['path']}[]."):
                        next_key = min(next_key, cell.row)
            types = {c["key"]: c["type"] for c in blk["cols"]}
            rows_out: list[dict] = []
            blank_streak = 0
            for r in range(key_row + 2, min(ws.max_row, next_key - 1) + 1):
                item: dict = {}
                any_val = False
                for col_idx, col_key in cols.items():
                    val = _coerce_report(ws.cell(row=r, column=col_idx).value, types.get(col_key, "text"),
                                         f"{ws.title}!{get_column_letter(col_idx)}{r}", invalid)
                    if val is not None:
                        any_val = True
                        set_path(item, col_key, val)
                if any_val:
                    rows_out.append(item)
                    blank_streak = 0
                else:
                    blank_streak += 1
                    if blank_streak >= 3:
                        break
            if rows_out:
                set_path(draft, blk["path"], rows_out)
                count += len(rows_out)

        if count:
            filled.append(spec["id"])
            total += count

    return draft, {"filled": filled, "missing": missing, "values": total, "invalid": invalid[:200]}
