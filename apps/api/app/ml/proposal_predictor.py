
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class PredictionResult:
    score: float
    label: str
    confidence: float
    breakdown: dict[str, float]
    recommendations: list[str]
    risk_flags: list[str]
    bankability: str


class ProposalSuccessPredictor:

    THRESHOLDS = {
        "irr_excellent":     0.40,
        "irr_good":          0.30,
        "irr_acceptable":    0.20,
        "pbp_excellent":     3.0,
        "pbp_good":          5.0,
        "pbp_acceptable":    7.0,
        "bep_excellent":     0.30,
        "bep_good":          0.50,
        "bep_acceptable":    0.70,
        "margin_excellent":  0.30,
        "margin_good":       0.20,
        "margin_acceptable": 0.10,
    }

    def predict(self, kpis: dict[str, Any], proposal_data: dict[str, Any]) -> PredictionResult:
        discount_rate = proposal_data.get("discount_rate", 0.25)

        breakdown: dict[str, float] = {}
        recommendations: list[str] = []
        risk_flags: list[str] = []

        npv = kpis.get("npv", 0) or 0
        total_inv = kpis.get("total_investment", 1) or 1
        npv_ratio = npv / total_inv

        if npv > 0 and npv_ratio > 0.5:
            npv_score = 20.0
        elif npv > 0 and npv_ratio > 0.2:
            npv_score = 15.0
        elif npv > 0:
            npv_score = 10.0
        else:
            npv_score = 0.0
            risk_flags.append(f"NPV منفی ({npv:,.0f} م.ر) — طرح در نرخ تنزیل {discount_rate*100:.0f}٪ توجیه ندارد")
            recommendations.append("بررسی کاهش هزینه‌ها یا افزایش قیمت فروش برای مثبت کردن NPV")

        breakdown["npv"] = npv_score

        irr = kpis.get("irr") or 0
        irr_decimal = irr / 100 if irr > 1 else irr

        if irr_decimal >= self.THRESHOLDS["irr_excellent"]:
            irr_score = 20.0
        elif irr_decimal >= self.THRESHOLDS["irr_good"]:
            irr_score = 15.0
        elif irr_decimal >= self.THRESHOLDS["irr_acceptable"]:
            irr_score = 10.0
        elif irr_decimal > discount_rate:
            irr_score = 5.0
        else:
            irr_score = 0.0
            risk_flags.append(f"IRR ({irr:.1f}٪) پایین‌تر از نرخ تنزیل ({discount_rate*100:.0f}٪)")
            recommendations.append("بهبود سودآوری برای بالا بردن IRR بالاتر از نرخ تنزیل")

        breakdown["irr"] = irr_score

        pbp = kpis.get("payback_period_years")
        lifetime = proposal_data.get("project_lifetime_years", 10)

        if pbp is None:
            pbp_score = 0.0
            risk_flags.append("در عمر طرح بازگشت سرمایه حاصل نمی‌شود")
        elif pbp <= self.THRESHOLDS["pbp_excellent"]:
            pbp_score = 15.0
        elif pbp <= self.THRESHOLDS["pbp_good"]:
            pbp_score = 12.0
        elif pbp <= self.THRESHOLDS["pbp_acceptable"]:
            pbp_score = 8.0
        elif pbp < lifetime:
            pbp_score = 4.0
            recommendations.append(f"دوره بازگشت ({pbp:.1f} سال) قابل بهبود است")
        else:
            pbp_score = 0.0
            risk_flags.append(f"دوره بازگشت ({pbp:.1f} سال) از عمر طرح ({lifetime} سال) بیشتر است")

        breakdown["payback"] = pbp_score

        # None = هرگز سربه‌سر نمی‌شود → بدترین امتیاز (پیش‌تر «or 0» آن را بهترین امتیاز می‌کرد)
        _b = kpis.get("bep_percentage")
        bep_pct = float("inf") if _b is None else float(_b) / 100

        if bep_pct <= self.THRESHOLDS["bep_excellent"]:
            bep_score = 15.0
        elif bep_pct <= self.THRESHOLDS["bep_good"]:
            bep_score = 12.0
        elif bep_pct <= self.THRESHOLDS["bep_acceptable"]:
            bep_score = 7.0
        elif bep_pct < 1.0:
            bep_score = 3.0
            recommendations.append(f"نقطه سربه‌سر بالا ({bep_pct*100:.0f}٪) — ریسک عملیاتی زیاد است")
        else:
            bep_score = 0.0
            risk_flags.append("نقطه سربه‌سر بالاتر از ۱۰۰٪ ظرفیت — طرح زیان‌ده است")

        breakdown["bep"] = bep_score

        margin = (kpis.get("profit_margin") or 0) / 100

        if margin >= self.THRESHOLDS["margin_excellent"]:
            margin_score = 15.0
        elif margin >= self.THRESHOLDS["margin_good"]:
            margin_score = 11.0
        elif margin >= self.THRESHOLDS["margin_acceptable"]:
            margin_score = 6.0
        elif margin > 0:
            margin_score = 2.0
            recommendations.append("حاشیه سود پایین — بررسی ساختار هزینه‌ها پیشنهاد می‌شود")
        else:
            margin_score = 0.0
            risk_flags.append("حاشیه سود منفی در ظرفیت کامل")

        breakdown["profit_margin"] = margin_score

        mirr = kpis.get("mirr") or 0
        mirr_decimal = mirr / 100 if mirr > 1 else mirr

        if mirr_decimal >= 0.30:
            mirr_score = 10.0
        elif mirr_decimal >= 0.20:
            mirr_score = 7.0
        elif mirr_decimal > discount_rate:
            mirr_score = 4.0
        else:
            mirr_score = 0.0

        breakdown["mirr"] = mirr_score

        roe = (kpis.get("roe") or 0)
        if roe >= 30:
            roe_score = 5.0
        elif roe >= 20:
            roe_score = 4.0
        elif roe >= 10:
            roe_score = 2.0
        else:
            roe_score = 0.0

        breakdown["roe"] = roe_score

        total_score = sum(breakdown.values())

        if total_score >= 85:
            label = "عالی"
            bankability = "قابل ارائه به بانک"
        elif total_score >= 70:
            label = "خوب"
            bankability = "قابل ارائه به بانک"
        elif total_score >= 55:
            label = "متوسط"
            bankability = "نیاز به بهبود"
        elif total_score >= 35:
            label = "ضعیف"
            bankability = "نیاز به بهبود اساسی"
        else:
            label = "رد"
            bankability = "غیرقابل ارائه به بانک"

        data_completeness = sum([
            1 if npv != 0 else 0,
            1 if irr else 0,
            1 if pbp else 0,
            1 if bep_pct > 0 else 0,
            1 if margin != 0 else 0,
            1 if mirr else 0,
        ]) / 6
        confidence = round(0.6 + 0.4 * data_completeness, 2)

        if not recommendations and total_score >= 70:
            recommendations.append("طرح از نظر مالی در وضعیت مناسبی قرار دارد")
        if total_score >= 85:
            recommendations.append("آماده ارائه به بانک یا سرمایه‌گذار است")
        elif total_score >= 55:
            recommendations.append("با بهبود موارد ذکرشده، قابلیت تأمین مالی افزایش می‌یابد")

        return PredictionResult(
            score=round(total_score, 1),
            label=label,
            confidence=confidence,
            breakdown={k: round(v, 1) for k, v in breakdown.items()},
            recommendations=recommendations,
            risk_flags=risk_flags,
            bankability=bankability,
        )

    def investment_readiness_score(
        self, kpis: dict[str, Any], proposal_data: dict[str, Any]
    ) -> dict[str, Any]:
        result = self.predict(kpis, proposal_data)
        return {
            "score": result.score,
            "label": result.label,
            "confidence": result.confidence,
            "bankability": result.bankability,
            "breakdown": {
                "npv":           {"score": result.breakdown.get("npv", 0),           "max": 20, "label": "ارزش خالص فعلی"},
                "irr":           {"score": result.breakdown.get("irr", 0),           "max": 20, "label": "نرخ بازگشت داخلی"},
                "payback":       {"score": result.breakdown.get("payback", 0),       "max": 15, "label": "دوره بازگشت"},
                "bep":           {"score": result.breakdown.get("bep", 0),           "max": 15, "label": "نقطه سربه‌سر"},
                "profit_margin": {"score": result.breakdown.get("profit_margin", 0), "max": 15, "label": "حاشیه سود"},
                "mirr":          {"score": result.breakdown.get("mirr", 0),          "max": 10, "label": "IRR اصلاح‌شده"},
                "roe":           {"score": result.breakdown.get("roe", 0),           "max": 5,  "label": "بازده سهام"},
            },
            "recommendations": result.recommendations,
            "risk_flags": result.risk_flags,
        }


predictor = ProposalSuccessPredictor()
