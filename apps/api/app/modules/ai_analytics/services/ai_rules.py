from __future__ import annotations

import math
from typing import Any

_FA = str.maketrans("0123456789.,-", "۰۱۲۳۴۵۶۷۸۹٫٬−")


def fa(x: float | int, digits: int = 0) -> str:
    v = round(float(x), digits)
    s = f"{v:,.{digits}f}" if digits else f"{round(v):,}"
    return s.translate(_FA)


def _n(v: Any) -> float:
    try:
        return float(v) if v is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


def _n_or_none(v: Any) -> float | None:
    """IRR/سربه‌سرِ تعریف‌نشده None می‌ماند (نه ۰ که یعنی «سربه‌سر از ابتدا» یا «بازده صفر»)."""
    if v is None or v == "":
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def facts_from_calc(calc: dict | None, proposal: dict | None = None) -> dict:
    calc = calc or {}
    proposal = proposal or {}
    d = calc.get("detail") or {}
    k = calc.get("kpis") or {}
    bd = d.get("breakdown") or {}
    wiz = ((proposal.get("extended_sections") or {}).get("wizard") or {}) if isinstance(proposal.get("extended_sections"), dict) else {}
    a = wiz.get("assumptions") or {}
    yearly = d.get("yearly") or []
    pbp = d.get("pbp", k.get("payback_period_years"))
    if pbp is not None and "pbp" not in d:
        pbp = _n(pbp) * 12
    disc = _n(a.get("discount")) if a.get("discount") not in (None, "") else _n(proposal.get("discount_rate"))
    infl = _n(a.get("inflation")) if a.get("inflation") not in (None, "") else _n(proposal.get("inflation_rate"))
    return {
        "title": proposal.get("title") or "",
        "npv": _n(d.get("npv", k.get("npv"))),
        "irr": _n_or_none(d["irr"] if "irr" in d else k.get("irr")),
        "bep": _n_or_none(d["bep"] if "bep" in d else k.get("bep", k.get("bep_percentage"))),
        "ror": _n(d.get("ror", k.get("ror"))),
        "pbp": None if pbp is None else _n(pbp),
        "invest": _n(d.get("invest", k.get("total_investment"))),
        "discount": round(disc * 100 if disc <= 1 else disc, 2),
        "inflation": round(infl * 100 if infl <= 1 else infl, 2),
        "revenue100": _n(d.get("revenueAt100")),
        "fixed100": _n(bd.get("fixedAt100")),
        "variable100": _n(bd.get("variableAt100")),
        "personnel": _n(bd.get("personnel")),
        "headcount": int(_n(d.get("headcount"))),
        "firstNet": _n(yearly[0].get("net")) if yearly else 0.0,
        "lastNet": _n(yearly[-1].get("net")) if yearly else 0.0,
    }


def _derived(f: dict) -> dict:
    rev = f["revenue100"]
    cost = f["fixed100"] + f["variable100"]
    return {
        "margin": round((rev - cost) / rev * 100, 1) if rev > 0 else None,
        "fixedShare": round(f["fixed100"] / cost * 100, 1) if cost > 0 else None,
        "personnelShare": round(f["personnel"] / cost * 100, 1) if cost > 0 else None,
        # برای مقایسه همیشه عدد: IRR تعریف‌نشده = +∞ اگر NPV مثبت (بدون سرمایه) وگرنه −∞؛ سربه‌سر تعریف‌نشده = +∞ (هرگز)
        "irrGap": (math.inf if f["npv"] > 0 else -math.inf) if f["irr"] is None else round(f["irr"] - f["discount"], 1),
        "bepX": math.inf if f["bep"] is None else f["bep"],
        "pbpYears": None if f["pbp"] is None else round(f["pbp"] / 12, 1),
    }


def _score(f: dict, x: dict) -> int:
    s = 50
    s += 15 if f["npv"] > 0 else -15
    if x["irrGap"] >= 10:
        s += 15
    elif x["irrGap"] > 0:
        s += 8
    else:
        s -= 10
    y = x["pbpYears"]
    if y is None:
        s -= 10
    elif y <= 3:
        s += 10
    elif y <= 5:
        s += 5
    elif y > 8:
        s -= 10
    if x["bepX"] and x["bepX"] < 50:
        s += 10
    elif x["bepX"] > 80:
        s -= 10
    if x["margin"] is not None and x["margin"] >= 20:
        s += 5
    elif x["margin"] is not None and x["margin"] < 5:
        s -= 5
    return max(0, min(100, s))


