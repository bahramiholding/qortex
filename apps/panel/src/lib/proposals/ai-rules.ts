/* تحلیل قاعده‌محور طرح — همتای apps/api/app/services/ai_rules.py (آزمون تطابق: tests/ai-rules.test.mjs با
   فیکسچر tests/fixtures/ai-rules.json که apps/api/tests/test_ai_rules.py می‌سازد).
   در حالت نمایشی (بدون سرور) زبانهٔ «تحلیل هوشمند» همین را نشان می‌دهد؛ در حالت سرور، پاسخ /ai/… است
   (هوش مصنوعی اگر کلید تنظیم شده باشد، وگرنه همین قواعد روی سرور).
   واحدها مثل موتور: میلیون ریال، درصد، و دورهٔ بازگشت به ماه. */

export interface Facts {
  /** irr/bep = null یعنی تعریف‌نشده: IRR بدون تغییر علامت جریان نقدی، سربه‌سر وقتی حاشیهٔ مشارکت ≤ ۰ (هرگز) */
  title: string; npv: number; irr: number | null; bep: number | null; ror: number; pbp: number | null; invest: number;
  discount: number; inflation: number; revenue100: number; fixed100: number; variable100: number;
  personnel: number; headcount: number; firstNet: number; lastNet: number;
}

const FA_MAP: Record<string, string> = { '0': '۰', '1': '۱', '2': '۲', '3': '۳', '4': '۴', '5': '۵', '6': '۶', '7': '۷', '8': '۸', '9': '۹', '.': '٫', ',': '٬', '-': '−' };
/** همتای fa() پایتون: هزارگان + رقم فارسی */
export function faNum(x: number, digits = 0): string {
  const v = Number(x) || 0;
  const s = digits
    ? v.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits })
    : Math.round(v).toLocaleString('en-US');
  return s.replace(/[0-9.,-]/g, (c) => FA_MAP[c]);
}
const n = (v: unknown) => { const x = Number(v); return Number.isFinite(x) ? x : 0; };
const r1 = (x: number) => Math.round(x * 10) / 10;
const nOrNull = (v: unknown) => (v == null || v === '' || !Number.isFinite(Number(v)) ? null : Number(v));

/** واقعیت‌های طرح از خروجی computeDetailedKPIs (همان detail سرور) */
export function factsFromKpis(k: any, wizard: any, title: string): Facts {
  const a = wizard?.assumptions ?? {};
  const bd = k?.breakdown ?? {};
  const yearly = k?.yearly ?? [];
  const disc = n(a.discount), infl = n(a.inflation);
  return {
    title: title ?? '',
    npv: n(k?.npv), irr: nOrNull(k?.irr), bep: nOrNull(k?.bep), ror: n(k?.ror),
    pbp: k?.pbp == null ? null : n(k.pbp), invest: n(k?.invest),
    discount: Math.round((disc <= 1 ? disc * 100 : disc) * 100) / 100,
    inflation: Math.round((infl <= 1 ? infl * 100 : infl) * 100) / 100,
    revenue100: n(k?.revenueAt100), fixed100: n(bd.fixedAt100), variable100: n(bd.variableAt100),
    personnel: n(bd.personnel), headcount: Math.trunc(n(k?.headcount)),
    firstNet: yearly.length ? n(yearly[0].net) : 0, lastNet: yearly.length ? n(yearly[yearly.length - 1].net) : 0,
  };
}

/* irrGap و bepX برای مقایسه همیشه عددند: IRR تعریف‌نشده با NPV مثبت (بدون سرمایه) = +∞ وگرنه −∞؛
   سربه‌سرِ تعریف‌نشده (هرگز) = +∞ — بدترین حالت، نه ۰ که بهترین حالت حساب می‌شد. */
interface Derived { margin: number | null; fixedShare: number | null; personnelShare: number | null; irrGap: number; bepX: number; pbpYears: number | null }
function derived(f: Facts): Derived {
  const rev = f.revenue100, cost = f.fixed100 + f.variable100;
  return {
    margin: rev > 0 ? r1(((rev - cost) / rev) * 100) : null,
    fixedShare: cost > 0 ? r1((f.fixed100 / cost) * 100) : null,
    personnelShare: cost > 0 ? r1((f.personnel / cost) * 100) : null,
    irrGap: f.irr == null ? (f.npv > 0 ? Infinity : -Infinity) : r1(f.irr - f.discount),
    bepX: f.bep == null ? Infinity : f.bep,
    pbpYears: f.pbp == null ? null : r1(f.pbp / 12),
  };
}

