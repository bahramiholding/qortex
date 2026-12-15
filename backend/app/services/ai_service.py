
from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
from collections.abc import AsyncGenerator
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from openai import AsyncOpenAI

try:
    from app.core.config import settings
    from app.core.logging import get_logger
    from app.core.redis import CacheService
    logger = get_logger(__name__)
    _ai_cache = CacheService(prefix="ai_v1")
except ImportError:
    import logging
    logger = logging.getLogger(__name__)
    settings = None
    _ai_cache = None


class AnalysisType(str, Enum):
    SWOT = "swot"
    RISK = "risk"
    EXECUTIVE_SUMMARY = "executive_summary"
    MARKET_ANALYSIS = "market_analysis"
    IMPROVEMENT_SUGGESTIONS = "improvement_suggestions"
    FULL_REPORT = "full_report"


class DataSanitizer:

    _STRIP_FIELDS = {
        "id", "org_id", "created_by", "assigned_to",
        "hashed_password", "totp_secret", "totp_secret_pending", "totp_recovery_codes", "refresh_token_hash",
        "email", "phone", "national_id", "tax_id",
        "bank_account", "credit_card",
        "locked_by", "locked_at",
        "calculation_result",
    }

    @classmethod
    def sanitize_proposal(cls, proposal_data: dict) -> dict:
        cleaned = {}
        for k, v in proposal_data.items():
            if k in cls._STRIP_FIELDS:
                continue
            if isinstance(v, dict):
                cleaned[k] = cls.sanitize_proposal(v)
            elif isinstance(v, list):
                cleaned[k] = [
                    cls.sanitize_proposal(i) if isinstance(i, dict) else i
                    for i in v
                ]
            else:
                cleaned[k] = v
        return cleaned

    @classmethod
    def sanitize_financials(cls, kpis: dict) -> dict:
        allowed_kpis = {
            "npv", "irr", "mirr", "payback_period_years",
            "discounted_payback_years", "ror", "roe",
            "bep_units", "bep_percentage", "bep_revenue",
            "total_investment", "revenue_at_full_capacity",
            "total_cost_at_full_capacity", "net_profit_at_full_capacity",
            "profit_margin", "annual_depreciation",
        }
        return {k: v for k, v in kpis.items() if k in allowed_kpis}