def _label(score: int) -> str:
    return "توجیه‌پذیر" if score >= 75 else ("نیاز به بررسی" if score >= 50 else "غیر توجیه‌پذیر")


def executive_summary(f: dict) -> dict:
    x = _derived(f)
    score = _score(f, x)
    label = _label(score)
    hl: list[str] = []
    if f["npv"] > 0:
        hl.append(f"ارزش فعلی خالص مثبت است ({fa(f['npv'])} میلیون ریال)؛ طرح با نرخ تنزیل {fa(f['discount'], 1)}٪ ارزش می‌آفریند.")
    else:
        hl.append(f"ارزش فعلی خالص منفی است ({fa(f['npv'])} میلیون ریال)؛ با نرخ تنزیل {fa(f['discount'], 1)}٪ سرمایه بازنمی‌گردد.")
    if f["irr"] is None:
        hl.append("نرخ بازده داخلی تعریف نمی‌شود (جریان نقدی تغییر علامت ندارد).")
    elif x["irrGap"] > 0:
        hl.append(f"نرخ بازده داخلی {fa(f['irr'], 1)}٪ است، {fa(x['irrGap'], 1)} واحد بالاتر از نرخ تنزیل.")
    else:
        hl.append(f"نرخ بازده داخلی {fa(f['irr'], 1)}٪ است و از نرخ تنزیل بالاتر نیست.")
    if x["pbpYears"] is not None:
        hl.append(f"دورهٔ بازگشت سرمایه حدود {fa(x['pbpYears'], 1)} سال است.")
    else:
        hl.append("طرح در افق محاسبه به سود عملیاتی مثبت نمی‌رسد و دورهٔ بازگشت ندارد.")
    if f["bep"] is None:
        hl.append("طرح در هیچ ظرفیتی به نقطهٔ سربه‌سر نمی‌رسد.")
    elif f["bep"]:
        hl.append(f"نقطهٔ سربه‌سر در {fa(f['bep'], 1)}٪ ظرفیت است.")
    if x["margin"] is not None:
        hl.append(f"حاشیهٔ سود عملیاتی در ظرفیت کامل {fa(x['margin'], 1)}٪ است.")
    return {
        "project_overview": f"طرح «{f['title'] or 'بدون عنوان'}» با سرمایه‌گذاری کل {fa(f['invest'])} میلیون ریال.",
        "investment_highlight": f"کل سرمایه‌گذاری {fa(f['invest'])} میلیون ریال؛ نرخ بازده سرمایه {fa(f['ror'], 1)}٪.",
        "financial_highlights": hl,
        "market_opportunity": "این تحلیل قاعده‌محور به دادهٔ بازار دسترسی ندارد؛ اندازهٔ بازار و سهم هدف را کارشناس باید تأیید کند.",
        "competitive_advantage": "مزیت رقابتی از روی شاخص‌های مالی قابل تشخیص نیست و باید در محتوای طرح توضیح داده شود.",
        "key_risks": _risk_titles(f, x)[:4],
        "conclusion": f"امتیاز توجیه‌پذیری {fa(score)} از ۱۰۰ — {label}.",
        "viability_score": score,
        "viability_label": label,
    }


