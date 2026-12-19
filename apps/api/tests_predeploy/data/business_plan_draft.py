"""طرح تجاری نمونه برای آزمون سرتاسری — «کارخانهٔ ظروف یک‌بارمصرف زیست‌تخریب‌پذیر از باگاس نیشکر».
همهٔ مبالغ ریال (currencyUnit = rial). اعداد فرضی ولی هم‌مقیاس با بازار ۱۴۰۵ ایران."""

DRAFT = {
 "general": {
  "title": "کارخانهٔ ظروف یک‌بارمصرف زیست‌تخریب‌پذیر از باگاس نیشکر — اصفهان",
  "projectType": "production",
  "productName": "بشقاب، ظرف دربدار و لیوان باگاس",
  "industry": "صنایع بسته‌بندی و ظروف غذایی",
  "trl": 8,
  "execSummary": ("این طرح احداث واحد تولید ظروف یک‌بارمصرف زیست‌تخریب‌پذیر از خمیر باگاس نیشکر با ظرفیت ۱۱۰ هزار کارتن در سال "
                  "در شهرک صنعتی محمودآباد اصفهان است. باگاس پسماند کارخانه‌های نیشکر خوزستان است و امروز بیشتر سوزانده می‌شود؛ "
                  "طرح آن را به ظرفی تبدیل می‌کند که در ۹۰ روز در خاک تجزیه می‌شود و جایگزین ظروف پلاستیکی و فومی است. "
                  "بازار هدف رستوران‌ها، زنجیره‌های غذای بیرون‌بر، پذیرایی سازمان‌ها و صادرات به عراق و حاشیهٔ خلیج فارس است. "
                  "کل سرمایه‌گذاری حدود ۱٬۷۶۰ میلیارد ریال است که ۴۰٪ آن آوردهٔ سهامداران و ۶۰٪ تسهیلات صندوق نوآوری و بانک است."),
  "objectives": "تولید سالانه ۱۱۰ هزار کارتن ظرف زیست‌تخریب‌پذیر\nایجاد ۶۲ شغل مستقیم\nسهم ۸٪ از بازار ظروف یک‌بارمصرف اصفهان تا سال سوم\nصادرات ۲۰٪ تولید",
  "innovations": "قالب‌گیری حرارتی دومرحله‌ای با مصرف انرژی ۲۵٪ کمتر\nپوشش ضدچربی بدون PFAS",
  "problems": "آلودگی پلاستیک و فوم در پسماند شهری\nسوزاندن باگاس در خوزستان\nوابستگی به واردات ظروف زیست‌تخریب‌پذیر",
  "uvp": "ظرف کاملاً گیاهی، مقاوم تا ۱۲۰ درجه و قابل استفاده در مایکروویو، با قیمتی نزدیک به ظرف پلاستیکی",
  "missionVisionValues": "مأموریت: حذف ظرف پلاستیکی از سفرهٔ ایرانی\nچشم‌انداز: بزرگ‌ترین تولیدکنندهٔ ظروف گیاهی خاورمیانه تا ۱۴۱۰\nارزش‌ها: پایداری، کیفیت، شفافیت",
 },
 "canvas": {"mode": "lean", "lean": {
  "problem": "ظروف پلاستیکی آلاینده‌اند و جایگزین داخلی گران یا نایاب است",
  "solution": "ظرف قالبی از باگاس نیشکر با تولید انبوه داخلی",
  "keyMetrics": "حجم فروش ماهانه، نرخ ضایعات خط، سهم بازار، حاشیهٔ سود ناخالص",
  "uvp": "گیاهی، مقاوم، ارزان",
  "unfairAdvantage": "قرارداد بلندمدت تأمین باگاس با دو کشت‌وصنعت خوزستان",
  "channels": "فروش مستقیم به زنجیره‌ها، پخش‌کنندگان استانی، فروشگاه اینترنتی",
  "customerSegments": "رستوران‌ها، کترینگ‌ها، کافه‌ها، صادرات",
  "costStructure": "مواد اولیه ۴۵٪، انرژی ۱۰٪، نیروی انسانی ۱۲٪",
  "revenueStreams": "فروش عمده کارتنی، قرارداد سالانهٔ زنجیره‌ها",
 }},
 "applicant": {
  "personType": "legal",
  "legal": {"companyName": "سبزپیمانهٔ سپاهان", "companyType": "سهامی خاص", "regNumber": "۶۵۴۳۲",
            "regPlace": "اصفهان", "regDate": "۱۴۰۳/۰۸/۱۵"},
  "contact": {"phone": "03136201234", "mobile": "09131234567", "email": "info@sabzpeymaneh.example"},
  "location": {"province": "اصفهان", "county": "اصفهان", "mainStreet": "شهرک صنعتی محمودآباد، خیابان ۱۲",
               "postalCode": "8134567890"},
  "managers": [
   {"name": "مریم", "family": "کاظمی", "position": "مدیرعامل", "sharePercent": 35},
   {"name": "رضا", "family": "نوری", "position": "رئیس هیئت‌مدیره", "sharePercent": 35},
   {"name": "سارا", "family": "امینی", "position": "مدیر فنی", "sharePercent": 30},
  ],
 },
 "costingMode": "perProduct",
 "currencyUnit": "rial",
 "products": [
  {"name": "بشقاب باگاس ۲۲ سانتی (کارتن ۱۰۰۰ عددی)", "unit": "کارتن", "nominalCapacity": 60000, "practicalCapacity": 54000,
   "price": 24000000, "minPrice": 22000000, "maxPrice": 27000000},
  {"name": "ظرف دربدار ۷۵۰ سی‌سی (کارتن ۵۰۰ عددی)", "unit": "کارتن", "nominalCapacity": 30000, "practicalCapacity": 27000,
   "price": 31000000, "minPrice": 28000000, "maxPrice": 34000000},
  {"name": "لیوان دوجداره ۸ اونس (کارتن ۱۰۰۰ عددی)", "unit": "کارتن", "nominalCapacity": 20000, "practicalCapacity": 18000,
   "price": 20000000, "minPrice": 18000000, "maxPrice": 22000000},
 ],
 "technical": {
  "machinery": [
   {"name": "خط خمیرسازی و پالایش باگاس", "qty": 1, "unitPrice": 180000000000, "supplier": "ماشین‌سازی تبریز", "origin": "ایران"},
   {"name": "دستگاه قالب‌گیری حرارتی تمام‌اتوماتیک", "qty": 8, "unitPrice": 62000000000, "supplier": "Far East Machinery", "origin": "چین"},
   {"name": "پرس برش و لبه‌زنی", "qty": 4, "unitPrice": 9500000000, "supplier": "صنایع پرس اصفهان", "origin": "ایران"},
   {"name": "خط لیوان کاغذی دوجداره", "qty": 2, "unitPrice": 38000000000, "supplier": "Zhejiang Paper Cup", "origin": "چین"},
   {"name": "دیگ بخار ۵ تنی و کمپرسور", "qty": 1, "unitPrice": 41000000000, "supplier": "بویلر ایران", "origin": "ایران"},
  ],
  "materials": [
   {"name": "خمیر باگاس خشک", "annualQty": 4200, "unit": "تن", "unitPrice": 165000000},
   {"name": "مقوای لیوان PE", "annualQty": 650, "unit": "تن", "unitPrice": 420000000},
   {"name": "کارتن بسته‌بندی", "annualQty": 115000, "unit": "عدد", "unitPrice": 420000},
  ],
  "process": "خمیرسازی باگاس ← پالایش و افزودن ضدآب گیاهی ← قالب‌گیری حرارتی ← خشک‌کن ← برش لبه ← کنترل کیفیت ← بسته‌بندی",
  "quality": "ISO 22000، استاندارد ملی ۱۹۹۳۲ ظروف تماس با غذا، آزمون تجزیه‌پذیری EN 13432",
  "land": {"area": 8000, "ownership": "واگذاری", "location": "شهرک صنعتی محمودآباد اصفهان"},
 },
 "personnel": [
  {"position": "مدیرعامل", "count": 1, "salary": 950000000, "level": "مدیریت"},
  {"position": "مدیر فنی و تولید", "count": 1, "salary": 720000000, "level": "مدیریت"},
  {"position": "مهندس کنترل کیفیت", "count": 3, "salary": 380000000, "level": "کارشناس"},
  {"position": "کارشناس فروش و صادرات", "count": 4, "salary": 340000000, "level": "کارشناس"},
  {"position": "اپراتور خط", "count": 36, "salary": 220000000, "level": "کارگر ماهر"},
  {"position": "کارگر انبار و بسته‌بندی", "count": 12, "salary": 175000000, "level": "کارگر"},
  {"position": "اداری و مالی", "count": 5, "salary": 260000000, "level": "کارمند"},
 ],
 "costs": {
  "direct": [
   {"name": "خمیر باگاس خشک", "annualQty": 4200, "unit": "تن", "unitCost": 165000000},
   {"name": "مقوای لیوان PE", "annualQty": 650, "unit": "تن", "unitCost": 420000000},
   {"name": "کارتن و برچسب", "annualQty": 115000, "unit": "عدد", "unitCost": 420000},
   {"name": "افزودنی ضدآب و ضدچربی گیاهی", "annualQty": 85, "unit": "تن", "unitCost": 950000000},
  ],
  "energy": [
   {"item": "برق", "annualCost": 62000000000, "variablePortion": 0.8},
   {"item": "گاز", "annualCost": 38000000000, "variablePortion": 0.85},
   {"item": "آب", "annualCost": 4200000000, "variablePortion": 0.6},
  ],
  "annualRent": 0,
  "insuranceRate": 0.23,
  "bonusMonths": 2,
  "maintenanceRate": 0.03,
  "depreciationRate": 0.1,
 },
 "legal": {
  "licenses": [
   {"name": "جواز تأسیس", "authority": "سازمان صمت اصفهان", "cost": 850000000, "validUntil": "۱۴۰۶/۰۸/۳۰", "status": "دریافت‌شده"},
   {"name": "پروانهٔ ساخت سازمان غذا و دارو", "authority": "معاونت غذا و دارو", "cost": 1200000000, "validUntil": "", "status": "در جریان"},
  ],
  "guarantees": [{"type": "ضمانت‌نامهٔ بانکی", "amount": 120000000000, "provider": "بانک صنعت و معدن"}],
 },
 "market": {
  "targetMarket": "رستوران‌ها و غذای بیرون‌بر اصفهان، تهران و شیراز؛ صادرات به عراق",
  "supplyDemand": "تقاضای ظرف یک‌بارمصرف استان حدود ۹۰۰ میلیون عدد در سال؛ سهم زیست‌تخریب‌پذیر کمتر از ۳٪ و رو به رشد",
  "marketSizeAnnual": 42000000000000, "targetSharePercent": 8, "growthRatePercent": 18,
  "tam": 42000000000000, "sam": 9500000000000, "som": 760000000000,
  "competitors": [
   {"name": "واردات چینی", "share": 55, "strengths": "قیمت پایین", "weaknesses": "زمان تحویل طولانی، نوسان ارز"},
   {"name": "تولیدکنندهٔ داخلی الف", "share": 20, "strengths": "شبکهٔ پخش", "weaknesses": "تنوع کم محصول"},
  ],
  "pestel": {"political": "سیاست کاهش پلاستیک یک‌بارمصرف", "economic": "تورم و نوسان ارز",
             "social": "افزایش آگاهی محیط‌زیستی", "technological": "خطوط قالب‌گیری بومی",
             "environmental": "کاهش پسماند پلاستیک", "legal": "استانداردهای تماس با غذا"},
 },
 "risk": {
  "swot": {"strengths": "تأمین ارزان باگاس\nفناوری بومی‌شده", "weaknesses": "برند تازه",
           "opportunities": "ممنوعیت تدریجی پلاستیک\nبازار صادراتی", "threats": "واردات ارزان\nنوسان قیمت انرژی"},
  "risks": [
   {"type": "تأمین مواد اولیه", "level": "متوسط", "mitigation": "قرارداد سه‌ساله با دو تأمین‌کننده"},
   {"type": "ارزی", "level": "بالا", "mitigation": "خرید ماشین‌آلات در فاز اول و ذخیرهٔ قطعات"},
  ],
 },
 "finance": {
  "fixedCapitalItems": {"land": 96000000000, "sitePrep": 18000000000, "building": 265000000000,
                        "installations": 74000000000, "labEquipment": 21000000000, "vehicles": 28000000000,
                        "officeFurniture": 9000000000},
  "contingencyRate": 0.05,
  "ownershipType": "company",
  "companyRegNumber": "۶۵۴۳۲",
  "loanRate": 23, "loanYears": 5, "equityRatio": 40,
  "shareholders": [
   {"name": "مریم کاظمی", "sharePercent": 35, "amount": 246400000000},
   {"name": "رضا نوری", "sharePercent": 35, "amount": 246400000000},
   {"name": "سارا امینی", "sharePercent": 30, "amount": 211200000000},
  ],
  "financingSources": [
   {"source": "آوردهٔ سهامداران", "amount": 704000000000},
   {"source": "تسهیلات صندوق نوآوری و شکوفایی", "amount": 560000000000},
   {"source": "تسهیلات بانک صنعت و معدن", "amount": 496000000000},
  ],
 },
 "timeline": [
  {"activity": "خرید زمین و اخذ مجوزها", "startMonth": 1, "duration": 3, "responsible": "مدیرعامل"},
  {"activity": "ساخت سوله و تأسیسات", "startMonth": 3, "duration": 8, "responsible": "مدیر فنی"},
  {"activity": "خرید و نصب ماشین‌آلات", "startMonth": 6, "duration": 6, "responsible": "مدیر فنی"},
  {"activity": "تولید آزمایشی و اخذ پروانه", "startMonth": 12, "duration": 2, "responsible": "کنترل کیفیت"},
 ],
 "achievements": {"jobsDirect": 62, "jobsIndirect": 180, "exportValue": 470000000000, "exportMarkets": "عراق، عمان، امارات"},
 "assumptions": {
  "inflation": 0.3, "discount": 0.32, "taxRate": 0.25, "projectLifetimeYears": 7, "workingCapitalMonths": 3,
  "utilization": [0.45, 0.65, 0.8, 0.9, 1.0],
  "sensitivity": {"optimisticRevenueAdj": 10, "optimisticCostAdj": -5, "pessimisticRevenueAdj": -15, "pessimisticCostAdj": 10},
 },
 "storytelling": {"scr": {
  "situation": "هر روز میلیون‌ها ظرف پلاستیکی در ایران دور ریخته می‌شود.",
  "complication": "جایگزین گیاهی وارداتی و گران است و باگاس داخلی سوزانده می‌شود.",
  "resolution": "تبدیل باگاس به ظرف زیست‌تخریب‌پذیر با قیمت رقابتی در اصفهان.",
 }},
}