class PromptBuilder:

    SYSTEM_PROMPT = """تو یک تحلیلگر مالی و مشاور کسب‌وکار ارشد با تخصص در بازار ایران هستی.
وظیفه‌ات تحلیل طرح‌های تجاری و سرمایه‌گذاری است.
همیشه به فارسی پاسخ بده.
خروجی را دقیقاً به فرمت JSON درخواست شده برگردان — بدون هیچ توضیح اضافه خارج از JSON.
تحلیل‌هایت باید:
  - واقع‌بینانه و صادقانه باشند
  - بر اساس استانداردهای COMFAR و معیارهای بانکی ایران باشند
  - اعداد و شاخص‌های مالی را با دقت تفسیر کنند
  - ریسک‌های خاص بازار ایران (تورم، نوسان ارز، محدودیت‌ها) را لحاظ کنند"""

    @classmethod
    def build(
        cls,
        analysis_type: AnalysisType,
        proposal_info: dict,
        financials: dict,
        annual_table: list[dict] | None = None,
        lang: str = "fa",
    ) -> list[dict]:
        context = cls._build_context(proposal_info, financials, annual_table)
        user_prompt = cls._get_user_prompt(analysis_type, context)
        system = cls.SYSTEM_PROMPT
        if lang == "en":
            system = system.replace("همیشه به فارسی پاسخ بده.", "Always answer in English. Use these level words: Low, Medium, High, Critical.")
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": user_prompt},
        ]

    @classmethod
    def _build_context(
        cls,
        proposal_info: dict,
        financials: dict,
        annual_table: list[dict] | None,
    ) -> str:
        # v8.3.9 (ممیزی QX-LLM-01): عنوان طرح (اغلب نام شرکت یا پروژهٔ محرمانه) به ارائه‌دهندهٔ بیرونی فرستاده
        # نمی‌شود؛ تحلیل فقط به صنعت، استان، فرض‌ها و شاخص‌ها نیاز دارد. برای فرستادنش: AI_SEND_TITLE=1
        import os
        send_title = os.environ.get("AI_SEND_TITLE", "0").strip().lower() in ("1", "true", "yes", "on")
        title = proposal_info.get("title", "نامشخص") if send_title else "(برای حفظ محرمانگی فرستاده نشد)"
        lines = [
            f"**عنوان طرح:** {title}",
            f"**صنعت:** {proposal_info.get('industry', 'نامشخص')}",
            f"**استان:** {proposal_info.get('location_province', 'نامشخص')}",
            f"**نرخ تورم فرض شده:** {proposal_info.get('inflation_rate', 0) * 100:.0f}%",
            f"**نرخ تنزیل:** {proposal_info.get('discount_rate', 0) * 100:.0f}%",
            "",
            "**شاخص‌های مالی کلیدی (میلیون ریال):**",
            f"  - کل سرمایه‌گذاری: {financials.get('total_investment', 0):,.0f}",
            f"  - NPV: {financials.get('npv', 0):,.0f}",
            f"  - IRR: {_fmt(financials.get('irr'), '.2f', '%', 'تعریف نمی‌شود')}",
            f"  - دوره بازگشت: {_fmt(financials.get('payback_period_years'), '.2f', ' سال', 'در افق طرح به دست نمی‌آید')}",
            f"  - ROR: {financials.get('ror', 0):.2f}%",
            f"  - نقطه سربه‌سر: {_fmt(financials.get('bep_percentage'), '.1f', '% ظرفیت', 'در هیچ ظرفیتی سربه‌سر نمی‌شود')}",
            f"  - حاشیه سود: {financials.get('profit_margin', 0):.1f}%",
            f"  - درآمد در ظرفیت کامل: {financials.get('revenue_at_full_capacity', 0):,.0f}",
            f"  - سود خالص در ظرفیت کامل: {financials.get('net_profit_at_full_capacity', 0):,.0f}",
        ]

        if annual_table:
            lines += ["", "**جدول سالانه خلاصه:**"]
            for row in annual_table[:5]:
                lines.append(
                    f"  سال {row['year']}: "
                    f"درآمد={row['revenue']:,.0f}، "
                    f"هزینه={row['total_cost']:,.0f}، "
                    f"سود={row['net_profit']:,.0f}، "
                    f"CF={row['free_cash_flow']:,.0f}"
                )

        return "\n".join(lines)

    @classmethod
    def _get_user_prompt(cls, analysis_type: AnalysisType, context: str) -> str:
        prompts = {
            AnalysisType.SWOT: f"""
اطلاعات طرح:
{context}

تحلیل SWOT کامل این طرح تجاری را ارائه بده.
خروجی باید دقیقاً این JSON باشد:
{{
  "strengths": ["نقطه قوت ۱", "نقطه قوت ۲", ...],
  "weaknesses": ["نقطه ضعف ۱", "نقطه ضعف ۲", ...],
  "opportunities": ["فرصت ۱", "فرصت ۲", ...],
  "threats": ["تهدید ۱", "تهدید ۲", ...],
  "overall_assessment": "ارزیابی کلی در ۲-۳ جمله",
  "recommendation": "توصیه نهایی"
}}
حداقل ۳ آیتم برای هر بخش.
""",

            AnalysisType.RISK: f"""
اطلاعات طرح:
{context}

تحلیل جامع ریسک این طرح سرمایه‌گذاری را ارائه بده.
خروجی باید دقیقاً این JSON باشد:
{{
  "risk_score": عدد_بین_1_تا_10,
  "risk_level": "کم|متوسط|زیاد|بحرانی",
  "financial_risks": [
    {{"title": "عنوان ریسک", "description": "توضیح", "probability": "کم|متوسط|زیاد", "impact": "کم|متوسط|زیاد|بحرانی", "mitigation": "راه کاهش ریسک"}}
  ],
  "market_risks": [...],
  "operational_risks": [...],
  "regulatory_risks": [...],
  "summary": "خلاصه وضعیت ریسک"
}}
""",

            AnalysisType.EXECUTIVE_SUMMARY: f"""
اطلاعات طرح:
{context}

خلاصه اجرایی (Executive Summary) این طرح را بنویس.
خروجی باید دقیقاً این JSON باشد:
{{
  "project_overview": "معرفی مختصر طرح در ۲-۳ جمله",
  "investment_highlight": "نکات کلیدی سرمایه‌گذاری",
  "financial_highlights": ["نکته مالی ۱", "نکته مالی ۲", ...],
  "market_opportunity": "توضیح فرصت بازار",
  "competitive_advantage": "مزیت رقابتی اصلی",
  "key_risks": ["ریسک ۱", "ریسک ۲", ...],
  "conclusion": "نتیجه‌گیری و توصیه نهایی",
  "viability_score": عدد_بین_1_تا_100,
  "viability_label": "توجیه‌پذیر|نیاز به بررسی|غیر توجیه‌پذیر"
}}
""",

            AnalysisType.MARKET_ANALYSIS: f"""
اطلاعات طرح:
{context}

تحلیل بازار این طرح را بر اساس مدل Porter's Five Forces انجام بده.
خروجی باید دقیقاً این JSON باشد:
{{
  "target_market": "توصیف بازار هدف",
  "market_size_assessment": "ارزیابی اندازه بازار",
  "porters_five_forces": {{
    "competitive_rivalry": {{"level": "کم|متوسط|زیاد", "analysis": "..."}},
    "supplier_power": {{"level": "کم|متوسط|زیاد", "analysis": "..."}},
    "buyer_power": {{"level": "کم|متوسط|زیاد", "analysis": "..."}},
    "threat_of_substitutes": {{"level": "کم|متوسط|زیاد", "analysis": "..."}},
    "threat_of_new_entrants": {{"level": "کم|متوسط|زیاد", "analysis": "..."}}
  }},
  "pricing_analysis": "تحلیل قیمت‌گذاری",
  "distribution_channels": ["کانال ۱", "کانال ۲"],
  "marketing_recommendations": ["پیشنهاد ۱", "پیشنهاد ۲", ...]
}}
""",

            AnalysisType.IMPROVEMENT_SUGGESTIONS: f"""
اطلاعات طرح:
{context}

پیشنهادات عملی برای بهبود این طرح ارائه بده.
خروجی باید دقیقاً این JSON باشد:
{{
  "financial_improvements": [
    {{"suggestion": "پیشنهاد", "expected_impact": "تأثیر انتظاری", "priority": "فوری|کوتاه‌مدت|میان‌مدت"}}
  ],
  "operational_improvements": [...],
  "strategic_improvements": [...],
  "quick_wins": ["اقدام سریع ۱", "اقدام سریع ۲"],
  "critical_actions": ["اقدام حیاتی ۱", "اقدام حیاتی ۲"]
}}
""",

            AnalysisType.FULL_REPORT: f"""
اطلاعات طرح:
{context}

گزارش تحلیلی جامع این طرح سرمایه‌گذاری را تهیه کن.
خروجی باید دقیقاً این JSON باشد:
{{
  "executive_summary": {{
    "overview": "...", "viability_score": 0-100, "recommendation": "..."
  }},
  "swot": {{
    "strengths": [...], "weaknesses": [...], "opportunities": [...], "threats": [...]
  }},
  "financial_analysis": {{
    "npv_interpretation": "...",
    "irr_interpretation": "...",
    "payback_interpretation": "...",
    "overall_financial_health": "ضعیف|متوسط|خوب|عالی"
  }},
  "risk_assessment": {{
    "risk_score": 1-10,
    "top_risks": [...],
    "risk_level": "کم|متوسط|زیاد|بحرانی"
  }},
  "recommendations": {{
    "immediate_actions": [...],
    "medium_term_actions": [...],
    "success_factors": [...]
  }}
}}
""",
        }

        return prompts.get(analysis_type, prompts[AnalysisType.EXECUTIVE_SUMMARY])


