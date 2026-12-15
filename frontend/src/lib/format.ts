/* قالب‌بندی عدد/پول/تاریخ — تنها منبع مجاز برای نمایش عدد در کل برنامه.
   دلیل تمرکز: نسخهٔ قبل جاهایی toLocaleString مستقیم صدا زده می‌شد و
   خروجی بین صفحه‌ها فرق داشت (جایی ارقام فارسی، جایی لاتین). */

export const FA_DIGITS = ['۰', '۱', '۲', '۳', '۴', '۵', '۶', '۷', '۸', '۹'];

/* زبان نمایش — I18nProvider پیش از هر رندر تنظیمش می‌کند؛ پیش‌فرضِ همهٔ تابع‌های این فایل همین است،
   پس هر صفحه‌ای که lang را صریح نفرستاده هم در انگلیسی رقم لاتین و قالب انگلیسی می‌گیرد. */
let FMT_LANG: 'fa' | 'en' = 'fa';
export function setFormatLang(l: 'fa' | 'en') { FMT_LANG = l; }
export const formatLang = () => FMT_LANG;

/** ارقام لاتین → فارسی (در انگلیسی: بدون تغییر، و ارقام فارسیِ رشته لاتین می‌شوند).
    روی رشتهٔ آمادهٔ نمایش اعمال می‌شود، نه روی داده. */
export function toFaDigits(s: string | number): string {
  if (FMT_LANG === 'en') return toEnDigits(String(s)).replace(/٫/g, '.').replace(/٬/g, ',').replace(/٪/g, '%');
  return String(s).replace(/\d/g, (d) => FA_DIGITS[+d]);
}
/** ارقام فارسی/عربی → لاتین. برای پارس کردن ورودی کاربر. */
export function toEnDigits(s: string): string {
  return String(s)
    .replace(/[۰-۹]/g, (d) => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d)))
    .replace(/[٠-٩]/g, (d) => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)));
}

/** عدد صحیح با جداکنندهٔ هزارگان بر اساس زبان جاری. */
export function fmt(n: number | null | undefined, lang: 'fa' | 'en' = FMT_LANG): string {
  // isFinite(null) در جاوااسکریپت true است (null→0)؛ بدون این بررسی مقدارِ «تعریف‌نشده» صفر نمایش داده می‌شد
  if (n == null || !isFinite(n)) return '—';
  return new Intl.NumberFormat(lang === 'fa' ? 'fa-IR' : 'en-US').format(Math.round(n));
}
export function fmtDec(n: number | null | undefined, maxDigits = 2, lang: 'fa' | 'en' = FMT_LANG): string {
  if (n == null || !isFinite(n)) return '—';
  return new Intl.NumberFormat(lang === 'fa' ? 'fa-IR' : 'en-US', {
    minimumFractionDigits: 0, maximumFractionDigits: maxDigits,
  }).format(n);
}
/** درصد برای IRR / سربه‌سر و مانند آن: «۲۳٫۴٪» یا «—» وقتی شاخص تعریف نمی‌شود (null). */
export function fmtPct(n: number | null | undefined, maxDigits = 1, lang: 'fa' | 'en' = FMT_LANG): string {
  if (n == null || !isFinite(n)) return '—';
  return toFaDigits(`${fmtDec(n, maxDigits, lang)}٪`);
}
/** خلاصهٔ عدد بزرگ برای محور نمودار: ۱۲.۵ م / ۳.۲ میلیارد */
export function fmtShort(v: number, lang: 'fa' | 'en' = FMT_LANG): string {
  const abs = Math.abs(v);
  const u = lang === 'fa'
    ? [[1e9, ' میلیارد'], [1e6, ' م'], [1e3, ' هزار']] as const
    : [[1e9, 'B'], [1e6, 'M'], [1e3, 'K']] as const;
  for (const [d, s] of u) if (abs >= d) return fmtDec(v / d, 1, lang) + s;
  return fmt(v, lang);
}

/** واحد پایهٔ داخلی هر مبلغ «ریال خام» است؛ نمایش تبدیل می‌شود. */
export const MILLION = 1_000_000;
export function rial(millionRial: number, lang: 'fa' | 'en' = FMT_LANG): string {
  // واحد کامل نوشته می‌شود؛ «م.ر» برای کسی که اولین بار فاکتور را
  // می‌بیند معنا ندارد.
  return `${fmt(millionRial, lang)} ${lang === 'fa' ? 'میلیون ریال' : 'M IRR'}`;
}
export function pct(n: number, lang: 'fa' | 'en' = FMT_LANG): string {
  return `${fmtDec(n, 1, lang)}${lang === 'fa' ? '٪' : '%'}`;
}

