/* برچسب‌ها، قالب‌بندی و فرم محرک‌ها — تنها جایی که واژگان بودجه به فارسی ترجمه می‌شود.
   هیچ محاسبهٔ مالی اینجا نیست: عدد رسمی همیشه از سرویس بودجه می‌آید. */
import { fmt, fmtDec, toFaDigits } from '@/lib/format';
import { displayDecimals, displayToRial, moneyUnitLabel, rialToDisplay } from '@/lib/money-display';
import type { BudgetRole, BudgetStatus, Cap, ProfileKind } from './types';

/* ── پول ─────────────────────────────────────────────────
   سرور ریال می‌دهد؛ کنسول کورتکس مبالغ را «میلیون ریال» نشان می‌دهد
   (MONEY_UNIT کیت). تبدیل فقط اینجا. */
export const toNum = (v: string | number | null | undefined): number => {
  if (v === null || v === undefined || v === '') return 0;
  const n = typeof v === 'number' ? v : Number(v);
  return Number.isFinite(n) ? n : 0;
};
/* کورتکس پلاس — نام تاریخی «toMillion» مانده ولی حالا به «واحد نمایش کاربر» تبدیل می‌کند
   (پیش‌فرض میلیون ریال؛ ریال، هزار ریال، تومان، دلار… — lib/money-display.ts). گرد به اعشارِ همان واحد
   پیش از قالب‌بندی: ۷− ریال باید «۰» شود نه «−۰» (انحراف تفریغ). */
export const toMillion = (rial: string | number | null | undefined): number => {
  const v = rialToDisplay(toNum(rial));
  const dp = displayDecimals();
  const r = Math.round(v * 10 ** dp) / 10 ** dp;
  return r === 0 ? 0 : v;
};
/** «۵۸۴٬۶۰۱» — مبلغ در واحد نمایش کاربر، رقم فارسی */
export const mr = (rial: string | number | null | undefined, lang: 'fa' | 'en' = 'fa'): string => {
  if (rial === null || rial === undefined || rial === '') return '—';
  const dp = displayDecimals();
  const s = dp ? fmtDec(toMillion(rial), dp, lang) : fmt(toMillion(rial), lang);
  return lang === 'fa' ? toFaDigits(s) : s;
};
/** برچسب واحد نمایش: «میلیون ریال»، «هزار تومان»، «دلار» */
export const unitLabel = (lang: 'fa' | 'en' = 'fa') => moneyUnitLabel(lang);
/** ریالِ کامل — برای نرخ‌ها (مثل نرخ شارژ هر متر) */
export const rl = (rial: string | number | null | undefined, lang: 'fa' | 'en' = 'fa'): string =>
  rial === null || rial === undefined || rial === '' ? '—' : (lang === 'fa' ? toFaDigits(fmt(toNum(rial), lang)) : fmt(toNum(rial), 'en'));
export const pctOf = (ratio: string | number | null | undefined, lang: 'fa' | 'en' = 'fa'): string => {
  if (ratio === null || ratio === undefined || ratio === '') return '—';
  const s = fmtDec(toNum(ratio) * 100, 1, lang);
  return lang === 'fa' ? `${s}٪` : `${s}%`;
};
export const faNum = (v: string | number, lang: 'fa' | 'en' = 'fa') => (lang === 'fa' ? toFaDigits(v) : String(v));
/** عنوان بودجه — عنوان پیش‌فرض «بودجهٔ سال ۱۴۰۵…» در انگلیسی «Budget 1405…»؛ عنوان دلخواه کاربر دست نمی‌خورد */
export const budgetTitle = (title: string, lang: 'fa' | 'en' = 'fa'): string => {
  if (lang === 'fa') return toFaDigits(title);
  const m = title.match(/^بودجهٔ سال\s*([0-9۰-۹]+)(.*)$/);
  return m ? `Budget ${m[1].replace(/[۰-۹]/g, (d) => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d)))}${m[2]}` : title;
};