def _risk_items(f: dict, x: dict) -> list[dict]:
    items: list[dict] = []
    if x["bepX"] > 70:
        items.append({"title": "نقطهٔ سربه‌سر بالا", "description": "حاشیهٔ هر واحد هزینهٔ متغیر را هم پوشش نمی‌دهد؛ طرح در هیچ ظرفیتی سربه‌سر نمی‌شود." if f["bep"] is None else f"طرح تا {fa(f['bep'], 1)}٪ ظرفیت زیان می‌دهد؛ کاهش فروش به‌سرعت به زیان می‌رسد.",
                      "probability": "زیاد", "impact": "زیاد", "mitigation": "کاهش هزینهٔ ثابت یا افزایش حاشیهٔ هر واحد پیش از اجرا."})
    if x["pbpYears"] is None or x["pbpYears"] > 6:
        items.append({"title": "بازگشت سرمایهٔ طولانی", "description": "سرمایه دیر بازمی‌گردد و طرح در برابر تورم و تغییر نرخ ارز آسیب‌پذیر است.",
                      "probability": "متوسط", "impact": "زیاد", "mitigation": "اجرای مرحله‌ای سرمایه‌گذاری و تأمین مالی بلندمدت."})
    if x["irrGap"] < 5:
        items.append({"title": "حاشیهٔ کم بازده نسبت به نرخ تنزیل", "description": "جریان نقدی طرح سرمایه را بازنمی‌گرداند و نرخ بازده داخلی تعریف نمی‌شود." if f["irr"] is None else f"فاصلهٔ نرخ بازده داخلی و نرخ تنزیل {fa(x['irrGap'], 1)} واحد است؛ خطای کوچک در فرض‌ها طرح را زیان‌ده می‌کند.",
                      "probability": "متوسط", "impact": "زیاد", "mitigation": "تحلیل حساسیت قیمت و ظرفیت و بازبینی فرض‌های فروش."})
    if x["fixedShare"] is not None and x["fixedShare"] > 45:
        items.append({"title": "سهم بالای هزینهٔ ثابت", "description": f"{fa(x['fixedShare'], 1)}٪ هزینه‌ها ثابت است و با افت فروش کم نمی‌شود.",
                      "probability": "متوسط", "impact": "متوسط", "mitigation": "برون‌سپاری بخشی از عملیات یا قراردادهای هزینهٔ متغیر."})
    if x["personnelShare"] is not None and x["personnelShare"] > 35:
        items.append({"title": "وابستگی به هزینهٔ نیروی انسانی", "description": f"{fa(x['personnelShare'], 1)}٪ هزینه‌ها حقوق و دستمزد است و با افزایش سالانهٔ حقوق بالا می‌رود.",
                      "probability": "زیاد", "impact": "متوسط", "mitigation": "بهره‌وری، خودکارسازی و پیش‌بینی افزایش حقوق در بودجه."})
    if f["inflation"] >= 25:
        items.append({"title": "تورم بالا", "description": f"تورم فرض‌شده {fa(f['inflation'], 1)}٪ است؛ اگر قیمت فروش هم‌پای هزینه بالا نرود سود کم می‌شود.",
                      "probability": "زیاد", "impact": "زیاد", "mitigation": "بند تعدیل قیمت در قراردادهای فروش و خرید پیش‌خرید مواد."})
    items.append({"title": "نوسان نرخ ارز", "description": "بخشی از ماشین‌آلات و مواد ممکن است وابسته به ارز باشد.",
                  "probability": "متوسط", "impact": "متوسط", "mitigation": "خرید زودهنگام اقلام ارزبر و تنوع تأمین‌کننده."})
    return items


def _risk_titles(f: dict, x: dict) -> list[str]:
    return [i["title"] for i in _risk_items(f, x)]


def risk(f: dict) -> dict:
    x = _derived(f)
    s = 3
    s += 2 if f["npv"] < 0 else 0
    s += 1 if x["bepX"] > 70 else 0
    s += 1 if (x["pbpYears"] is None or x["pbpYears"] > 6) else 0
    s += 1 if x["irrGap"] < 5 else 0
    s += 1 if f["inflation"] >= 25 else 0
    s += 1 if (x["fixedShare"] or 0) > 45 else 0
    s = max(1, min(10, s))
    level = "کم" if s <= 3 else ("متوسط" if s <= 5 else ("زیاد" if s <= 7 else "بحرانی"))
    items = _risk_items(f, x)
    fin = [i for i in items if i["title"] in ("نقطهٔ سربه‌سر بالا", "بازگشت سرمایهٔ طولانی", "حاشیهٔ کم بازده نسبت به نرخ تنزیل", "تورم بالا", "نوسان نرخ ارز")]
    ops = [i for i in items if i not in fin]
    return {
        "risk_score": s,
        "risk_level": level,
        "financial_risks": fin,
        "market_risks": [{"title": "تقاضای کمتر از برنامه", "description": "فروش طرح بر فرض بهره‌برداری از ظرفیت بنا شده است.",
                          "probability": "متوسط", "impact": "زیاد", "mitigation": "پیش‌قرارداد فروش و آزمون بازار پیش از سرمایه‌گذاری کامل."}],
        "operational_risks": ops,
        "regulatory_risks": [{"title": "تغییر مقررات و مجوزها", "description": "تغییر تعرفه، مالیات یا مجوز می‌تواند هزینه یا زمان راه‌اندازی را بالا ببرد.",
                              "probability": "متوسط", "impact": "متوسط", "mitigation": "پیگیری مجوزها پیش از تعهد سرمایه."}],
        "summary": f"سطح ریسک {level} (امتیاز {fa(s)} از ۱۰).",
    }