/* ── تاریخ ─────────────────────────────────────────────────
   قبلاً تاریخ شمسی نیمه‌دستی ساخته می‌شد و در مرزِ ماه یک روز خطا
   داشت. حالا از تقویم رسمی خودِ مرورگر استفاده می‌شود. */
const JALALI = 'fa-IR-u-ca-persian';

export function toJalali(iso: string | Date, opts: Intl.DateTimeFormatOptions = {}): string {
  const d = iso instanceof Date ? iso : new Date(iso);
  if (isNaN(d.getTime())) return '—';
  // در انگلیسی: همان تقویم شمسی با رقم لاتین و نام ماه لاتین (Farvardin…) — سال مالی بودجه شمسی است
  if (FMT_LANG === 'en') {
    const o: Intl.DateTimeFormatOptions = { year: 'numeric', month: '2-digit', day: '2-digit', ...opts };
    const parts = new Intl.DateTimeFormat('en-US-u-ca-persian-nu-latn', o).formatToParts(d);
    const get = (t: string) => parts.find((p) => p.type === t)?.value ?? '';
    const y = get('year'), m = get('month'), dd = get('day'), hh = get('hour'), mm = get('minute');
    const longMonth = o.month === 'long' || o.month === 'short';
    let date = longMonth ? [dd, m, y].filter(Boolean).join(' ') : [y, m, dd].filter(Boolean).join('/');
    if (hh) date += ` ${hh}:${mm}`;
    return date;
  }
  return new Intl.DateTimeFormat(JALALI, { year: 'numeric', month: '2-digit', day: '2-digit', ...opts }).format(d);
}
export function toJalaliLong(iso: string | Date): string {
  return toJalali(iso, { year: 'numeric', month: 'long', day: 'numeric' });
}
export function fmtDate(iso: string | Date, lang: 'fa' | 'en' = FMT_LANG): string {
  if (lang === 'en') {
    const d = iso instanceof Date ? iso : new Date(iso);
    return isNaN(d.getTime()) ? '—' : new Intl.DateTimeFormat('en-GB', { year: 'numeric', month: 'short', day: '2-digit' }).format(d);
  }
  return toJalali(iso);
}
export function fmtDateTime(iso: string | Date, lang: 'fa' | 'en' = FMT_LANG): string {
  const d = iso instanceof Date ? iso : new Date(iso);
  if (isNaN(d.getTime())) return '—';
  const t = new Intl.DateTimeFormat(lang === 'fa' ? JALALI : 'en-GB', { hour: '2-digit', minute: '2-digit' }).format(d);
  return `${fmtDate(d, lang)} ${t}`;
}
/** «۳ روز پیش» — برای فید فعالیت و نوتیفیکیشن */
export function fromNow(iso: string | Date, lang: 'fa' | 'en' = FMT_LANG, now = new Date()): string {
  const d = iso instanceof Date ? iso : new Date(iso);
  if (isNaN(d.getTime())) return '—';
  const s = (d.getTime() - now.getTime()) / 1000;
  const rtf = new Intl.RelativeTimeFormat(lang === 'fa' ? 'fa' : 'en', { numeric: 'auto' });
  const units: [Intl.RelativeTimeFormatUnit, number][] = [
    ['year', 31536000], ['month', 2592000], ['day', 86400], ['hour', 3600], ['minute', 60],
  ];
  for (const [unit, secs] of units) if (Math.abs(s) >= secs) return rtf.format(Math.round(s / secs), unit);
  return rtf.format(Math.round(s), 'second');
}
export function daysUntil(iso: string, today = new Date()): number {
  const d = new Date(`${iso.slice(0, 10)}T00:00:00Z`);
  const t = new Date(`${today.toISOString().slice(0, 10)}T00:00:00Z`);
  return Math.ceil((d.getTime() - t.getTime()) / 86400000);
}

