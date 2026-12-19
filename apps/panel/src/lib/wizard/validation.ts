/* اجرای قوانین اعتبارسنجی روی پیش‌نویس.
   قوانین از دیتابیس می‌آیند (سوپرادمین/مدیر سازمان تعریفشان می‌کند)، نه
   هاردکد — تا افزودن قانون جدید نیاز به تغییر کد نداشته باشد. */
import { WIZ_STEPS } from '@/lib/generated/wizard-schema';
import { getPath } from './draft';
import type { Draft } from './draft';

export type Severity = 'error' | 'warning' | 'info';
export interface ValidationRule {
  id: string; code: string; label: string; field: string;
  check: 'required' | 'requiredAny' | 'minWords' | 'minLength' | 'minRows' | 'sumPositive' | 'range' | 'gte' | 'lte';
  /* بازه هم به شکل [min,max] نوشته می‌شود هم {min,max} — دادهٔ موجود
     آرایه است و کدِ قبلی فقط شیء را می‌خواند، پس هر قانون range
     همیشه رد می‌شد. هر دو شکل پذیرفته می‌شوند. */
  param?: number | [number, number] | { min: number; max: number };
  severity: Severity; isActive: boolean; hint?: string; step?: number;
  /** ضریب پیش از سنجش بازه — فیلد «درصد» ویزارد کسر است (۰٫۳) ولی بازه به درصد (۵ تا ۶۰): scale=100 */
  scale?: number;
  /** فقط وقتی این فیلد این مقدار را داشته باشد قانون اجرا می‌شود */
  onlyIf?: { key: string; equals: string };
}
export interface Finding { ruleId: string; code: string; label: string; field: string; severity: Severity; hint?: string; step?: number }

/* فیلدهای نوع «درصد» ویزارد کسر ذخیره می‌شوند (اسکیما: «اعشاری — مثلاً 0.25»). قانون بازه روی آن‌ها
   به درصد نوشته می‌شود؛ پس اگر قانون scale صریح نداشت (قانون‌های ذخیره‌شده در مرورگرِ کاربرانِ قبلی)،
   ضریب ۱۰۰ از خودِ اسکیما می‌آید — نه از فهرستی دستی. */
const PERCENT_FIELDS = new Set<string>(WIZ_STEPS.flatMap((st) => st.blocks)
  .filter((b: any) => b.kind === 'field' && b.type === 'percent').map((b: any) => b.key));
const scaleOf = (r: ValidationRule) => Number(r.scale) || (PERCENT_FIELDS.has(r.field) ? 100 : 1);

const words = (s: unknown) => String(s ?? '').trim().split(/\s+/).filter(Boolean).length;

/** kpis برای قوانینی که به خروجی محاسبه نگاه می‌کنند (field با __kpi. شروع می‌شود) */
export function runValidation(draft: Draft, rules: ValidationRule[], kpis?: Record<string, number | null>): Finding[] {
  const out: Finding[] = [];
  for (const r of rules) {
    if (!r.isActive) continue;
    /* قانونی که به بخشِ پنهان اشاره می‌کند نباید اجرا شود.
       مرحلهٔ «مشخصات متقاضی» بسته به «نوع شخصیت» یکی از دو بخش را
       نشان می‌دهد. بدون این شرط، کاربرِ حقیقی برای «شماره ثبت شرکت»
       خطا می‌گرفت — فیلدی که اصلاً نمی‌دیدش. */
    if (r.onlyIf && getPath(draft, r.onlyIf.key) !== r.onlyIf.equals) continue;
    const isKpi = r.field.startsWith('__kpi.');
    const value = isKpi ? kpis?.[r.field.slice(6)] : readValue(draft, r, kpis);
    /* شاخصِ تعریف‌نشده (IRR/سربه‌سر = null) نباید با Number(null)=0 از قانون عددی رد شود؛ مثلاً
       «IRR ≥ −۵٪» برای طرحی که IRR ندارد. پیش از محاسبه (kpis نیامده) قانون KPI ارزیابی نمی‌شود. */
    const kpiMissing = isKpi && kpis !== undefined && value == null && ['gte', 'lte', 'range'].includes(r.check);
    if (kpiMissing || !passes(r, value)) {
      out.push({ ruleId: r.id, code: r.code, label: r.label, field: r.field, severity: r.severity, hint: r.hint, step: r.step });
    }
  }
  return out;
}