class ResilientOpenAIClient:

    def __init__(self):
        self._client: "AsyncOpenAI | None" = None
        self._openai_module = None

    def _ensure_openai_imported(self):
        if self._openai_module is None:
            import openai as openai_module
            self._openai_module = openai_module
        return self._openai_module

    @property
    def client(self) -> "AsyncOpenAI":
        if self._client is None:
            if not settings.openai_api_key:
                raise ValueError("تحلیل هوش مصنوعی روی این سامانه فعال نیست")
            openai_module = self._ensure_openai_imported()
            self._client = openai_module.AsyncOpenAI(
                api_key=settings.openai_api_key,
                base_url=getattr(settings, "openai_base_url", "") or None,
                timeout=60.0,
                max_retries=3,
            )
        return self._client

    async def complete(
        self,
        messages: list[dict],
        temperature: float = 0.3,
        max_tokens: int = 2000,
    ) -> str:
        openai_module = self._ensure_openai_imported()

        for attempt in range(3):
            try:
                response = await self.client.chat.completions.create(
                    model=settings.openai_model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    response_format={"type": "json_object"},
                )
                content = response.choices[0].message.content or ""
                return content

            except openai_module.RateLimitError:
                wait = 2 ** attempt * 5
                logger.warning(f"OpenAI rate limit — waiting {wait}s (attempt {attempt + 1})")
                await asyncio.sleep(wait)

            except openai_module.APITimeoutError:
                logger.warning(f"OpenAI timeout (attempt {attempt + 1})")
                if attempt == 2:
                    raise

            except openai_module.APIConnectionError as e:
                logger.error(f"OpenAI connection error: {e}")
                raise

            except openai_module.AuthenticationError:
                logger.error("OpenAI API key نامعتبر است")
                raise

        raise RuntimeError("بعد از ۳ تلاش، API پاسخ نداد")

    async def stream(
        self,
        messages: list[dict],
        temperature: float = 0.3,
        max_tokens: int = 2000,
    ) -> AsyncGenerator[str, None]:
        try:
            stream = await self.client.chat.completions.create(
                model=settings.openai_model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
            )
            async for chunk in stream:
                delta = chunk.choices[0].delta
                if delta.content:
                    yield delta.content
        except Exception as e:
            logger.error(f"OpenAI streaming error: {e}")
            raise


