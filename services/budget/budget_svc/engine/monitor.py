
from __future__ import annotations

from decimal import Decimal
from typing import Any

from .money import ONE, ZERO, dec, q, rial, safe_div


def expected_to_date(B: Decimal, s: list[Decimal], t: int) -> Decimal:
    return dec(B) * sum(s[:t], ZERO)


def forecast_year_end(A_t: Decimal, B: Decimal, S_t: Decimal) -> Decimal:
    A_t, B, S_t = dec(A_t), dec(B), dec(S_t)
    if S_t <= 0:
        return B
    RR = A_t / S_t
    return A_t + (ONE - S_t) * (S_t * RR + (ONE - S_t) * B)


def line_indicators(B: Decimal, seasonality: list[Decimal], t: int,
                    monthly: dict[int, dict[str, Decimal]]) -> dict[str, Any]:
    B = dec(B)
    paid = sum((dec(monthly.get(m, {}).get("paid"), ZERO) for m in range(1, t + 1)), ZERO)
    committed = sum((dec(monthly.get(m, {}).get("committed"), ZERO) for m in range(1, t + 1)), ZERO)
    open_commit = max(ZERO, committed - paid)
    S_t = sum(seasonality[:t], ZERO)
    E_t = B * S_t
    F = forecast_year_end(paid, B, S_t)
    per_month = []
    cum = ZERO
    for m in range(1, t + 1):
        cum += dec(monthly.get(m, {}).get("paid"), ZERO)
        e = B * sum(seasonality[:m], ZERO)
        per_month.append(safe_div(cum, e))
    return {
        "approved_current": B,
        "expected_to_date": rial(E_t),
        "actual_to_date": paid,
        "committed_to_date": committed,
        "open_commitment": open_commit,
        "realization": safe_div(paid, E_t),
        "absorption": safe_div(paid, B),
        "available": B - open_commit - paid,
        "forecast": rial(F),
        "s_t": S_t,
        "realization_by_month": per_month,
    }


def project_evm(K_y: Decimal, planned_fraction: Decimal, progress: Decimal, actual_cost: Decimal) -> dict[str, Any]:
    K_y = dec(K_y)
    PV = K_y * dec(planned_fraction)
    EV = K_y * dec(progress)
    AC = dec(actual_cost)
    spi = safe_div(EV, PV)
    cpi = safe_div(EV, AC)
    eac = safe_div(K_y, cpi) if cpi else None
    return {"pv": rial(PV), "ev": rial(EV), "ac": AC, "spi": spi, "cpi": cpi,
            "eac": rial(eac) if eac is not None else None}


DEFAULT_ALERT_THRESHOLDS = {
    "M01_realization": Decimal("0.85"),
    "M03_usage": Decimal("0.90"),
    "M04_spi": Decimal("0.8"),
    "M04_cpi": Decimal("0.9"),
    "M05_days": 30,
    "M06_months": 6,
}


def alerts_for_lines(lines: list[dict], thresholds: dict | None = None) -> list[dict]:
    th = {**DEFAULT_ALERT_THRESHOLDS, **(thresholds or {})}
    out = []
    f_sources = ZERO
    used = ZERO
    for l in lines:
        ind = l["ind"]
        if l["kind"] == "source":
            f_sources += dec(ind["forecast"])
            rb = ind["realization_by_month"]
            lim = dec(th["M01_realization"])
            if len(rb) >= 2 and all(r is not None and r < lim for r in rb[-2:]):
                out.append({"code": "M01", "line_id": l["id"], "severity": "warning", "recipient": "finance_manager",
                            "message": f"تحقق درآمد ردیف {l['code']} دو ماه پیاپی زیر {int(lim * 100)}٪ انتظار است"})
        else:
            u = dec(ind["open_commitment"]) + dec(ind["actual_to_date"])
            used += u
            B = dec(ind["approved_current"])
            if B > 0 and u > dec(th["M03_usage"]) * B:
                out.append({"code": "M03", "line_id": l["id"], "severity": "warning",
                            "recipient": "unit_owner,finance_manager",
                            "message": f"تعهد و پرداخت ردیف {l['code']} از {int(dec(th['M03_usage']) * 100)}٪ مصوب جاری گذشت"})
    if lines and f_sources < used:
        out.append({"code": "M02", "line_id": None, "severity": "critical", "recipient": "finance_manager,ceo",
                    "message": "پیش‌بینی پایان سال منابع کمتر از مصارف متعهد و پرداخت‌شده است — کسری"})
    return out


def alerts_for_projects(projects: list[dict], thresholds: dict | None = None) -> list[dict]:
    th = {**DEFAULT_ALERT_THRESHOLDS, **(thresholds or {})}
    out = []
    for p in projects:
        e = p["evm"]
        if (e["spi"] is not None and e["spi"] < dec(th["M04_spi"])) or (e["cpi"] is not None and e["cpi"] < dec(th["M04_cpi"])):
            out.append({"code": "M04", "line_id": p.get("line_id"), "project_id": p["id"], "severity": "warning",
                        "recipient": "project_owner",
                        "message": f"پروژهٔ «{p.get('title', '')}» عقب است (SPI یا CPI زیر آستانه)"})
    return out


def closing_row(approved: Decimal, changes: Decimal, current: Decimal, actual: Decimal,
                open_commitment: Decimal, note: str | None,
                deviation_limit: Decimal = Decimal("0.10")) -> dict[str, Any]:
    approved, changes, current, actual = dec(approved), dec(changes), dec(current), dec(actual)
    deviation = actual - current
    pct = safe_div(actual, current)
    needs_note = current != 0 and abs(deviation) > deviation_limit * abs(current) or (current == 0 and actual != 0)
    return {
        "approved_initial": approved,
        "changes": changes,
        "approved_final": current,
        "actual": actual,
        "deviation": deviation,
        "realization_pct": q(pct) if pct is not None else None,
        "open_commitment": dec(open_commitment),
        "note": note,
        "note_required": bool(needs_note),
        "note_missing": bool(needs_note and not (note or "").strip()),
    }