/** requiredAny چند مسیر را با «،» می‌گیرد؛ بقیه یک مسیر واحد */
function readValue(draft: Draft, r: ValidationRule, _kpis?: Record<string, number | null>): any {
  if (r.check !== 'requiredAny') return getPath(draft, r.field);
  return r.field.split(',').map((k) => getPath(draft, k.trim()));
}

/** جمع اعداد یک آرایه از ردیف‌ها یا یک شیء از مقدارها */
function sumOf(v: any): number {
  const num = (x: any) => (isFinite(Number(x)) ? Number(x) : 0);
  if (Array.isArray(v)) {
    return v.reduce<number>((a, row) => a + (row && typeof row === 'object'
      ? Object.values(row).reduce<number>((s, x) => s + num(x), 0)
      : num(row)), 0);
  }
  /* شیء هم باید شمرده شود: finance.fixedCapitalItems یک *شیء* از
     اقلام است نه آرایه ({land, building, …}). قانون sumPositive روی
     آن همیشه رد می‌شد چون فقط Array.isArray را می‌پذیرفت — یعنی
     ویزارد هرگز قابل ثبت نبود. */
  if (v && typeof v === 'object') {
    return Object.values(v).reduce<number>((s, x) => s + num(x), 0);
  }
  return num(v);
}

/** [min,max] یا {min,max} → {min,max}؛ هر چیز دیگری یعنی «بازه‌ای نیست» */
export function rangeOf(param: ValidationRule['param']): { min: number; max: number } | null {
  if (Array.isArray(param) && param.length >= 2) return { min: Number(param[0]), max: Number(param[1]) };
  if (param && typeof param === 'object' && 'min' in param && 'max' in param) {
    return { min: Number(param.min), max: Number(param.max) };
  }
  return null;
}

function passes(r: ValidationRule, v: any): boolean {
  switch (r.check) {
    case 'required':    return v !== '' && v != null && !(Array.isArray(v) && v.length === 0);
    case 'requiredAny': return Array.isArray(v) && v.some((x) => x !== '' && x != null);
    case 'minWords':    return words(v) >= Number(r.param ?? 0);
    case 'minLength':   return String(v ?? '').trim().length >= Number(r.param ?? 0);
    /* v8.4.2: ردیفِ null (از API یا ورود اکسل) پیش‌تر Object.values(null) را می‌شکست و صفحهٔ ویزارد از کار می‌افتاد */
    case 'minRows':     return Array.isArray(v) && v.filter((row) => row != null && Object.values(row).some((x) => x !== '' && x != null)).length >= Number(r.param ?? 0);
    case 'sumPositive': return sumOf(v) > 0;
    case 'range': {
      const p = rangeOf(r.param);
      const n = Number(v) * scaleOf(r);
      return isFinite(n) && (!p || (n >= p.min && n <= p.max));
    }
    case 'gte': return isFinite(Number(v)) && Number(v) >= Number(r.param ?? 0);
    case 'lte': return isFinite(Number(v)) && Number(v) <= Number(r.param ?? 0);
    default:    return true;
  }
}

export function summarize(findings: Finding[]) {
  return {
    errors: findings.filter((f) => f.severity === 'error'),
    warnings: findings.filter((f) => f.severity === 'warning'),
    infos: findings.filter((f) => f.severity === 'info'),
    canSubmit: findings.every((f) => f.severity !== 'error'),
  };
}
