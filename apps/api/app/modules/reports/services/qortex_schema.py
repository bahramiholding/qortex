# -*- coding: utf-8 -*-

T, N, P, A, B, D = "text", "number", "percent", "area", "bool", "date"


def f(key, label, typ=T, hint="", opts=None):
    return {"kind": "field", "key": key, "label": label, "type": typ, "hint": hint, "opts": opts}


def sec(title):
    return {"kind": "section", "title": title}


def note(text):
    return {"kind": "note", "text": text}


def tbl(path, title, cols, rows=10, hint=""):
    return {"kind": "table", "path": path, "title": title, "cols": cols, "rows": rows, "hint": hint}


def c(key, label, typ=T, hint="", opts=None):
    return {"key": key, "label": label, "type": typ, "hint": hint, "opts": opts}


LEVELS = ["دیپلم", "کاردانی", "کارشناسی", "کارشناسی ارشد", "دکترا"]
ORIGIN = ["داخلی", "خارجی"]
LIC_STATUS = ["نیاز است", "در حال اخذ", "اخذشده"]
RISK_LEVEL = ["کم", "متوسط", "زیاد"]
YESNO = ["بله", "خیر"]

SHEETS = [
    dict(id="۰۱_کلیات", step="general", title="۱. مشخصات کلی",
         desc="هویت طرح — همان مرحلهٔ اول ویزارد.",
         blocks=[
             f("general.title", "عنوان طرح", T, "اجباری — حداقل ۳ کاراکتر"),
             f("general.projectType", "نوع طرح", T, "", ["production", "service", "agriculture", "tech"]),
             f("general.productName", "نام محصول/خدمت اصلی"),
             f("general.industry", "صنعت / حوزه فعالیت"),
             f("general.trl", "سطح آمادگی فناوری TRL", N, "عدد ۱ تا ۹"),
             sec("متن‌های تشریحی"),
             f("general.execSummary", "خلاصه مدیریتی", A, "حداقل ۵۰ کلمه توصیه می‌شود"),
             f("general.objectives", "اهداف طرح", A),
             f("general.innovations", "نوآوری‌ها", A),
             f("general.problems", "مسائلی که حل می‌کند", A),
             f("general.uvp", "ارزش پیشنهادی یکتا (UVP)", A),
             f("general.missionVisionValues", "مأموریت، چشم‌انداز و ارزش‌ها", A),
         ]),
    dict(id="۰۲_بوم", step="canvas", title="۲. بوم مدل کسب‌وکار",
         desc="یکی از دو بوم را انتخاب و همان را پر کنید؛ بومِ انتخاب‌نشده خالی بماند.",
         blocks=[
             f("canvas.mode", "بوم انتخابی", T, "lean = بوم ناب | bmc = بوم استاندارد", ["lean", "bmc"]),
             sec("بوم ناب (Lean Canvas)"),
             f("canvas.lean.problem", "مسئله", A),
             f("canvas.lean.solution", "راه‌حل", A),
             f("canvas.lean.keyMetrics", "شاخص‌های کلیدی", A),
             f("canvas.lean.uvp", "ارزش پیشنهادی یکتا", A),
             f("canvas.lean.unfairAdvantage", "مزیت رقابتی پایدار", A),
             f("canvas.lean.channels", "کانال‌ها", A),
             f("canvas.lean.customerSegments", "بخش‌های مشتری", A),
             f("canvas.lean.costStructure", "ساختار هزینه", A),
             f("canvas.lean.revenueStreams", "جریان‌های درآمدی", A),
             sec("بوم استاندارد (Business Model Canvas)"),
             f("canvas.bmc.customerSegments", "بخش‌های مشتری", A),
             f("canvas.bmc.valueProp", "ارزش پیشنهادی", A),
             f("canvas.bmc.channels", "کانال‌های توزیع", A),
             f("canvas.bmc.customerRelationships", "روابط با مشتری", A),
             f("canvas.bmc.revenueStreams", "جریان‌های درآمدی", A),
             f("canvas.bmc.keyResources", "منابع کلیدی", A),
             f("canvas.bmc.keyActivities", "فعالیت‌های کلیدی", A),
             f("canvas.bmc.keyPartners", "شرکای کلیدی", A),
             f("canvas.bmc.costStructure", "ساختار هزینه", A),
         ]),
    dict(id="۰۳_متقاضی", step="applicant", title="۳. مشخصات متقاضی",
         desc="بسته به حقیقی یا حقوقی بودن، فقط بخش مربوطه را پر کنید.",
         blocks=[
             f("applicant.personType", "نوع شخصیت", T, "individual = حقیقی | legal = حقوقی", ["individual", "legal"]),
             sec("شخص حقیقی"),
             f("applicant.individual.firstName", "نام"),
             f("applicant.individual.lastName", "نام خانوادگی"),
             f("applicant.individual.fatherName", "نام پدر"),
             f("applicant.individual.nationalId", "شماره ملی", T, "۱۰ رقم"),
             f("applicant.individual.educationDegree", "آخرین مدرک", T, "", LEVELS),
             f("applicant.individual.educationField", "رشته تحصیلی"),
             f("applicant.individual.experienceField", "زمینهٔ تجربه کاری"),
             f("applicant.individual.experienceOrg", "سازمان محل تجربه"),
             sec("شخص حقوقی"),
             f("applicant.legal.companyName", "نام شرکت"),
             f("applicant.legal.companyType", "نوع شرکت", T, "",
               ["سهامی خاص", "سهامی عام", "مسئولیت محدود", "تعاونی", "تضامنی"]),
             f("applicant.legal.regNumber", "شماره ثبت"),
             f("applicant.legal.regPlace", "محل ثبت"),
             f("applicant.legal.regDate", "تاریخ ثبت", T, "مثال: ۱۴۰۲/۰۵/۱۲"),
             sec("اطلاعات تماس"),
             f("applicant.contact.phone", "تلفن ثابت"),
             f("applicant.contact.mobile", "تلفن همراه"),
             f("applicant.contact.email", "پست الکترونیک"),
             sec("محل اجرای طرح"),
             f("applicant.location.province", "استان"),
             f("applicant.location.county", "شهرستان"),
             f("applicant.location.mainStreet", "نشانی"),
             f("applicant.location.postalCode", "کد پستی"),
             tbl("applicant.managers", "مدیران و اعضای هیئت‌مدیره", [
                 c("name", "نام"), c("family", "نام خانوادگی"),
                 c("position", "سمت"), c("sharePercent", "درصد سهم", N),
             ], rows=8),
         ]),
    dict(id="۰۴_محصولات", step="products", title="۴. محصولات و ظرفیت",
         desc="ظرفیت و قیمت هر محصول. مقادیر سالانه برای ۵ سال اول.",
         blocks=[
             f("costingMode", "روش هزینه‌یابی", T,
               "aggregate = تجمیعی | perProduct = به تفکیک محصول", ["aggregate", "perProduct"]),
             f("currencyUnit", "واحد مبالغ ورودی", T, "rial = ریال | million = میلیون ریال",
               ["rial", "million"]),
             tbl("products", "محصولات و خدمات", [
                 c("name", "نام محصول/خدمت"), c("unit", "واحد شمارش"),
                 c("nominalCapacity", "ظرفیت اسمی سالانه", N),
                 c("practicalCapacity", "ظرفیت عملی سالانه", N),
                 c("price", "قیمت واحد", N), c("minPrice", "حداقل قیمت", N), c("maxPrice", "حداکثر قیمت", N),
                 c("yearlyQty[0]", "مقدار سال ۱", N), c("yearlyQty[1]", "مقدار سال ۲", N),
                 c("yearlyQty[2]", "مقدار سال ۳", N), c("yearlyQty[3]", "مقدار سال ۴", N),
                 c("yearlyQty[4]", "مقدار سال ۵", N),
             ], rows=12),
         ]),
    dict(id="۰۵_فنی", step="technical", title="۵. مطالعه فنی",
         desc="ماشین‌آلات، مواد اولیه، فرآیند تولید و زمین.",
         blocks=[
             tbl("technical.machinery", "ماشین‌آلات و تجهیزات", [
                 c("name", "نام دستگاه"), c("qty", "تعداد", N), c("unitPrice", "قیمت واحد", N),
                 c("supplier", "تأمین‌کننده"), c("origin", "مبدأ", T, opts=ORIGIN),
             ], rows=12),
             tbl("technical.materials", "مواد اولیه", [
                 c("name", "نام ماده"), c("annualQty", "مصرف سالانه", N),
                 c("unit", "واحد"), c("unitPrice", "قیمت واحد", N),
             ], rows=12),
             sec("فرآیند و کیفیت"),
             f("technical.process", "شرح فرآیند تولید", A),
             f("technical.quality", "کنترل کیفیت و استانداردها", A),
             sec("زمین و محل"),
             f("technical.land.area", "مساحت زمین (متر مربع)", N),
             f("technical.land.ownership", "نوع مالکیت", T, "", ["ملکی", "استیجاری", "واگذاری"]),
             f("technical.land.location", "موقعیت مکانی"),
         ]),
    dict(id="۰۶_پرسنل", step="personnel", title="۶. نیروی انسانی",
         desc="ترکیب نیروی انسانی و حقوق ماهانه.",
         blocks=[
             tbl("personnel", "پرسنل", [
                 c("position", "سمت"), c("count", "تعداد", N),
                 c("salary", "حقوق ماهانه", N), c("level", "سطح تحصیلات", T, opts=LEVELS),
             ], rows=15),
         ]),
    dict(id="۰۷_هزینه‌ها", step="costs", title="۷. هزینه‌های تفصیلی",
         desc="هزینه‌های مستقیم، انرژی و نرخ‌های سربار.",
         blocks=[
             tbl("costs.direct", "هزینه‌های مستقیم تولید", [
                 c("name", "شرح هزینه"), c("annualQty", "مصرف سالانه", N),
                 c("unit", "واحد"), c("unitCost", "هزینه واحد", N),
             ], rows=12),
             tbl("costs.energy", "انرژی و حامل‌ها", [
                 c("item", "نوع حامل"), c("annualCost", "هزینه سالانه", N),
                 c("variablePortion", "سهم متغیر", P, "اعشاری بین ۰ تا ۱"),
             ], rows=8),
             sec("نرخ‌های سربار"),
             f("costs.annualRent", "اجارهٔ سالانه", N),
             f("costs.insuranceRate", "نرخ بیمه", P, "اعشاری — مثلاً 0.23"),
             f("costs.bonusMonths", "عیدی و پاداش (ماه)", N),
             f("costs.maintenanceRate", "نرخ تعمیر و نگهداری", P, "اعشاری — مثلاً 0.03"),
             f("costs.depreciationRate", "نرخ استهلاک", P, "اعشاری — مثلاً 0.10"),
         ]),
    dict(id="۰۸_مجوزها", step="legal", title="۸. مجوزها و تضمین‌ها",
         desc="مجوزهای لازم و تضامین قابل ارائه.",
         blocks=[
             tbl("legal.licenses", "مجوزها", [
                 c("name", "نام مجوز"), c("authority", "مرجع صدور"),
                 c("cost", "هزینه", N), c("validUntil", "اعتبار تا"),
                 c("status", "وضعیت", T, opts=LIC_STATUS),
             ], rows=10),
             tbl("legal.guarantees", "تضمین‌ها", [
                 c("type", "نوع تضمین"), c("amount", "مبلغ", N), c("provider", "ارائه‌دهنده"),
             ], rows=8),
         ]),
    dict(id="۰۹_بازار", step="market", title="۹. مطالعه بازار",
         desc="بازار هدف، رقبا و تحلیل‌های PESTEL، پنج نیروی پورتر و آمیخته بازاریابی.",
         blocks=[
             f("market.targetMarket", "بازار هدف", A),
             f("market.supplyDemand", "وضعیت عرضه و تقاضا", A),
             f("market.marketSizeAnnual", "اندازه بازار سالانه", N),
             f("market.targetSharePercent", "سهم بازار هدف (٪)", N, "عدد بین ۰ تا ۱۰۰"),
             f("market.growthRatePercent", "نرخ رشد سالانه بازار (٪)", N),
             sec("اندازه بازار — TAM / SAM / SOM"),
             f("market.tam", "TAM — کل بازار قابل دسترس", N),
             f("market.sam", "SAM — بازار قابل خدمت‌رسانی", N),
             f("market.som", "SOM — سهم قابل کسب", N),
             tbl("market.competitors", "رقبای اصلی", [
                 c("name", "نام رقیب"), c("share", "سهم بازار (٪)", N),
                 c("strengths", "نقاط قوت"), c("weaknesses", "نقاط ضعف"),
             ], rows=8),
             sec("تحلیل PESTEL"),
             f("market.pestel.political", "سیاسی", A),
             f("market.pestel.economic", "اقتصادی", A),
             f("market.pestel.social", "اجتماعی", A),
             f("market.pestel.technological", "فناورانه", A),
             f("market.pestel.environmental", "زیست‌محیطی", A),
             f("market.pestel.legal", "قانونی", A),
             sec("پنج نیروی پورتر"),
             f("market.porter.newEntrants", "تهدید تازه‌واردان", A),
             f("market.porter.suppliers", "قدرت چانه‌زنی تأمین‌کنندگان", A),
             f("market.porter.buyers", "قدرت چانه‌زنی خریداران", A),
             f("market.porter.substitutes", "تهدید محصولات جایگزین", A),
             f("market.porter.rivalry", "شدت رقابت درون صنعت", A),
             sec("آمیخته بازاریابی (7P)"),
             f("market.marketingMix.product", "محصول", A),
             f("market.marketingMix.price", "قیمت", A),
             f("market.marketingMix.place", "مکان و توزیع", A),
             f("market.marketingMix.promotion", "ترویج", A),
             f("market.marketingMix.people", "کارکنان", A),
             f("market.marketingMix.process", "فرآیند", A),
             f("market.marketingMix.physicalEvidence", "شواهد فیزیکی", A),
         ]),
    dict(id="۱۰_BCG", step="bcg", title="۱۰. ماتریس BCG", derived=True,
         desc="این مرحله ورودی ندارد. جایگاه طرح از «سهم بازار هدف» و «نرخ رشد بازار» شیت ۰۹ و سهم رقبا محاسبه می‌شود.",
         blocks=[note("ورودی ندارد — خروجی این ماتریس در شیت «۲۱_خروجی» و در خودِ سامانه دیده می‌شود.")]),
    dict(id="۱۱_ریسک", step="risk", title="۱۱. ریسک و SWOT",
         desc="تحلیل SWOT و فهرست ریسک‌ها با راهکار کاهش.",
         blocks=[
             f("risk.swot.strengths", "نقاط قوت", A, "هر مورد در یک خط"),
             f("risk.swot.weaknesses", "نقاط ضعف", A),
             f("risk.swot.opportunities", "فرصت‌ها", A),
             f("risk.swot.threats", "تهدیدها", A),
             tbl("risk.risks", "ریسک‌ها", [
                 c("type", "نوع ریسک"), c("level", "سطح", T, opts=RISK_LEVEL),
                 c("mitigation", "راهکار کاهش"),
             ], rows=10),
         ]),
    dict(id="۱۲_زنجیره‌ارزش", step="valueChain", title="۱۲. زنجیره ارزش",
         desc="برای هر فعالیت: شرح، هزینهٔ تخمینی و ارزش‌آفرینی.",
         blocks=[
             sec("فعالیت‌های اصلی"),
         ] + [
             x for k, lbl in [
                 ("inboundLogistics", "لجستیک ورودی"), ("operations", "عملیات"),
                 ("outboundLogistics", "لجستیک خروجی"), ("marketingSales", "بازاریابی و فروش"),
                 ("service", "خدمات پس از فروش"),
             ] for x in (
                 f(f"valueChain.primary.{k}.desc", f"{lbl} — شرح", A),
                 f(f"valueChain.primary.{k}.cost", f"{lbl} — هزینه", N),
                 f(f"valueChain.primary.{k}.value", f"{lbl} — ارزش‌آفرینی", A),
             )
         ] + [sec("فعالیت‌های پشتیبان")] + [
             x for k, lbl in [
                 ("infrastructure", "زیرساخت سازمانی"), ("hr", "منابع انسانی"),
                 ("techDevelopment", "توسعه فناوری"), ("procurement", "تدارکات"),
             ] for x in (
                 f(f"valueChain.support.{k}.desc", f"{lbl} — شرح", A),
                 f(f"valueChain.support.{k}.cost", f"{lbl} — هزینه", N),
                 f(f"valueChain.support.{k}.value", f"{lbl} — ارزش‌آفرینی", A),
             )
         ]),
    dict(id="۱۳_مالی", step="finance", title="۱۳. سرمایه و تأمین مالی",
         desc="سرمایه‌گذاری ثابت، ساختار مالکیت و منابع تأمین مالی.",
         blocks=[
             sec("سرمایه‌گذاری ثابت"),
             f("finance.fixedCapitalItems.land", "زمین", N),
             f("finance.fixedCapitalItems.sitePrep", "آماده‌سازی زمین", N),
             f("finance.fixedCapitalItems.building", "ساختمان", N),
             f("finance.fixedCapitalItems.installations", "تأسیسات", N),
             f("finance.fixedCapitalItems.labEquipment", "تجهیزات آزمایشگاهی", N),
             f("finance.fixedCapitalItems.vehicles", "وسایل نقلیه", N),
             f("finance.fixedCapitalItems.officeFurniture", "اثاثه اداری", N),
             f("finance.contingencyRate", "نرخ پیش‌بینی نشده", P, "اعشاری — مثلاً 0.05"),
             f("finance.workingCapitalOverride", "سرمایه در گردش (دستی)", N, "خالی = محاسبهٔ خودکار سامانه"),
             sec("مالکیت و تأمین مالی"),
             f("finance.ownershipType", "نوع مالکیت", T, "", ["company", "individual", "cooperative"]),
             f("finance.companyRegNumber", "شماره ثبت شرکت"),
             f("finance.loanRate", "نرخ سود تسهیلات (٪)", N),
             f("finance.loanYears", "مدت بازپرداخت (سال)", N),
             f("finance.equityRatio", "نسبت آورده (٪)", N),
             tbl("finance.shareholders", "سهامداران", [
                 c("name", "نام"), c("sharePercent", "درصد سهم", N), c("amount", "مبلغ آورده", N),
             ], rows=10),
             tbl("finance.financingSources", "منابع تأمین مالی", [
                 c("source", "منبع", T, opts=["آورده متقاضی", "تسهیلات بانکی", "سرمایه‌گذار", "کمک بلاعوض"]),
                 c("amount", "مبلغ", N),
             ], rows=8),
             tbl("finance.teamMembers", "تیم اجرایی", [
                 c("name", "نام"), c("role", "نقش"),
             ], rows=8),
         ]),
    dict(id="۱۴_خروج", step="exitStrategy", title="۱۴. استراتژی خروج",
         desc="مسیرهای خروج سرمایه‌گذار و دورهای تأمین مالی.",
         blocks=[
             tbl("exitStrategy.routes", "مسیرهای احتمالی خروج", [
                 c("type", "نوع مسیر", T, opts=["عرضه اولیه سهام (IPO)", "فروش به شرکت بزرگ‌تر (M&A)",
                                            "بازخرید توسط بنیان‌گذاران", "فروش به سرمایه‌گذار دیگر (Secondary Sale)"]),
                 c("timeline", "افق زمانی (سال)", N),
                 c("likelihood", "احتمال وقوع", T, opts=["بالا", "متوسط", "پایین"]),
                 c("note", "شرح / پیش‌نیازها"),
             ], rows=6),
             tbl("exitStrategy.fundingRounds", "جدول سرمایه (Cap Table)", [
                 c("roundName", "نام دور", T, opts=["Pre-Seed", "Seed", "Series A", "Series B", "Series C+"]),
                 c("amountRial", "مبلغ جذب‌شده", N),
                 c("preMoneyValuation", "ارزش‌گذاری پیش از سرمایه", N),
                 c("equityPct", "سهم واگذارشده (٪)", N),
             ], rows=8),
             sec("پارامترهای ارزش‌گذاری"),
             f("exitStrategy.initialInvestment", "سرمایه‌گذاری اولیه", N),
             f("exitStrategy.investorEquityPct", "سهم سرمایه‌گذار (٪)", N),
             f("exitStrategy.basisType", "مبنای ارزش‌گذاری", T, "", ["revenue", "ebitda", "netProfit"]),
             f("exitStrategy.exitYearBasis", "سال مبنای خروج", N),
             f("exitStrategy.valuationMultiple", "ضریب ارزش‌گذاری", N, "مثلاً 4.5"),
         ]),
    dict(id="۱۵_ESG", step="esg", title="۱۵. ارزیابی ESG",
         desc="برای هر شاخص: شرح اقدامات و امتیاز از ۰ تا ۱۰۰.",
         blocks=[
             sec("زیست‌محیطی (Environmental)"),
         ] + [
             x for k, lbl in [
                 ("resourceEfficiency", "بهره‌وری منابع"), ("biodiversity", "تنوع زیستی"),
                 ("wasteEmissions", "پسماند و انتشار"),
             ] for x in (f(f"esg.environmental.{k}.desc", f"{lbl} — شرح", A),
                         f(f"esg.environmental.{k}.score", f"{lbl} — امتیاز", N, "۰ تا ۱۰۰"))
         ] + [sec("اجتماعی (Social)")] + [
             x for k, lbl in [
                 ("laborConditions", "شرایط کار"), ("communityHealth", "سلامت جامعه"),
                 ("landResettlement", "زمین و جابه‌جایی"), ("culturalHeritage", "میراث فرهنگی"),
             ] for x in (f(f"esg.social.{k}.desc", f"{lbl} — شرح", A),
                         f(f"esg.social.{k}.score", f"{lbl} — امتیاز", N, "۰ تا ۱۰۰"))
         ] + [sec("حاکمیت شرکتی (Governance)")] + [
             x for k, lbl in [
                 ("riskManagementSystem", "نظام مدیریت ریسک"),
                 ("transparencyAntiCorruption", "شفافیت و مبارزه با فساد"),
                 ("boardOversight", "نظارت هیئت‌مدیره"),
             ] for x in (f(f"esg.governance.{k}.desc", f"{lbl} — شرح", A),
                         f(f"esg.governance.{k}.score", f"{lbl} — امتیاز", N, "۰ تا ۱۰۰"))
         ]),
    dict(id="۱۶_زمان‌بندی", step="timeline", title="۱۶. زمان‌بندی اجرا",
         desc="مراحل اجرای طرح تا بهره‌برداری.",
         blocks=[
             tbl("timeline", "مراحل اجرا", [
                 c("activity", "شرح فعالیت"), c("startMonth", "ماه شروع", N),
                 c("duration", "مدت (ماه)", N), c("responsible", "مسئول"),
             ], rows=15),
         ]),
    dict(id="۱۷_دستاوردها", step="achievements", title="۱۷. نتایج و دستاوردها",
         desc="اشتغال‌زایی، صادرات و سایر دستاوردها.",
         blocks=[
             f("achievements.jobsDirect", "اشتغال مستقیم (نفر)", N),
             f("achievements.jobsIndirect", "اشتغال غیرمستقیم (نفر)", N),
             f("achievements.exportValue", "ارزش صادرات سالانه", N),
             f("achievements.exportMarkets", "بازارهای صادراتی هدف", A),
             f("achievements.otherAchievements", "سایر دستاوردها", A),
         ]),
    dict(id="۱۸_سوابق", step="research", title="۱۸. سوابق و مراجع علمی",
         desc="سوابق تحصیلی و اجرایی، پژوهش‌های پیشین و مراجع.",
         blocks=[
             f("research.education", "سوابق تحصیلی", A),
             f("research.executiveBackground", "سوابق اجرایی", A),
             f("research.priorResearch", "پژوهش‌های پیشین مرتبط", A),
             f("research.priorNonResearch", "فعالیت‌های غیرپژوهشی مرتبط", A),
             f("research.requestingOrg", "سازمان درخواست‌کننده"),
             f("research.supportingOrg", "سازمان حامی"),
             f("research.references", "مراجع علمی", A, "هر مرجع در یک خط"),
         ]),
    dict(id="۱۹_فرضیات", step="assumptions", title="۱۹. فرضیات مالی",
         desc="مهم‌ترین شیت — همهٔ محاسبات سامانه روی این اعداد انجام می‌شود.",
         blocks=[
             f("assumptions.capacity", "ظرفیت تولید سالانه", N),
             f("assumptions.price", "قیمت فروش هر واحد", N),
             f("assumptions.invest", "کل سرمایه‌گذاری (ریال)", N),
             f("assumptions.costRatio", "نسبت هزینه به درآمد", P, "اعشاری — مثلاً 0.6"),
             f("assumptions.inflation", "نرخ تورم سالانه", P, "اعشاری — مثلاً 0.2"),
             f("assumptions.discount", "نرخ تنزیل", P, "اعشاری — مثلاً 0.25"),
             f("assumptions.taxRate", "نرخ مالیات", P, "اعشاری — مثلاً 0.25"),
             f("assumptions.projectLifetimeYears", "طول عمر پروژه (سال)", N),
             f("assumptions.workingCapitalMonths", "دورهٔ سرمایه در گردش (ماه)", N),
             sec("ضریب بهره‌برداری ظرفیت"),
             f("assumptions.utilization[0]", "سال ۱", P, "اعشاری بین ۰ تا ۱"),
             f("assumptions.utilization[1]", "سال ۲", P),
             f("assumptions.utilization[2]", "سال ۳", P),
             f("assumptions.utilization[3]", "سال ۴", P),
             f("assumptions.utilization[4]", "سال ۵", P),
             sec("تحلیل حساسیت"),
             f("assumptions.sensitivity.optimisticRevenueAdj", "خوش‌بینانه — تغییر درآمد (٪)", N),
             f("assumptions.sensitivity.optimisticCostAdj", "خوش‌بینانه — تغییر هزینه (٪)", N),
             f("assumptions.sensitivity.pessimisticRevenueAdj", "بدبینانه — تغییر درآمد (٪)", N),
             f("assumptions.sensitivity.pessimisticCostAdj", "بدبینانه — تغییر هزینه (٪)", N),
         ]),
    dict(id="۲۰_روایت", step="storytelling", title="۲۰. روایت و داستان‌سرایی",
         desc="چارچوب SCR و هشت پرسش روایت.",
         blocks=[
             sec("چارچوب SCR"),
             f("storytelling.scr.situation", "وضعیت (Situation)", A),
             f("storytelling.scr.complication", "چالش (Complication)", A),
             f("storytelling.scr.resolution", "راه‌حل (Resolution)", A),
             sec("هشت پرسش روایت"),
             f("storytelling.narrative.whoWeAre", "ما که هستیم؟", A),
             f("storytelling.narrative.problemWeSee", "چه مسئله‌ای می‌بینیم؟", A),
             f("storytelling.narrative.whyItMatters", "چرا اهمیت دارد؟", A),
             f("storytelling.narrative.ourSolution", "راه‌حل ما چیست؟", A),
             f("storytelling.narrative.whyBetter", "چرا بهتر است؟", A),
             f("storytelling.narrative.howReachCustomer", "چگونه به مشتری می‌رسیم؟", A),
             f("storytelling.narrative.costRevenue", "هزینه و درآمد چگونه است؟", A),
             f("storytelling.narrative.whyTrustUs", "چرا به ما اعتماد کنند؟", A),
             sec("بازبینی اصول روایت"),
             f("storytelling.principlesCheck.customerHero", "مشتری قهرمان داستان است", B, "", YESNO),
             f("storytelling.principlesCheck.movementNotProduct", "یک حرکت است نه فقط محصول", B, "", YESNO),
             f("storytelling.principlesCheck.narrativeAndEconomics", "روایت و اقتصاد هم‌راستا هستند", B, "", YESNO),
             f("storytelling.principlesCheck.tangibleVision", "چشم‌انداز ملموس است", B, "", YESNO),
             f("storytelling.principlesCheck.noJumping", "بدون پرش منطقی", B, "", YESNO),
         ]),
]