def _bep(v) -> float:
    """سربه‌سرِ تعریف‌نشده (None، موتور ویزارد) یعنی «هرگز» — بدترین حالت در مقایسه‌ها، نه ۰ و نه خطای نوع."""
    try:
        return float(v) if v is not None else float("inf")
    except (TypeError, ValueError):
        return float("inf")


def _fmt(v, spec: str, unit: str, none_text: str) -> str:
    if v is None:
        return none_text
    try:
        return f"{float(v):{spec}}{unit}"
    except (TypeError, ValueError):
        return none_text


class RuleBasedAnalyzer:

    @staticmethod
    def executive_summary(financials: dict, proposal_info: dict) -> dict:
        npv = financials.get("npv", 0)
        irr = financials.get("irr") or 0
        discount_rate = (proposal_info.get("discount_rate") or 0.25) * 100
        pbp = financials.get("payback_period_years")
        bep_pct = _bep(financials.get("bep_percentage"))
        profit_margin = financials.get("profit_margin") or 0

        score = 50
        if npv > 0:
            score += 15
        if irr and irr > discount_rate:
            score += 15
        if pbp and pbp < 5:
            score += 10
        if profit_margin > 20:
            score += 10

        if score >= 75:
            viability = "توجیه‌پذیر"
        elif score >= 50:
            viability = "نیاز به بررسی"
        else:
            viability = "غیر توجیه‌پذیر"

        highlights = []
        if npv > 0:
            highlights.append(f"NPV مثبت ({npv:,.0f} میلیون ریال) نشان‌دهنده ارزش‌آفرینی طرح است")
        if irr and irr > discount_rate:
            highlights.append(f"IRR ({irr:.1f}%) بالاتر از نرخ تنزیل ({discount_rate:.0f}%) است")
        if pbp:
            highlights.append(f"دوره بازگشت سرمایه {pbp:.1f} سال")
        if bep_pct < 50:
            highlights.append(f"نقطه سربه‌سر پایین ({bep_pct:.1f}%) ریسک عملیاتی کمتری نشان می‌دهد")

        return {
            "project_overview": f"طرح {proposal_info.get('title', '')} با سرمایه‌گذاری کل {financials.get('total_investment', 0):,.0f} میلیون ریال",
            "investment_highlight": f"کل سرمایه‌گذاری: {financials.get('total_investment', 0):,.0f} میلیون ریال",
            "financial_highlights": highlights,
            "market_opportunity": "نیاز به تکمیل اطلاعات بازار توسط کارشناس",
            "competitive_advantage": "نیاز به تکمیل اطلاعات توسط متقاضی",
            "key_risks": [
                "ریسک تورم و نوسان قیمت مواد اولیه",
                "ریسک نوسان نرخ ارز",
                "ریسک تغییر سیاست‌های دولتی",
            ],
            "conclusion": f"طرح با امتیاز {score}/100 در سطح {viability} قرار دارد",
            "viability_score": score,
            "viability_label": viability,
            "_source": "rule_based_fallback",
        }

    @staticmethod
    def risk_analysis(financials: dict) -> dict:
        irr = financials.get("irr", 0) or 0
        npv = financials.get("npv", 0) or 0
        bep_pct = _bep(financials.get("bep_percentage"))
        pbp = financials.get("payback_period_years") or 10

        risk_score = 5
        if npv < 0:
            risk_score += 2
        if bep_pct > 70:
            risk_score += 1
        if pbp > 7:
            risk_score += 1
        if irr < 20:
            risk_score += 1
        risk_score = min(risk_score, 10)

        level_map = {(1, 3): "کم", (3, 5): "متوسط", (5, 7): "زیاد", (7, 11): "بحرانی"}
        risk_level = next(v for (lo, hi), v in level_map.items() if lo <= risk_score < hi)

        return {
            "risk_score": risk_score,
            "risk_level": risk_level,
            "financial_risks": [
                {
                    "title": "ریسک تورم",
                    "description": "افزایش هزینه‌های تولید در اثر تورم",
                    "probability": "زیاد",
                    "impact": "زیاد" if irr < 30 else "متوسط",
                    "mitigation": "تنظیم قرارداد با بند تعدیل قیمت"
                },
                {
                    "title": "ریسک نقدینگی",
                    "description": "عدم کافی بودن سرمایه در گردش",
                    "probability": "متوسط",
                    "impact": "زیاد",
                    "mitigation": "افتتاح خط اعتباری بانکی پیشگیرانه"
                },
            ],
            "market_risks": [
                {
                    "title": "نوسان تقاضا",
                    "description": "تغییر در تقاضای بازار",
                    "probability": "متوسط",
                    "impact": "زیاد",
                    "mitigation": "تنوع‌بخشی به محصولات و بازارها"
                }
            ],
            "operational_risks": [
                {
                    "title": "ریسک نیروی انسانی",
                    "description": "کمبود نیروی متخصص",
                    "probability": "متوسط",
                    "impact": "متوسط",
                    "mitigation": "برنامه آموزشی و نگهداشت کارکنان"
                }
            ],
            "regulatory_risks": [
                {
                    "title": "تغییر قوانین",
                    "description": "تغییر مقررات مربوط به صنعت",
                    "probability": "متوسط",
                    "impact": "متوسط",
                    "mitigation": "پیگیری مستمر تغییرات قانونی"
                }
            ],
            "summary": f"طرح در سطح ریسک {risk_level} قرار دارد (امتیاز: {risk_score}/10)",
            "_source": "rule_based_fallback",
        }