def swot(f: dict) -> dict:
    x = _derived(f)
    st: list[str] = []
    wk: list[str] = []
    (st if f["npv"] > 0 else wk).append(f"ارزش فعلی خالص {'مثبت' if f['npv'] > 0 else 'منفی'} ({fa(f['npv'])} میلیون ریال)")
    if f["irr"] is None:
        wk.append("نرخ بازده داخلی تعریف نمی‌شود")
    else:
        (st if x["irrGap"] > 0 else wk).append(f"نرخ بازده داخلی {fa(f['irr'], 1)}٪ در برابر نرخ تنزیل {fa(f['discount'], 1)}٪")
    if x["pbpYears"] is not None:
        (st if x["pbpYears"] <= 5 else wk).append(f"دورهٔ بازگشت سرمایه حدود {fa(x['pbpYears'], 1)} سال")
    else:
        wk.append("دورهٔ بازگشت سرمایه در افق طرح به دست نمی‌آید")
    if f["bep"] is None:
        wk.append("در هیچ ظرفیتی سربه‌سر نمی‌شود")
    elif f["bep"]:
        (st if f["bep"] < 60 else wk).append(f"نقطهٔ سربه‌سر در {fa(f['bep'], 1)}٪ ظرفیت")
    if x["margin"] is not None:
        (st if x["margin"] >= 15 else wk).append(f"حاشیهٔ سود عملیاتی {fa(x['margin'], 1)}٪ در ظرفیت کامل")
    if f["headcount"]:
        st.append(f"اشتغال‌زایی {fa(f['headcount'])} نفر")
    if (x["fixedShare"] or 0) > 45:
        wk.append(f"سهم هزینهٔ ثابت {fa(x['fixedShare'], 1)}٪ از کل هزینه")
    if f["lastNet"] > f["firstNet"] > 0:
        st.append("سود عملیاتی با رسیدن به ظرفیت کامل رشد می‌کند")
    opp = ["رشد تدریجی بهره‌برداری از ظرفیت در سال‌های بعد",
           "امکان صادرات یا بازارهای جدید در صورت رقابتی بودن قیمت",
           "تسهیلات و مشوق‌های سرمایه‌گذاری بسته به منطقه و صنعت"]
    thr = ["تورم و افزایش قیمت مواد اولیه", "نوسان نرخ ارز", "ورود رقبا و فشار بر قیمت فروش"]
    if f["inflation"] >= 25:
        thr.insert(0, f"تورم فرض‌شدهٔ {fa(f['inflation'], 1)}٪")
    score = _score(f, x)
    return {
        "strengths": st or ["نقطهٔ قوت مالی برجسته‌ای در شاخص‌ها دیده نمی‌شود"],
        "weaknesses": wk or ["ضعف مالی برجسته‌ای در شاخص‌ها دیده نمی‌شود"],
        "opportunities": opp,
        "threats": thr,
        "overall_assessment": f"امتیاز توجیه‌پذیری {fa(score)} از ۱۰۰ — {_label(score)}.",
        "recommendation": ("اجرای طرح با پایش ریسک‌های فهرست‌شده" if score >= 75 else
                           ("بازبینی فرض‌ها و تحلیل حساسیت پیش از تصمیم" if score >= 50 else
                            "بازطراحی طرح پیش از هر تعهد سرمایه")),
    }