OUTPUT_ROWS = [
    ("kpi.npv", "ارزش فعلی خالص (NPV) — میلیون ریال"),
    ("kpi.irr", "نرخ بازده داخلی (IRR) — درصد"),
    ("kpi.bep", "نقطه سربه‌سر (BEP) — درصد ظرفیت"),
    ("kpi.pbp", "دورهٔ بازگشت سرمایه (PBP) — ماه"),
    ("kpi.ror", "نرخ بازده سرمایه (ROR) — درصد"),
    ("kpi.invest", "کل سرمایه‌گذاری — میلیون ریال"),
    ("kpi.fixedCapital", "سرمایه‌گذاری ثابت — میلیون ریال"),
    ("kpi.workingCapital", "سرمایه در گردش — میلیون ریال"),
    ("kpi.headcount", "تعداد کل پرسنل — نفر"),
    ("kpi.employmentRatio", "سرمایه‌گذاری به ازای هر شغل — میلیون ریال"),
    ("kpi.bcgQuadrant", "جایگاه در ماتریس BCG"),
    ("kpi.esgTotal", "امتیاز کل ESG — از ۱۰۰"),
]
OUTPUT_YEARLY_COLS = [
    ("year", "سال"), ("revenue", "درآمد"), ("cost", "هزینه"),
    ("grossProfit", "سود ناخالص"), ("tax", "مالیات"),
    ("netProfit", "سود خالص"), ("cashFlow", "جریان نقدی"),
    ("discounted", "جریان نقدی تنزیل‌شده"), ("cumulative", "تجمعی"),
]