function score(f: Facts, x: Derived): number {
  let s = 50;
  s += f.npv > 0 ? 15 : -15;
  if (x.irrGap >= 10) s += 15; else if (x.irrGap > 0) s += 8; else s -= 10;
  const y = x.pbpYears;
  if (y == null) s -= 10; else if (y <= 3) s += 10; else if (y <= 5) s += 5; else if (y > 8) s -= 10;
  if (x.bepX && x.bepX < 50) s += 10; else if (x.bepX > 80) s -= 10;
  if (x.margin != null && x.margin >= 20) s += 5; else if (x.margin != null && x.margin < 5) s -= 5;
  return Math.max(0, Math.min(100, s));
}
const label = (s: number) => (s >= 75 ? 'توجیه‌پذیر' : s >= 50 ? 'نیاز به بررسی' : 'غیر توجیه‌پذیر');

export interface RiskItem { title: string; description: string; probability: string; impact: string; mitigation: string }

function riskItems(f: Facts, x: Derived): RiskItem[] {
  const items: RiskItem[] = [];
  if (x.bepX > 70) items.push({ title: 'نقطهٔ سربه‌سر بالا', description: f.bep == null ? 'حاشیهٔ هر واحد هزینهٔ متغیر را هم پوشش نمی‌دهد؛ طرح در هیچ ظرفیتی سربه‌سر نمی‌شود.' : `طرح تا ${faNum(f.bep, 1)}٪ ظرفیت زیان می‌دهد؛ کاهش فروش به‌سرعت به زیان می‌رسد.`, probability: 'زیاد', impact: 'زیاد', mitigation: 'کاهش هزینهٔ ثابت یا افزایش حاشیهٔ هر واحد پیش از اجرا.' });
  if (x.pbpYears == null || x.pbpYears > 6) items.push({ title: 'بازگشت سرمایهٔ طولانی', description: 'سرمایه دیر بازمی‌گردد و طرح در برابر تورم و تغییر نرخ ارز آسیب‌پذیر است.', probability: 'متوسط', impact: 'زیاد', mitigation: 'اجرای مرحله‌ای سرمایه‌گذاری و تأمین مالی بلندمدت.' });
  if (x.irrGap < 5) items.push({ title: 'حاشیهٔ کم بازده نسبت به نرخ تنزیل', description: f.irr == null ? 'جریان نقدی طرح سرمایه را بازنمی‌گرداند و نرخ بازده داخلی تعریف نمی‌شود.' : `فاصلهٔ نرخ بازده داخلی و نرخ تنزیل ${faNum(x.irrGap, 1)} واحد است؛ خطای کوچک در فرض‌ها طرح را زیان‌ده می‌کند.`, probability: 'متوسط', impact: 'زیاد', mitigation: 'تحلیل حساسیت قیمت و ظرفیت و بازبینی فرض‌های فروش.' });
  if (x.fixedShare != null && x.fixedShare > 45) items.push({ title: 'سهم بالای هزینهٔ ثابت', description: `${faNum(x.fixedShare, 1)}٪ هزینه‌ها ثابت است و با افت فروش کم نمی‌شود.`, probability: 'متوسط', impact: 'متوسط', mitigation: 'برون‌سپاری بخشی از عملیات یا قراردادهای هزینهٔ متغیر.' });
  if (x.personnelShare != null && x.personnelShare > 35) items.push({ title: 'وابستگی به هزینهٔ نیروی انسانی', description: `${faNum(x.personnelShare, 1)}٪ هزینه‌ها حقوق و دستمزد است و با افزایش سالانهٔ حقوق بالا می‌رود.`, probability: 'زیاد', impact: 'متوسط', mitigation: 'بهره‌وری، خودکارسازی و پیش‌بینی افزایش حقوق در بودجه.' });
  if (f.inflation >= 25) items.push({ title: 'تورم بالا', description: `تورم فرض‌شده ${faNum(f.inflation, 1)}٪ است؛ اگر قیمت فروش هم‌پای هزینه بالا نرود سود کم می‌شود.`, probability: 'زیاد', impact: 'زیاد', mitigation: 'بند تعدیل قیمت در قراردادهای فروش و خرید پیش‌خرید مواد.' });
  items.push({ title: 'نوسان نرخ ارز', description: 'بخشی از ماشین‌آلات و مواد ممکن است وابسته به ارز باشد.', probability: 'متوسط', impact: 'متوسط', mitigation: 'خرید زودهنگام اقلام ارزبر و تنوع تأمین‌کننده.' });
  return items;
}