/* ── وضعیت‌ها ─────────────────────────────────────────── */
export const STATUS_LABEL: Record<BudgetStatus, string> = {
  draft: 'پیش‌نویس', submitted: 'تقدیم‌شده', in_review: 'در بررسی', approved: 'مصوب',
  in_execution: 'در اجرا', closing: 'در حال بستن', closed: 'بسته', returned: 'برگشت برای اصلاح',
};
export const STATUS_TONE: Record<BudgetStatus, 'default' | 'success' | 'danger' | 'warning' | 'accent'> = {
  draft: 'default', submitted: 'accent', in_review: 'accent', approved: 'success',
  in_execution: 'success', closing: 'warning', closed: 'default', returned: 'danger',
};
/** ترتیب نوار پیشرفت چرخهٔ عمر (بخش ۹) */
export const LIFECYCLE: BudgetStatus[] = ['draft', 'submitted', 'in_review', 'approved', 'in_execution', 'closing', 'closed'];

export const PROFILE_LABEL: Record<ProfileKind, string> = {
  municipality: 'شهرداری', estate_service: 'شرکت خدماتی شهرک و ناحیهٔ صنعتی', village: 'دهیاری',
  state_company: 'شرکت دولتی یا وابسته', contractor: 'پیمانکار و مشاور عمرانی',
};
export const ROLE_LABEL: Record<BudgetRole, string> = {
  budget_expert: 'کارشناس بودجه', finance_manager: 'مدیر مالی', council_member: 'عضو کمیسیون / شورا / مجمع',
  unit_owner: 'مسئول واحد اجرایی', viewer: 'بیننده',
};
export const CAP_LABEL: Record<Cap, string> = {
  'budget.edit_draft': 'ویرایش پیش‌نویس', 'budget.submit': 'تقدیم', 'budget.review': 'نظر و برگشت',
  'budget.approve': 'ثبت مصوبه', 'budget.change_request': 'درخواست تغییر', 'budget.record_actual': 'ثبت عملکرد',
  'budget.view': 'مشاهده و گزارش', 'budget.manage': 'تنظیمات بودجه', 'budget.approve_transfer': 'تأیید جابه‌جایی',
};
export const CHANGE_KIND_LABEL = { amendment: 'اصلاحیه', supplement: 'متمم', transfer: 'جابه‌جایی' } as const;
export const CHANGE_STATUS_LABEL = { pending: 'در انتظار تأیید', approved: 'تأییدشده', rejected: 'ردشده', draft: 'پیش‌نویس' } as const;
export const SECTION_LABEL: Record<string, string> = {
  '1': 'منابع عمومی (درآمدها)', '2': 'واگذاری دارایی‌های سرمایه‌ای', '3': 'واگذاری دارایی‌های مالی',
  '4': 'هزینه‌های جاری', '5': 'تملک دارایی‌های سرمایه‌ای (عمرانی)', '6': 'تملک دارایی‌های مالی',
};
export const JALALI_MONTHS = ['فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور', 'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند'];
/** برچسب کوتاه ماه برای محور نمودار — در انگلیسی نام لاتین */
const MONTHS_EN_SHORT = ['Far', 'Ord', 'Kho', 'Tir', 'Mor', 'Sha', 'Meh', 'Aba', 'Aza', 'Dey', 'Bah', 'Esf'];
export const monthShort = (lang: 'fa' | 'en' = 'fa'): string[] => (lang === 'en' ? MONTHS_EN_SHORT : JALALI_MONTHS.map((m) => m.slice(0, 3)));

/* ── فرم محرک‌ها ──────────────────────────────────────────
   هر روش فقط ورودی‌های خودش را می‌خواهد (بخش ۱۳، گام ۳). کلیدها دقیقاً
   همان پارامترهای engine/revenue.py و engine/cost.py هستند. */
export type FieldKind = 'money' | 'rate' | 'number' | 'text' | 'select';
export interface DField { key: string; label: string; kind: FieldKind; hint?: string; options?: { value: string; label: string }[]; optional?: boolean }
export interface DList { key: string; label: string; item: DField[]; addLabel: string }
export interface MethodSpec { label: string; side: 'source' | 'use' | 'both'; hint: string; fields: DField[]; lists?: DList[]; collection?: 'required' | 'optional' | 'none' }