@dataclass
class AIAnalysisRequest:
    proposal_id: str
    analysis_type: AnalysisType
    proposal_data: dict
    calculation_result: dict
    force_refresh: bool = False
    lang: str = "fa"
    # v8.3.10 (QX-LLM-01): تنظیم سازمان (org_security.external_ai_allowed). خاموش ← هیچ داده‌ای به OpenAI نمی‌رود و
    # تحلیل با تحلیلگر داخلیِ قاعده‌محور انجام می‌شود (همان مسیری که بی کلید API هم اجرا می‌شود).
    external_ai_allowed: bool = True


@dataclass
class AIAnalysisResult:
    analysis_type: str
    result: dict
    from_cache: bool
    source: str
    duration_ms: float
    cached_at: str | None = None


class AIService:

    def __init__(self):
        self._openai = ResilientOpenAIClient()
        self._sanitizer = DataSanitizer()
        self._fallback = RuleBasedAnalyzer()

    def _cache_key(self, proposal_id: str, analysis_type: str, data_hash: str) -> str:
        return f"{proposal_id}:{analysis_type}:{data_hash}"

    def _data_hash(self, data: dict) -> str:
        key_data = {
            k: v for k, v in data.items()
            if k in (
                "title", "inflation_rate", "discount_rate", "tax_rate",
                "products", "utilization_rates",
                "investment_machinery", "investment_buildings",
                "investment_furniture", "investment_miscellaneous",
                "raw_material_cost_100pct", "annual_salary",
                "monthly_rent", "overhead_pct",
            )
        }
        serialized = json.dumps(key_data, sort_keys=True, default=str)
        return hashlib.sha256(serialized.encode()).hexdigest()[:16]

    async def analyze(self, request: AIAnalysisRequest) -> AIAnalysisResult:
        start_time = time.perf_counter()

        data_hash = self._data_hash(request.proposal_data)
        cache_key = self._cache_key(
            request.proposal_id,
            f"{request.analysis_type.value}:{request.lang}",
            data_hash + ":" + hashlib.sha256(json.dumps(request.calculation_result.get("kpis", {}), sort_keys=True, default=str).encode()).hexdigest()[:8]
            + ("" if request.external_ai_allowed else ":local"),
        )

        if not request.force_refresh:
            cached = await _ai_cache.get(cache_key)
            if cached:
                logger.info(
                    "AI analysis cache hit",
                    extra={"proposal_id": request.proposal_id, "type": request.analysis_type},
                )
                return AIAnalysisResult(
                    analysis_type=request.analysis_type.value,
                    result=cached["result"],
                    from_cache=True,
                    source=cached.get("source", "unknown"),
                    duration_ms=0,
                    cached_at=cached.get("cached_at"),
                )

        clean_proposal = self._sanitizer.sanitize_proposal(request.proposal_data)
        kpis = self._sanitizer.sanitize_financials(
            request.calculation_result.get("kpis", {})
        )
        annual_table = request.calculation_result.get("annual_table", [])[:5]

        messages = PromptBuilder.build(
            analysis_type=request.analysis_type,
            proposal_info=clean_proposal,
            financials=kpis,
            annual_table=annual_table,
            lang=request.lang,
        )

        source = "openai"
        try:
            if not settings.openai_api_key:
                raise ValueError("API key not configured")
            if not request.external_ai_allowed:
                raise ValueError("external AI disabled by organization")

            raw_response = await self._openai.complete(
                messages=messages,
                temperature=0.3,
                max_tokens=2500,
            )
            result = self._parse_response(raw_response)

        except Exception as exc:
            if request.external_ai_allowed:   # خاموش‌بودن به خواست سازمان خطا نیست
                logger.warning(
                    f"OpenAI failed, using rule-based fallback: {exc}",
                    extra={"proposal_id": request.proposal_id},
                )
            source = "rule_based_fallback"
            from app.services import ai_rules
            result = self._get_fallback(
                request.analysis_type, kpis, clean_proposal,
                facts=ai_rules.facts_from_calc(request.calculation_result, request.proposal_data),
            )

        from datetime import UTC, datetime
        cache_payload = {
            "result": result,
            "source": source,
            "cached_at": datetime.now(UTC).isoformat(),
        }
        await _ai_cache.set(cache_key, cache_payload, ttl=settings.ai_cache_ttl)

        duration_ms = (time.perf_counter() - start_time) * 1000
        logger.info(
            "AI analysis completed",
            extra={
                "proposal_id": request.proposal_id,
                "type": request.analysis_type,
                "source": source,
                "duration_ms": round(duration_ms, 0),
            },
        )

        return AIAnalysisResult(
            analysis_type=request.analysis_type.value,
            result=result,
            from_cache=False,
            source=source,
            duration_ms=round(duration_ms, 2),
        )

    async def analyze_full(self, request: AIAnalysisRequest) -> dict[str, AIAnalysisResult]:
        analysis_types = [
            AnalysisType.EXECUTIVE_SUMMARY,
            AnalysisType.SWOT,
            AnalysisType.RISK,
            AnalysisType.MARKET_ANALYSIS,
            AnalysisType.IMPROVEMENT_SUGGESTIONS,
        ]

        tasks = [
            self.analyze(AIAnalysisRequest(
                proposal_id=request.proposal_id,
                analysis_type=at,
                proposal_data=request.proposal_data,
                calculation_result=request.calculation_result,
                force_refresh=request.force_refresh,
                lang=request.lang,
                external_ai_allowed=request.external_ai_allowed,
            ))
            for at in analysis_types
        ]

        results_list = await asyncio.gather(*tasks, return_exceptions=True)

        results = {}
        for at, result in zip(analysis_types, results_list):
            if isinstance(result, Exception):
                logger.error(f"AI analysis failed for {at}: {result}")
                results[at.value] = AIAnalysisResult(
                    analysis_type=at.value,
                    result={"error": str(result)},
                    from_cache=False,
                    source="error",
                    duration_ms=0,
                )
            else:
                results[at.value] = result

        return results

    async def stream_analysis(
        self,
        request: AIAnalysisRequest,
    ) -> AsyncGenerator[str, None]:
        if not settings.openai_api_key or not request.external_ai_allowed:
            from app.services import ai_rules
            result = self._get_fallback(
                request.analysis_type,
                self._sanitizer.sanitize_financials(
                    request.calculation_result.get("kpis", {})
                ),
                request.proposal_data,
                facts=ai_rules.facts_from_calc(request.calculation_result, request.proposal_data),
            )
            yield json.dumps(result, ensure_ascii=False)
            return

        clean_proposal = self._sanitizer.sanitize_proposal(request.proposal_data)
        kpis = self._sanitizer.sanitize_financials(
            request.calculation_result.get("kpis", {})
        )
        messages = PromptBuilder.build(
            analysis_type=request.analysis_type,
            proposal_info=clean_proposal,
            financials=kpis,
        )

        async for chunk in self._openai.stream(messages):
            yield chunk

    def _parse_response(self, raw: str) -> dict:
        raw = raw.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        raw = raw.strip()
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            if match:
                return json.loads(match.group())
            size = len(raw)   # v8.4.2: فقط اندازه — پیش‌تر ۲۰۰ نویسهٔ پاسخ (محتوای طرح کاربر) در لاگ می‌ماند
            logger.error("Cannot parse AI response (%d chars)", size)
            return {"raw_response": raw, "parse_error": True}

    def _get_fallback(
        self,
        analysis_type: AnalysisType,
        financials: dict,
        proposal_info: dict,
        facts: dict | None = None,
    ) -> dict:
        from app.services import ai_rules
        f = facts or ai_rules.facts_from_calc({"kpis": financials}, proposal_info)
        out = ai_rules.analyze(analysis_type.value, f)
        out["_source"] = "rule_based_fallback"
        return out


ai_service = AIService()