export function executiveSummary(f: Facts) {
  const x = derived(f); const s = score(f, x); const lb = label(s);
  const hl: string[] = [];
  hl.push(f.npv > 0
    ? `ارزش فعلی خالص مثبت است (${faNum(f.npv)} میلیون ریال)؛ طرح با نرخ تنزیل ${faNum(f.discount, 1)}٪ ارزش می‌آفریند.`
    : `ارزش فعلی خالص منفی است (${faNum(f.npv)} میلیون ریال)؛ با نرخ تنزیل ${faNum(f.discount, 1)}٪ سرمایه بازنمی‌گردد.`);
  hl.push(f.irr == null
    ? 'نرخ بازده داخلی تعریف نمی‌شود (جریان نقدی تغییر علامت ندارد).'
    : x.irrGap > 0
    ? `نرخ بازده داخلی ${faNum(f.irr, 1)}٪ است، ${faNum(x.irrGap, 1)} واحد بالاتر از نرخ تنزیل.`
    : `نرخ بازده داخلی ${faNum(f.irr, 1)}٪ است و از نرخ تنزیل بالاتر نیست.`);
  hl.push(x.pbpYears != null ? `دورهٔ بازگشت سرمایه حدود ${faNum(x.pbpYears, 1)} سال است.` : 'طرح در افق محاسبه به سود عملیاتی مثبت نمی‌رسد و دورهٔ بازگشت ندارد.');
  if (f.bep == null) hl.push('طرح در هیچ ظرفیتی به نقطهٔ سربه‌سر نمی‌رسد.');
  else if (f.bep) hl.push(`نقطهٔ سربه‌سر در ${faNum(f.bep, 1)}٪ ظرفیت است.`);
  if (x.margin != null) hl.push(`حاشیهٔ سود عملیاتی در ظرفیت کامل ${faNum(x.margin, 1)}٪ است.`);
  return {
    project_overview: `طرح «${f.title || 'بدون عنوان'}» با سرمایه‌گذاری کل ${faNum(f.invest)} میلیون ریال.`,
    investment_highlight: `کل سرمایه‌گذاری ${faNum(f.invest)} میلیون ریال؛ نرخ بازده سرمایه ${faNum(f.ror, 1)}٪.`,
    financial_highlights: hl,
    market_opportunity: 'این تحلیل قاعده‌محور به دادهٔ بازار دسترسی ندارد؛ اندازهٔ بازار و سهم هدف را کارشناس باید تأیید کند.',
    competitive_advantage: 'مزیت رقابتی از روی شاخص‌های مالی قابل تشخیص نیست و باید در محتوای طرح توضیح داده شود.',
    key_risks: riskItems(f, x).map((i) => i.title).slice(0, 4),
    conclusion: `امتیاز توجیه‌پذیری ${faNum(s)} از ۱۰۰ — ${lb}.`,
    viability_score: s,
    viability_label: lb,
  };
}

const FIN_TITLES = ['نقطهٔ سربه‌سر بالا', 'بازگشت سرمایهٔ طولانی', 'حاشیهٔ کم بازده نسبت به نرخ تنزیل', 'تورم بالا', 'نوسان نرخ ارز'];
export function risk(f: Facts) {
  const x = derived(f);
  let s = 3;
  if (f.npv < 0) s += 2;
  if (x.bepX > 70) s += 1;
  if (x.pbpYears == null || x.pbpYears > 6) s += 1;
  if (x.irrGap < 5) s += 1;
  if (f.inflation >= 25) s += 1;
  if ((x.fixedShare ?? 0) > 45) s += 1;
  s = Math.max(1, Math.min(10, s));
  const level = s <= 3 ? 'کم' : s <= 5 ? 'متوسط' : s <= 7 ? 'زیاد' : 'بحرانی';
  const items = riskItems(f, x);
  const fin = items.filter((i) => FIN_TITLES.includes(i.title));
  return {
    risk_score: s, risk_level: level,
    financial_risks: fin,
    market_risks: [{ title: 'تقاضای کمتر از برنامه', description: 'فروش طرح بر فرض بهره‌برداری از ظرفیت بنا شده است.', probability: 'متوسط', impact: 'زیاد', mitigation: 'پیش‌قرارداد فروش و آزمون بازار پیش از سرمایه‌گذاری کامل.' }],
    operational_risks: items.filter((i) => !fin.includes(i)),
    regulatory_risks: [{ title: 'تغییر مقررات و مجوزها', description: 'تغییر تعرفه، مالیات یا مجوز می‌تواند هزینه یا زمان راه‌اندازی را بالا ببرد.', probability: 'متوسط', impact: 'متوسط', mitigation: 'پیگیری مجوزها پیش از تعهد سرمایه.' }],
    summary: `سطح ریسک ${level} (امتیاز ${faNum(s)} از ۱۰).`,
  };
}