const ASSET_TYPES = [
  { value: 'asphalt', label: 'معابر آسفالتی (۳٪)' }, { value: 'water_sewer', label: 'شبکهٔ آب و فاضلاب (۲٪)' },
  { value: 'building', label: 'ساختمان (۱٫۵٪)' }, { value: 'machinery', label: 'ماشین‌آلات (۸٪)' },
];

export const METHODS: Record<string, MethodSpec> = {
  manual: { label: 'مبلغ دستی', side: 'both', hint: 'بدون محرک — مبلغ را مستقیم وارد کنید', fields: [{ key: 'amount', label: 'مبلغ', kind: 'money' }], collection: 'none' },
  growth: { label: 'رشد ساده', side: 'both', hint: 'عملکرد سال قبل × (۱ + نرخ رشد) — پایه «عملکرد» است نه «مصوب»',
    fields: [{ key: 'actual_prev', label: 'عملکرد سال قبل', kind: 'money' }, { key: 'growth', label: 'نرخ رشد', kind: 'rate' }], collection: 'required' },
  area_rate: { label: 'حق شارژ متراژی', side: 'source', hint: '۱۲ × Σ متراژ × ضریب × نرخ × سهم فعال',
    fields: [{ key: 'rate', label: 'نرخ ماهانهٔ هر متر وزنی (ریال)', kind: 'number' }],
    lists: [{ key: 'classes', label: 'طبقه‌های متراژ', addLabel: 'طبقهٔ تازه', item: [
      { key: 'name', label: 'طبقه', kind: 'text' }, { key: 'area', label: 'متراژ', kind: 'number' },
      { key: 'weight', label: 'ضریب', kind: 'number' }, { key: 'occupancy', label: 'سهم فعال', kind: 'rate' }] }], collection: 'required' },
  cost_recovery: { label: 'حق شارژ جبران هزینه', side: 'source', hint: 'r* = (هزینهٔ مشترک − سایر منابع) ÷ (۱۲ × نرخ وصول × متراژ وزنی) — سامانه نرخ پیشنهادی را می‌دهد',
    fields: [{ key: 'collection_rate', label: 'نرخ وصول سال جاری', kind: 'rate' }, { key: 'current_rate', label: 'نرخ فعلی (ریال)', kind: 'number', optional: true },
      { key: 'cost_basis_mode', label: 'مبنای هزینه', kind: 'select', options: [{ value: 'all_uses', label: 'کل مصارف' }, { value: 'opex', label: 'جاری (+سهم عمرانی)' }] },
      { key: 'capex_share', label: 'سهم عمرانی برای شارژ', kind: 'rate', optional: true }],
    lists: [{ key: 'classes', label: 'طبقه‌های متراژ', addLabel: 'طبقهٔ تازه', item: [
      { key: 'name', label: 'طبقه', kind: 'text' }, { key: 'area', label: 'متراژ', kind: 'number' },
      { key: 'weight', label: 'ضریب', kind: 'number' }, { key: 'occupancy', label: 'سهم فعال', kind: 'rate' }] }], collection: 'none' },
  count_x_fee: { label: 'تعداد × مبلغ', side: 'source', hint: 'حق عضویت، بهای خدمات ثابت',
    fields: [{ key: 'count', label: 'تعداد مشترک', kind: 'number' }, { key: 'fee', label: 'مبلغ سالانه', kind: 'money' }], collection: 'required' },
  metered: { label: 'کنتوری / پلکانی', side: 'source', hint: 'آب، فاضلاب، پسماند — حجم × تعرفه یا پلکان',
    fields: [{ key: 'volume', label: 'حجم یا وزن پیش‌بینی', kind: 'number' }, { key: 'price', label: 'تعرفه (ریال)', kind: 'number' }], collection: 'required' },
  permits: { label: 'پروانه و تراکم', side: 'source', hint: 'میانگین تعداد سه سال × ضریب بازار × متراژ × عوارض متر',
    fields: [{ key: 'history_counts', label: 'تعداد سه سال گذشته (با ویرگول)', kind: 'text' }, { key: 'market_factor', label: 'ضریب انتظار بازار', kind: 'number' },
      { key: 'avg_area', label: 'متراژ میانگین', kind: 'number' }, { key: 'rate_per_m2', label: 'عوارض هر متر (ریال)', kind: 'number' }], collection: 'required' },
  property_levy: { label: 'عوارض ملکی (نوسازی)', side: 'source', hint: '۲٫۵٪ × ارزش معاملاتی × پوشش',
    fields: [{ key: 'transaction_value', label: 'جمع ارزش معاملاتی', kind: 'money' }, { key: 'rate', label: 'نرخ قانونی', kind: 'rate' }, { key: 'coverage', label: 'پوشش پرونده‌ها', kind: 'rate' }], collection: 'required' },
  fixed: { label: 'مبلغ ثابت', side: 'both', hint: 'کمک دولت، کمک شرکت استانی', fields: [{ key: 'amount', label: 'مبلغ', kind: 'money' }], collection: 'optional' },
  asset_sale: { label: 'فروش دارایی', side: 'source', hint: 'Σ قیمت کارشناسی × احتمال فروش', fields: [],
    lists: [{ key: 'assets', label: 'دارایی‌ها', addLabel: 'دارایی تازه', item: [{ key: 'title', label: 'دارایی', kind: 'text' }, { key: 'price', label: 'قیمت کارشناسی', kind: 'money' }, { key: 'probability', label: 'احتمال فروش', kind: 'rate' }] }], collection: 'none' },
  loan: { label: 'دریافت وام', side: 'source', hint: 'اصل وام در سال دریافت', fields: [{ key: 'principal', label: 'اصل وام', kind: 'money' }], collection: 'none' },
  arrears: { label: 'وصول معوقات', side: 'source', hint: 'از جدول معوقات: Σ مانده × نرخ وصول همان عمر', fields: [], collection: 'none' },
  payroll: { label: 'حقوق و دستمزد', side: 'use', hint: 'Σ تعداد × (۱+بلاتصدی) × حقوق × (۱+افزایش) × [۱۲(۱+بیمه+اضافه‌کار) + عیدی]', fields: [],
    lists: [{ key: 'groups', label: 'گروه‌های شغلی', addLabel: 'گروه تازه', item: [
      { key: 'title', label: 'گروه', kind: 'text' }, { key: 'headcount', label: 'تعداد', kind: 'number' },
      { key: 'monthly_salary', label: 'حقوق ماهانهٔ پایه', kind: 'money' }, { key: 'vacancy_fill', label: 'بلاتصدی', kind: 'rate', optional: true },
      { key: 'overtime', label: 'اضافه‌کار', kind: 'rate', optional: true }] }] },
  energy: { label: 'انرژی و آب مصرفی', side: 'use', hint: 'Σ مصرف × تعرفه × (۱ + رشد تعرفه)', fields: [],
    lists: [{ key: 'items', label: 'حامل‌ها', addLabel: 'حامل تازه', item: [{ key: 'title', label: 'حامل', kind: 'text' }, { key: 'consumption', label: 'هزینهٔ فعلی (مصرف × تعرفه)', kind: 'money' }, { key: 'growth', label: 'رشد تعرفه', kind: 'rate', optional: true }] }] },
  maintenance: { label: 'نگهداری دارایی‌ها', side: 'use', hint: 'Σ ارزش جایگزینی × نرخ نگهداری', fields: [],
    lists: [{ key: 'assets', label: 'گروه‌های دارایی', addLabel: 'گروه تازه', item: [{ key: 'type', label: 'نوع', kind: 'select', options: ASSET_TYPES }, { key: 'replacement_value', label: 'ارزش جایگزینی', kind: 'money' }, { key: 'rate', label: 'نرخ (خالی = پیش‌فرض)', kind: 'rate', optional: true }] }] },
  service_contract: { label: 'قرارداد خدماتی', side: 'use', hint: 'قرارداد جاری × (۱+تعدیل) × ماه‌های باقی ÷ ۱۲ + قرارداد جدید',
    fields: [{ key: 'current_amount', label: 'مبلغ سالانهٔ قرارداد جاری', kind: 'money' }, { key: 'adjustment', label: 'نرخ تعدیل (خالی = فرض سال)', kind: 'rate', optional: true },
      { key: 'remaining_months', label: 'ماه‌های باقی‌مانده', kind: 'number', optional: true }, { key: 'new_amount', label: 'قرارداد جدید (سالانه)', kind: 'money', optional: true },
      { key: 'new_start_month', label: 'ماه شروع قرارداد جدید', kind: 'number', optional: true }] },
  loan_principal: { label: 'اصل قسط وام', side: 'use', hint: 'اقساط مساوی — سهم اصل (کد ۶)', fields: [
    { key: 'principal', label: 'اصل وام', kind: 'money' }, { key: 'rate', label: 'نرخ سود', kind: 'rate' }, { key: 'years', label: 'دوره (سال)', kind: 'number' },
    { key: 'year_index', label: 'چندمین سال', kind: 'number' }, { key: 'grace_years', label: 'تنفس (سال)', kind: 'number', optional: true }] },
  loan_interest: { label: 'سود قسط وام', side: 'use', hint: 'اقساط مساوی — سهم سود (جاری)', fields: [
    { key: 'principal', label: 'اصل وام', kind: 'money' }, { key: 'rate', label: 'نرخ سود', kind: 'rate' }, { key: 'years', label: 'دوره (سال)', kind: 'number' },
    { key: 'year_index', label: 'چندمین سال', kind: 'number' }, { key: 'grace_years', label: 'تنفس (سال)', kind: 'number', optional: true }] },
  projects: { label: 'پروژه‌های عمرانی', side: 'use', hint: 'جمع سهم امسالِ کارت‌های پروژهٔ همین ردیف', fields: [] },
};