/** پارس ورودی کاربر: «۱٬۲۳۴٫۵» → 1234.5 */
export function parseNum(v: string | number | null | undefined): number {
  if (typeof v === 'number') return isFinite(v) ? v : 0;
  if (v == null) return 0;
  const s = toEnDigits(String(v)).replace(/[,٬\s]/g, '').replace(/٫/g, '.');
  const n = parseFloat(s);
  return isFinite(n) ? n : 0;
}
/** درج جداکنندهٔ هزارگان همزمان با تایپ، بدون از دست رفتن اعشار ناتمام */
export function groupWhileTyping(raw: string): string {
  const s = toEnDigits(raw).replace(/[^\d.]/g, '');
  const [int, ...rest] = s.split('.');
  const grouped = int.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return rest.length ? `${grouped}.${rest.join('')}` : grouped;
}
export function initials(name: string): string {
  const parts = String(name || '').trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return '؟';
  return parts.length === 1 ? parts[0].slice(0, 2) : parts[0][0] + parts[1][0];
}
/** رنگ ثابت‌به‌ازای‌نام برای آواتار — همان کاربر همیشه همان رنگ */
export function avatarColor(seed: string | null | undefined): string {
  /* ورودیِ خالی نباید کل صفحه را بیندازد (تب «ناظران» دقیقاً همین‌طور افتاد). */
  const str = String(seed ?? '');
  let h = 0;
  for (let i = 0; i < str.length; i++) h = (h * 31 + str.charCodeAt(i)) % 360;
  return `hsl(${h} 62% 46%)`;
}
export function bytes(n: number, lang: 'fa' | 'en' = FMT_LANG): string {
  const u = ['B', 'KB', 'MB', 'GB'];
  let i = 0; let v = n;
  while (v >= 1024 && i < u.length - 1) { v /= 1024; i++; }
  return `${fmtDec(v, 1, lang)} ${u[i]}`;
}

/** ورودی عددیِ *در حال تایپ* را نگه می‌دارد، بدون اینکه اعشار ناتمام را بخورد.

    چرا لازم شد: فیلدهای عددی ویزارد مقدار را با parseNum ذخیره می‌کردند
    که همیشه number برمی‌گرداند. تایپ «۱۲.» یعنی parseFloat("12.") = 12،
    پس نقطه‌ای که کاربر تازه زده بود بلافاصله پاک می‌شد و هرگز نمی‌شد
    عدد اعشاری وارد کرد. حالا رشته ذخیره می‌شود و موتور مالی — که خودش
    number | string می‌پذیرد و parseFloat می‌زند — سر جایش تبدیل می‌کند.

    خروجی همیشه یا رشتهٔ خالی است یا یک عدد *در حال شکل‌گیری* معتبر:
    «-»، «۱۲»، «۱۲.»، «۱۲.۵» — ولی نه «۱۲..۵» یا «۱۲a». */
export function sanitizeNumInput(raw: string): string {
  // ارقام فارسی/عربی → لاتین، ممیز فارسی → نقطه، جداکنندهٔ هزارگان حذف
  let s = toEnDigits(String(raw ?? '')).replace(/٫/g, '.').replace(/[,٬\s]/g, '');
  // فقط رقم، نقطه، و منفیِ ابتدایی
  s = s.replace(/[^\d.-]/g, '');
  const neg = s.startsWith('-');
  s = s.replace(/-/g, '');
  // فقط اولین نقطه می‌ماند؛ بقیه حذف می‌شوند
  const i = s.indexOf('.');
  if (i !== -1) s = s.slice(0, i + 1) + s.slice(i + 1).replace(/\./g, '');
  return (neg ? '-' : '') + s;
}

/** جداکنندهٔ هزارگان روی ورودیِ در حال تایپ، با حفظ اعشار ناتمام */
export function groupNumInput(raw: string): string {
  const s = sanitizeNumInput(raw);
  if (!s || s === '-' || s === '.') return s;
  const neg = s.startsWith('-');
  const body = neg ? s.slice(1) : s;
  const [int, frac] = body.split('.');
  const grouped = int.replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  const out = frac !== undefined ? `${grouped}.${frac}` : grouped;
  return (neg ? '-' : '') + out;
}

/* ── تقویم شمسی: اجزای عددی، نه فقط رشتهٔ نمایشی ────────────
   toJalali برای *نمایش* است. انتخابگر تاریخ به خودِ اعداد نیاز دارد.
   عمداً از Intl استفاده می‌شود نه ریاضیِ دستی: نسخهٔ قبلیِ این پروژه
   تبدیل نیمه‌دستی داشت و در مرز ماه یک روز خطا می‌داد. */

const JALALI_PARTS = new Intl.DateTimeFormat('en-u-ca-persian-nu-latn', {
  year: 'numeric', month: 'numeric', day: 'numeric', timeZone: 'UTC',
});

export interface JDate { jy: number; jm: number; jd: number }

/** تاریخ میلادی → اجزای شمسی */
export function toJalaliParts(d: Date): JDate {
  const p = Object.fromEntries(
    JALALI_PARTS.formatToParts(d).map((x) => [x.type, x.value]),
  ) as Record<string, string>;
  return { jy: Number(p.year), jm: Number(p.month), jd: Number(p.day) };
}

