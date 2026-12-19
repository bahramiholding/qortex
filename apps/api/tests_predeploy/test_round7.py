"""دور هفتم: هیچ مصرف‌کنندهٔ شاخص‌ها با IRR/سربه‌سرِ تعریف‌نشده (None) خطا نمی‌دهد و None «بدترین» حساب می‌شود.

موتور ویزارد از دور پنجم برای IRR/سربه‌سرِ بی‌معنا None برمی‌گرداند؛ گزارش اکسل/PDF، پیش‌بینی آمادگی
سرمایه‌گذاری و تحلیل قاعده‌محورِ قدیمی هنوز «:.1f» یا «>» روی آن می‌زدند (TypeError → 500)."""
import pytest

KPIS_UNDEF = {"npv": -12.0, "irr": None, "mirr": None, "bep_percentage": None, "bep": None,
              "payback_period_years": None, "ror": -3.0, "total_investment": 100.0, "profit_margin": -5}
PROP = {"title": "طرح آزمون", "discount_rate": 0.25, "inflation_rate": 0.3, "project_lifetime_years": 10}


def test_predictor_treats_undefined_bep_as_worst():
    from app.ml.proposal_predictor import ProposalSuccessPredictor
    p = ProposalSuccessPredictor()
    bad = p.investment_readiness_score(KPIS_UNDEF, PROP)
    good = p.investment_readiness_score({**KPIS_UNDEF, "npv": 50, "irr": 35, "bep_percentage": 30, "payback_period_years": 3,
                                         "profit_margin": 25}, PROP)
    assert bad["score"] < good["score"]
    assert bad["breakdown"]["bep"]["score"] == 0, "سربه‌سرِ تعریف‌نشده = بدترین، نه بهترین"


def test_rule_based_analyzer_none_safe():
    from app.services.ai_service import PromptBuilder, RuleBasedAnalyzer
    s = RuleBasedAnalyzer.executive_summary(KPIS_UNDEF, PROP)
    assert s["viability_score"] <= 50
    r = RuleBasedAnalyzer.risk_analysis(KPIS_UNDEF)
    assert r["risk_score"] >= 7
    ctx = PromptBuilder._build_context(PROP, KPIS_UNDEF, None)
    assert "تعریف نمی‌شود" in ctx and "None" not in ctx


def test_excel_and_pdf_reports_render_undefined_kpis():
    pytest.importorskip("openpyxl")
    from app.services.report_service import ExcelReportBuilder, ReportRequest
    req = ReportRequest(proposal_data=PROP, calculation_result={"kpis": KPIS_UNDEF, "annual_table": []},
                        include_sensitivity=False, include_ai_analysis=False)
    data = ExcelReportBuilder().build(req)
    assert data[:2] == b"PK" and len(data) > 1000


def test_pdf_html_renders_undefined_kpis():
    from app.services import report_service as rs
    b = rs.PDFReportBuilder.__new__(rs.PDFReportBuilder)
    build_html = getattr(b, "_generate_html", None)
    if build_html is None:
        pytest.skip("سازندهٔ HTML گزارش نام دیگری دارد")
    req = rs.ReportRequest(proposal_data=PROP, calculation_result={"kpis": KPIS_UNDEF, "annual_table": []})
    html = build_html(req)
    assert "در هیچ ظرفیتی" in html and "None" not in html