def market_analysis(f: dict) -> dict:
    x = _derived(f)
    def force(level: str, text: str) -> dict:
        return {"level": level, "analysis": text}
    unknown = "نیاز به دادهٔ بازار"
    pricing = (f"حاشیهٔ سود عملیاتی در ظرفیت کامل {fa(x['margin'], 1)}٪ است؛ " +
               ("فضای کاهش قیمت برای رقابت وجود دارد." if x["margin"] >= 20 else
                "فضای کاهش قیمت کم است و رقابت قیمتی خطرناک است.")) if x["margin"] is not None else \
        "درآمد طرح در ظرفیت کامل مشخص نیست؛ تحلیل قیمت ممکن نیست."
    return {
        "target_market": "بازار هدف در شاخص‌های مالی نیست؛ از بخش «بازار» محتوای طرح تکمیل شود.",
        "market_size_assessment": "تحلیل قاعده‌محور اندازهٔ بازار را برآورد نمی‌کند.",
        "porters_five_forces": {
            "competitive_rivalry": force(unknown, "تعداد و اندازهٔ رقبا را در محتوای طرح ثبت کنید."),
            "supplier_power": force(unknown, "وابستگی به تأمین‌کنندگان کلیدی و جایگزین‌ها را مشخص کنید."),
            "buyer_power": force(unknown, "تمرکز فروش روی چند مشتری بزرگ قدرت چانه‌زنی آنها را بالا می‌برد."),
            "threat_of_substitutes": force(unknown, "کالاها یا خدمات جایگزین را فهرست کنید."),
            "threat_of_new_entrants": force("زیاد" if f["invest"] < 50000 else "متوسط",
                                            f"سرمایهٔ لازم برای ورود {fa(f['invest'])} میلیون ریال است؛ " +
                                            ("مانع ورود کم است." if f["invest"] < 50000 else "مانع ورود متوسط است.")),
        },
        "pricing_analysis": pricing,
        "distribution_channels": ["فروش مستقیم", "عاملان فروش", "فروش آنلاین"],
        "marketing_recommendations": ["آزمون بازار با پیش‌فروش پیش از سرمایه‌گذاری کامل",
                                      "تعریف مشتری هدف و قیمت‌گذاری بر پایهٔ ارزش"],
    }


def improvement_suggestions(f: dict) -> dict:
    x = _derived(f)
    fin: list[dict] = []
    ops: list[dict] = []
    strat: list[dict] = []
    if x["bepX"] > 60:
        fin.append({"suggestion": "کاهش هزینهٔ ثابت برای پایین آوردن نقطهٔ سربه‌سر",
                    "expected_impact": "طرح اکنون در هیچ ظرفیتی سربه‌سر نمی‌شود" if f["bep"] is None else f"نقطهٔ سربه‌سر اکنون {fa(f['bep'], 1)}٪ ظرفیت است", "priority": "فوری"})
    if x["pbpYears"] is None or x["pbpYears"] > 5:
        fin.append({"suggestion": "سرمایه‌گذاری مرحله‌ای و اجارهٔ تجهیزات به‌جای خرید",
                    "expected_impact": "کوتاه شدن دورهٔ بازگشت سرمایه", "priority": "کوتاه‌مدت"})
    if x["irrGap"] < 5:
        fin.append({"suggestion": "بازبینی قیمت فروش و ترکیب محصول",
                    "expected_impact": "افزایش فاصلهٔ نرخ بازده داخلی از نرخ تنزیل", "priority": "فوری"})
    fin.append({"suggestion": "تأمین سرمایهٔ در گردش با تسهیلات کوتاه‌مدت",
                "expected_impact": "کاهش سرمایهٔ اولیهٔ سهامداران", "priority": "میان‌مدت"})
    if (x["personnelShare"] or 0) > 30:
        ops.append({"suggestion": "افزایش بهره‌وری نیروی انسانی و خودکارسازی",
                    "expected_impact": f"هزینهٔ پرسنل {fa(x['personnelShare'], 1)}٪ کل هزینه است", "priority": "میان‌مدت"})
    ops.append({"suggestion": "قرارداد بلندمدت با تأمین‌کنندگان اصلی",
                "expected_impact": "کاهش اثر تورم بر مواد اولیه", "priority": "کوتاه‌مدت"})
    strat.append({"suggestion": "پیش‌فروش یا قرارداد فروش پیش از راه‌اندازی",
                  "expected_impact": "کاهش ریسک تقاضا", "priority": "کوتاه‌مدت"})
    quick = ["تحلیل حساسیت قیمت و ظرفیت را اجرا کنید", "فرض‌های تورم و نرخ تنزیل را با منبع معتبر بسنجید"]
    critical = [i["suggestion"] for i in fin if i["priority"] == "فوری"] or ["پایش ماهانهٔ شاخص‌ها پس از راه‌اندازی"]
    return {"financial_improvements": fin, "operational_improvements": ops, "strategic_improvements": strat,
            "quick_wins": quick, "critical_actions": critical}


ANALYSES = {
    "executive_summary": executive_summary,
    "swot": swot,
    "risk": risk,
    "market_analysis": market_analysis,
    "improvement_suggestions": improvement_suggestions,
}


def analyze(kind: str, facts: dict) -> dict:
    fn = ANALYSES.get(kind, executive_summary)
    return fn(facts)