export function swot(f: Facts) {
  const x = derived(f);
  const st: string[] = [], wk: string[] = [];
  (f.npv > 0 ? st : wk).push(`ارزش فعلی خالص ${f.npv > 0 ? 'مثبت' : 'منفی'} (${faNum(f.npv)} میلیون ریال)`);
  if (f.irr == null) wk.push('نرخ بازده داخلی تعریف نمی‌شود');
  else (x.irrGap > 0 ? st : wk).push(`نرخ بازده داخلی ${faNum(f.irr, 1)}٪ در برابر نرخ تنزیل ${faNum(f.discount, 1)}٪`);
  if (x.pbpYears != null) (x.pbpYears <= 5 ? st : wk).push(`دورهٔ بازگشت سرمایه حدود ${faNum(x.pbpYears, 1)} سال`);
  else wk.push('دورهٔ بازگشت سرمایه در افق طرح به دست نمی‌آید');
  if (f.bep == null) wk.push('در هیچ ظرفیتی سربه‌سر نمی‌شود');
  else if (f.bep) (f.bep < 60 ? st : wk).push(`نقطهٔ سربه‌سر در ${faNum(f.bep, 1)}٪ ظرفیت`);
  if (x.margin != null) (x.margin >= 15 ? st : wk).push(`حاشیهٔ سود عملیاتی ${faNum(x.margin, 1)}٪ در ظرفیت کامل`);
  if (f.headcount) st.push(`اشتغال‌زایی ${faNum(f.headcount)} نفر`);
  if ((x.fixedShare ?? 0) > 45) wk.push(`سهم هزینهٔ ثابت ${faNum(x.fixedShare ?? 0, 1)}٪ از کل هزینه`);
  if (f.lastNet > f.firstNet && f.firstNet > 0) st.push('سود عملیاتی با رسیدن به ظرفیت کامل رشد می‌کند');
  const opp = ['رشد تدریجی بهره‌برداری از ظرفیت در سال‌های بعد', 'امکان صادرات یا بازارهای جدید در صورت رقابتی بودن قیمت', 'تسهیلات و مشوق‌های سرمایه‌گذاری بسته به منطقه و صنعت'];
  const thr = ['تورم و افزایش قیمت مواد اولیه', 'نوسان نرخ ارز', 'ورود رقبا و فشار بر قیمت فروش'];
  if (f.inflation >= 25) thr.unshift(`تورم فرض‌شدهٔ ${faNum(f.inflation, 1)}٪`);
  const s = score(f, x);
  return {
    strengths: st.length ? st : ['نقطهٔ قوت مالی برجسته‌ای در شاخص‌ها دیده نمی‌شود'],
    weaknesses: wk.length ? wk : ['ضعف مالی برجسته‌ای در شاخص‌ها دیده نمی‌شود'],
    opportunities: opp, threats: thr,
    overall_assessment: `امتیاز توجیه‌پذیری ${faNum(s)} از ۱۰۰ — ${label(s)}.`,
    recommendation: s >= 75 ? 'اجرای طرح با پایش ریسک‌های فهرست‌شده' : s >= 50 ? 'بازبینی فرض‌ها و تحلیل حساسیت پیش از تصمیم' : 'بازطراحی طرح پیش از هر تعهد سرمایه',
  };
}