/** اجزای شمسی → تاریخ میلادی (UTC).

    روش: از یک تخمین شروع کن و با مقایسهٔ نتیجه اصلاح کن. چون خودِ
    Intl مرجع تبدیل است، این حلقه همیشه به جواب دقیق می‌رسد و هیچ
    جدول کبیسه‌ای لازم نیست. */
export function fromJalaliParts({ jy, jm, jd }: JDate): Date {
  // ۱ فروردین ۱ شمسی ≈ ۲۲ مارس ۶۲۲ میلادی
  const approxDays = (jy - 1) * 365.2422 + (jm - 1) * 30.44 + (jd - 1);
  const guess = new Date(Date.UTC(622, 2, 22) + approxDays * 86400000);

  let cur = new Date(Date.UTC(guess.getUTCFullYear(), guess.getUTCMonth(), guess.getUTCDate()));

  /* دو مرحله: یک پرشِ درشت برای نزدیک شدن، بعد قدم‌های یک‌روزه تا
     رسیدن دقیق. فقط پرش درشت کافی نیست — چون ماه‌های شمسی ۲۹ تا ۳۱
     روزند، تخمینِ «۳۰ روز در ماه» روی مرز ماه یک روز خطا می‌داد و
     ۲۳ روز از ۱۴۶۱ روزِ آزمون‌شده غلط برمی‌گشت. */
  const rank = (d: JDate) => d.jy * 10000 + d.jm * 100 + d.jd;
  const target = rank({ jy, jm, jd });

  for (let i = 0; i < 6; i++) {
    const got = toJalaliParts(cur);
    if (rank(got) === target) return cur;
    const coarse = (jy - got.jy) * 365 + (jm - got.jm) * 30 + (jd - got.jd);
    if (Math.abs(coarse) <= 2) break;
    cur = new Date(cur.getTime() + coarse * 86400000);
  }

  // تنظیم نهایی، روز به روز — حداکثر چند قدم لازم است
  for (let i = 0; i < 400; i++) {
    const got = toJalaliParts(cur);
    if (rank(got) === target) return cur;
    cur = new Date(cur.getTime() + (rank(got) < target ? 86400000 : -86400000));
  }
  return cur;
}

/** تعداد روزهای یک ماه شمسی */
export function jalaliMonthLength(jy: number, jm: number): number {
  // از روز ۲۹ شروع کن و جلو برو تا ماه عوض شود
  for (let d = 29; d <= 31; d++) {
    const probe = fromJalaliParts({ jy, jm, jd: d });
    const back = toJalaliParts(probe);
    if (back.jm !== jm || back.jd !== d) return d - 1;
  }
  return 31;
}

export const JALALI_MONTHS = [
  'فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور',
  'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند',
];

/** «شنبه» تا «جمعه» — هفتهٔ ایرانی از شنبه شروع می‌شود */
export const JALALI_WEEKDAYS = ['ش', 'ی', 'د', 'س', 'چ', 'پ', 'ج'];
export const GREGORIAN_WEEKDAYS = ['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa'];

/** ستون هفته برای روز اول ماه — شنبه = ۰ */
export function jalaliFirstWeekday(jy: number, jm: number): number {
  const d = fromJalaliParts({ jy, jm, jd: 1 });
  return (d.getUTCDay() + 1) % 7; // یکشنبه=۰ → شنبه=۰
}

/** ISO «YYYY-MM-DD» از یک Date، بدون اثر منطقهٔ زمانی */
export function toIsoDate(d: Date): string {
  return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, '0')}-${String(d.getUTCDate()).padStart(2, '0')}`;
}

/** «YYYY-MM-DD» → Date در UTC؛ ورودی نامعتبر → null */
export function fromIsoDate(s: string): Date | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s ?? '').trim());
  if (!m) return null;
  const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
  return isNaN(d.getTime()) ? null : d;
}

/* ── واحد پول ────────────────────────────────────────────
   «م.ر» مخفف «میلیون ریال» بود. مالک پروژه خواست واحد کامل نوشته شود —
   مخفف برای کسی که اولین بار فاکتور را می‌بیند معنا ندارد. */
export const MONEY_UNIT = 'میلیون ریال';
export const MONEY_UNIT_EN = 'M IRR';

/** برچسب واحد بر اساس زبان */
export const moneyUnit = (lang: 'fa' | 'en' = FMT_LANG): string =>
  (lang === 'en' ? MONEY_UNIT_EN : MONEY_UNIT);