/** روش‌های مجاز برای یک ردیف — همان قاعدهٔ سرور (set_driver). */
export function methodsFor(kind: 'source' | 'use', cls: string | null): string[] {
  return Object.entries(METHODS)
    .filter(([k, m]) => (m.side === 'both' || m.side === kind) && (k !== 'projects' || cls === 'capex'))
    .map(([k]) => k);
}

export const BOQ_PATTERNS: Record<string, { label: string; fields: DField[] }> = {
  overlay: { label: 'روکش و لکه‌گیری', fields: [
    { key: 'length', label: 'طول (متر)', kind: 'number' }, { key: 'width', label: 'عرض (متر)', kind: 'number' },
    { key: 'damage_pct', label: 'درصد خرابی', kind: 'rate', optional: true }, { key: 'thickness', label: 'ضخامت (متر)', kind: 'number' },
    { key: 'price_per_ton', label: 'بهای هر تن', kind: 'money' }, { key: 'milling_price', label: 'تراش هر مترمربع', kind: 'money', optional: true }] },
  asphalt_new: { label: 'آسفالت جدید', fields: [
    { key: 'length', label: 'طول (متر)', kind: 'number' }, { key: 'width', label: 'عرض (متر)', kind: 'number' },
    { key: 'subbase_price', label: 'زیرسازی هر مترمربع', kind: 'money', optional: true }] },
  wall: { label: 'دیوار و حصار', fields: [
    { key: 'length', label: 'طول (متر)', kind: 'number' }, { key: 'height', label: 'ارتفاع (متر)', kind: 'number' },
    { key: 'type', label: 'نوع', kind: 'select', options: [{ value: 'بلوکی', label: 'بلوکی' }, { value: 'فنس', label: 'فنس' }, { value: 'پیش‌ساخته', label: 'پیش‌ساخته' }] },
    { key: 'price_per_m2', label: 'بهای هر مترمربع', kind: 'money' }, { key: 'footing_price', label: 'پی هر متر', kind: 'money', optional: true },
    { key: 'doors', label: 'تعداد درب', kind: 'number', optional: true }, { key: 'door_price', label: 'بهای هر درب', kind: 'money', optional: true }] },
  pipe: { label: 'شبکهٔ لوله', fields: [
    { key: 'trench_width', label: 'عرض ترانشه', kind: 'number', optional: true }, { key: 'trench_depth', label: 'عمق ترانشه', kind: 'number', optional: true },
    { key: 'excavation_price', label: 'حفاری هر مترمکعب', kind: 'money', optional: true }, { key: 'manholes', label: 'تعداد منهول', kind: 'number', optional: true },
    { key: 'manhole_price', label: 'بهای منهول', kind: 'money', optional: true }] },
  power: { label: 'شبکهٔ برق و روشنایی', fields: [
    { key: 'poles', label: 'تعداد پایه', kind: 'number' }, { key: 'pole_price', label: 'بهای پایه', kind: 'money' },
    { key: 'cable_length', label: 'طول کابل', kind: 'number', optional: true }, { key: 'cable_price', label: 'بهای هر متر کابل', kind: 'money', optional: true }] },
  building: { label: 'ساختمان', fields: [
    { key: 'area', label: 'زیربنا (مترمربع)', kind: 'number' }, { key: 'structure', label: 'نوع اسکلت', kind: 'text', optional: true },
    { key: 'price_per_m2', label: 'بهای هر مترمربع', kind: 'money' }] },
  equipment: { label: 'تجهیزات و خودرو', fields: [] },
  custom: { label: 'اقلام دلخواه', fields: [] },
};