export function marketAnalysis(f: Facts) {
  const x = derived(f);
  const force = (level: string, analysis: string) => ({ level, analysis });
  const unknown = 'نیاز به دادهٔ بازار';
  const pricing = x.margin != null
    ? `حاشیهٔ سود عملیاتی در ظرفیت کامل ${faNum(x.margin, 1)}٪ است؛ ` + (x.margin >= 20 ? 'فضای کاهش قیمت برای رقابت وجود دارد.' : 'فضای کاهش قیمت کم است و رقابت قیمتی خطرناک است.')
    : 'درآمد طرح در ظرفیت کامل مشخص نیست؛ تحلیل قیمت ممکن نیست.';
  return {
    target_market: 'بازار هدف در شاخص‌های مالی نیست؛ از بخش «بازار» محتوای طرح تکمیل شود.',
    market_size_assessment: 'تحلیل قاعده‌محور اندازهٔ بازار را برآورد نمی‌کند.',
    porters_five_forces: {
      competitive_rivalry: force(unknown, 'تعداد و اندازهٔ رقبا را در محتوای طرح ثبت کنید.'),
      supplier_power: force(unknown, 'وابستگی به تأمین‌کنندگان کلیدی و جایگزین‌ها را مشخص کنید.'),
      buyer_power: force(unknown, 'تمرکز فروش روی چند مشتری بزرگ قدرت چانه‌زنی آنها را بالا می‌برد.'),
      threat_of_substitutes: force(unknown, 'کالاها یا خدمات جایگزین را فهرست کنید.'),
      threat_of_new_entrants: force(f.invest < 50000 ? 'زیاد' : 'متوسط',
        `سرمایهٔ لازم برای ورود ${faNum(f.invest)} میلیون ریال است؛ ` + (f.invest < 50000 ? 'مانع ورود کم است.' : 'مانع ورود متوسط است.')),
    },
    pricing_analysis: pricing,
    distribution_channels: ['فروش مستقیم', 'عاملان فروش', 'فروش آنلاین'],
    marketing_recommendations: ['آزمون بازار با پیش‌فروش پیش از سرمایه‌گذاری کامل', 'تعریف مشتری هدف و قیمت‌گذاری بر پایهٔ ارزش'],
  };
}

export function improvementSuggestions(f: Facts) {
  const x = derived(f);
  const fin: { suggestion: string; expected_impact: string; priority: string }[] = [];
  const ops: typeof fin = [], strat: typeof fin = [];
  if (x.bepX > 60) fin.push({ suggestion: 'کاهش هزینهٔ ثابت برای پایین آوردن نقطهٔ سربه‌سر', expected_impact: f.bep == null ? 'طرح اکنون در هیچ ظرفیتی سربه‌سر نمی‌شود' : `نقطهٔ سربه‌سر اکنون ${faNum(f.bep, 1)}٪ ظرفیت است`, priority: 'فوری' });
  if (x.pbpYears == null || x.pbpYears > 5) fin.push({ suggestion: 'سرمایه‌گذاری مرحله‌ای و اجارهٔ تجهیزات به‌جای خرید', expected_impact: 'کوتاه شدن دورهٔ بازگشت سرمایه', priority: 'کوتاه‌مدت' });
  if (x.irrGap < 5) fin.push({ suggestion: 'بازبینی قیمت فروش و ترکیب محصول', expected_impact: 'افزایش فاصلهٔ نرخ بازده داخلی از نرخ تنزیل', priority: 'فوری' });
  fin.push({ suggestion: 'تأمین سرمایهٔ در گردش با تسهیلات کوتاه‌مدت', expected_impact: 'کاهش سرمایهٔ اولیهٔ سهامداران', priority: 'میان‌مدت' });
  if ((x.personnelShare ?? 0) > 30) ops.push({ suggestion: 'افزایش بهره‌وری نیروی انسانی و خودکارسازی', expected_impact: `هزینهٔ پرسنل ${faNum(x.personnelShare ?? 0, 1)}٪ کل هزینه است`, priority: 'میان‌مدت' });
  ops.push({ suggestion: 'قرارداد بلندمدت با تأمین‌کنندگان اصلی', expected_impact: 'کاهش اثر تورم بر مواد اولیه', priority: 'کوتاه‌مدت' });
  strat.push({ suggestion: 'پیش‌فروش یا قرارداد فروش پیش از راه‌اندازی', expected_impact: 'کاهش ریسک تقاضا', priority: 'کوتاه‌مدت' });
  const critical = fin.filter((i) => i.priority === 'فوری').map((i) => i.suggestion);
  return {
    financial_improvements: fin, operational_improvements: ops, strategic_improvements: strat,
    quick_wins: ['تحلیل حساسیت قیمت و ظرفیت را اجرا کنید', 'فرض‌های تورم و نرخ تنزیل را با منبع معتبر بسنجید'],
    critical_actions: critical.length ? critical : ['پایش ماهانهٔ شاخص‌ها پس از راه‌اندازی'],
  };
}

export const ANALYSES = {
  executive_summary: executiveSummary,
  swot,
  risk,
  market_analysis: marketAnalysis,
  improvement_suggestions: improvementSuggestions,
} as const;
export type AnalysisKind = keyof typeof ANALYSES;

export function analyzeAll(f: Facts): Record<AnalysisKind, any> {
  return Object.fromEntries(Object.entries(ANALYSES).map(([k, fn]) => [k, fn(f)])) as Record<AnalysisKind, any>;
}
