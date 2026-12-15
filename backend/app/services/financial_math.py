
from __future__ import annotations

import numpy as np
from scipy.optimize import brentq


def npv(rate: float, cash_flows: list[float]) -> float:
    cfs = np.asarray(cash_flows, dtype=float)
    periods = np.arange(len(cfs))
    return float(np.sum(cfs / (1.0 + rate) ** periods))


def irr(cash_flows: list[float], guess: float = 0.1) -> float | None:
    """IRR به کسر اعشاری (۰٫۲۳ = ۲۳٪) یا None.

    پیش‌تر شبکهٔ جست‌وجو فقط [-۹۹٪، ۱۰۰۰٪] بود و طرحی با IRR بالاتر None می‌گرفت (در خروجی «—»)، در حالی که
    موتور ویزارد عدد دیگری می‌داد. حالا هر دو موتور از یک تابع (finance_engine.irr_of) استفاده می‌کنند؛
    guess فقط برای سازگاری امضا مانده است."""
    from app.services.finance_engine import irr_of

    cfs = [float(x) for x in np.asarray(cash_flows, dtype=float)]
    if len(cfs) < 2:
        return None
    r = irr_of(cfs)
    if r is None:
        return None
    # دقت بیشتر از دوبخشی با brentq روی همان ریشه (اگر بازهٔ کوچک اطرافش علامت عوض کند)
    root = r / 100
    lo, hi = root - max(1e-6, abs(root) * 1e-6), root + max(1e-6, abs(root) * 1e-6)
    lo = max(lo, -0.99999999)
    try:
        if npv(lo, cfs) * npv(hi, cfs) < 0:
            return float(brentq(lambda x: npv(x, cfs), lo, hi, xtol=1e-12, maxiter=200))
    except (ValueError, RuntimeError):
        pass
    return float(root)


def mirr(cash_flows: list[float], finance_rate: float, reinvest_rate: float) -> float | None:
    cfs = np.asarray(cash_flows, dtype=float)
    n = len(cfs) - 1

    if n <= 0:
        return None

    positives = np.where(cfs > 0, cfs, 0.0)
    negatives = np.where(cfs < 0, cfs, 0.0)

    if not np.any(positives) or not np.any(negatives):
        return None

    periods = np.arange(len(cfs))

    fv_positive = np.sum(positives * (1.0 + reinvest_rate) ** (n - periods))

    pv_negative = np.sum(negatives / (1.0 + finance_rate) ** periods)

    if pv_negative == 0 or fv_positive <= 0:
        return None

    ratio = fv_positive / abs(pv_negative)
    if ratio <= 0:
        return None

    return float(ratio ** (1.0 / n) - 1.0)