/** ورودی «پول» در فرم‌ها به واحد نمایش کاربر است (پیش‌فرض میلیون ریال)؛ سرور ریال می‌خواهد. */
export const moneyIn = (displayValue: string): string => {
  const raw = String(displayValue).replace(/[,٬\s]/g, '').replace(/[۰-۹]/g, (d) => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d)));
  const n = Number(raw);
  return Number.isFinite(n) ? String(Math.round(displayToRial(n))) : '';
};
export const moneyOut = (rial: unknown): string => {
  if (rial === undefined || rial === null || rial === '') return '';
  const v = rialToDisplay(toNum(rial as string));
  return String(Math.round(v * 1e6) / 1e6);   // بدون دم‌های ممیز شناور (۰٫۱+۰٫۲)
};

/** پارامترهای محرک ← مقدار فرم (پول به میلیون) و برعکس */
export function paramsToForm(method: string, params: Record<string, any>): Record<string, any> {
  const spec = METHODS[method];
  if (!spec) return { ...params };
  const out: Record<string, any> = { ...params };
  for (const f of spec.fields) if (f.kind === 'money' && params[f.key] !== undefined) out[f.key] = moneyOut(params[f.key]);
  for (const l of spec.lists ?? []) {
    out[l.key] = (params[l.key] ?? []).map((row: any) => {
      const r = { ...row };
      for (const f of l.item) if (f.kind === 'money' && row[f.key] !== undefined) r[f.key] = moneyOut(row[f.key]);
      return r;
    });
  }
  if (method === 'permits' && Array.isArray(params.history_counts)) out.history_counts = params.history_counts.join(',');
  return out;
}
export function formToParams(method: string, form: Record<string, any>): Record<string, any> {
  const spec = METHODS[method];
  const out: Record<string, any> = {};
  const conv = (f: DField, v: any) => {
    if (v === undefined || v === null || v === '') return undefined;
    return f.kind === 'money' ? moneyIn(v) : String(v);
  };
  for (const f of spec?.fields ?? []) { const v = conv(f, form[f.key]); if (v !== undefined) out[f.key] = v; }
  for (const l of spec?.lists ?? []) {
    out[l.key] = (form[l.key] ?? []).map((row: any) => {
      const r: Record<string, any> = {};
      for (const f of l.item) { const v = conv(f, row[f.key]); if (v !== undefined) r[f.key] = v; }
      return r;
    });
  }
  if (method === 'permits' && typeof form.history_counts === 'string') {
    out.history_counts = form.history_counts.split(/[,،\s]+/).filter(Boolean);
  }
  return out;
}

export function sectionOf(code: string): string { return code.split('.')[0]; }
export function chapterOf(code: string): string { return code.split('.').slice(0, 2).join('.'); }
