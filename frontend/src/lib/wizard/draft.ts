/* پیش‌نویس ویزارد — دسترسی مسیر-محور به یک شیء تودرتو.
   کلیدها دقیقاً همان کلیدهای اکسل‌اند («general.title»، «costs.direct[]»)
   پس import/export بدون هیچ نگاشت دستی کار می‌کند (تصمیم ۳.۲). */
import { WIZ_STEPS, type WizBlock, type WizField, type WizTable } from '@/lib/generated/wizard-schema';

export type Draft = Record<string, any>;

export function getPath(obj: Draft, path: string): any {
  return path.split('.').reduce<any>((o, k) => (o == null ? undefined : o[k]), obj);
}

export function setPath(obj: Draft, path: string, value: any): Draft {
  const keys = path.split('.');
  const out = { ...obj };
  let cur: any = out;
  for (let i = 0; i < keys.length - 1; i++) {
    const k = keys[i];
    cur[k] = Array.isArray(cur[k]) ? [...cur[k]] : { ...(cur[k] ?? {}) };
    cur = cur[k];
  }
  cur[keys[keys.length - 1]] = value;
  return out;
}

/* ── دسترسی به سلولِ یک ردیف ──────────────────────────────
   کلید ستون در اسکیما «نامِ خالی» است (مثل name)، ولی بعضی ستون‌ها
   اندیس‌دارند: yearlyQty[0] … yearlyQty[4]. این‌ها باید در آرایهٔ
   yearlyQty بنشینند نه در کلیدی به نام «yearlyQty[0]» — وگرنه موتور
   مالی که it.yearlyQty[i] را می‌خواند هیچ‌وقت مقدار کاربر را نمی‌بیند. */
const INDEXED = /^(.+)\[(\d+)\]$/;

export function readCell(row: Record<string, any>, colKey: string): any {
  const m = INDEXED.exec(colKey);
  if (!m) return row[colKey];
  const arr = row[m[1]];
  return Array.isArray(arr) ? arr[+m[2]] : undefined;
}

export function writeCell(row: Record<string, any>, colKey: string, value: any): Record<string, any> {
  const m = INDEXED.exec(colKey);
  if (!m) return { ...row, [colKey]: value };
  const [, base, idx] = m;
  const arr = Array.isArray(row[base]) ? [...row[base]] : [];
  while (arr.length <= +idx) arr.push('');
  arr[+idx] = value;
  return { ...row, [base]: arr };
}

/** ردیف خالی یک جدول را از روی ستون‌های همان جدول می‌سازد — بدون الگوی دستی */
export function blankRow(table: WizTable): Record<string, any> {
  let row: Record<string, any> = {};
  for (const c of table.cols) {
    const blank = c.type === 'bool' ? false : c.opts?.length ? c.opts[0] : '';
    row = writeCell(row, c.key, blank);
  }
  return row;
}

/** کلیدِ سلولِ کاربرگ — دقیقاً همان چیزی که build_xlsx.py می‌نویسد */
export const workbookColKey = (tablePath: string, colKey: string) => `${tablePath}[].${colKey}`;

/** «costs.direct[].name» → { path: 'costs.direct', field: 'name' } */
export function splitColKey(colKey: string): { path: string; field: string } {
  const i = colKey.indexOf('[]');
  if (i === -1) { const p = colKey.split('.'); return { path: p.slice(0, -1).join('.'), field: p[p.length - 1] }; }
  return { path: colKey.slice(0, i), field: colKey.slice(i + 3) };
}

export function emptyDraft(): Draft {
  const d: Draft = { createdAtISO: new Date().toISOString(), currencyUnit: 'millionRial' };
  for (const step of WIZ_STEPS) {
    for (const b of step.blocks) {
      if (b.kind === 'field') setPathMut(d, b.key, b.type === 'bool' ? false : '');
      if (b.kind === 'table') setPathMut(d, b.path, []);
    }
  }
  // پیش‌فرض‌های مالی که موتور بدون‌شان عدد بی‌معنی می‌دهد
  d.assumptions = { ...(d.assumptions ?? {}), inflation: 0.25, discount: 0.3, utilization: [0.3, 0.5, 0.7, 1, 1], projectLifeYears: 5, taxRate: 0.25 };
  d.finance = { ...(d.finance ?? {}), contingencyRate: 0.05, fixedCapitalItems: d.finance?.fixedCapitalItems ?? {} };
  d.costs = { ...(d.costs ?? {}), insuranceRate: 0.23, bonusMonths: 2, maintenanceRate: 0.04, depreciationRate: 0.1 };
  return d;
}

function setPathMut(obj: Draft, path: string, value: any) {
  const keys = path.split('.');
  let cur: any = obj;
  for (let i = 0; i < keys.length - 1; i++) cur = (cur[keys[i]] ??= {});
  if (cur[keys[keys.length - 1]] === undefined) cur[keys[keys.length - 1]] = value;
}

/** درصد تکمیل هر مرحله — مبنای نوار پیشرفت و «کجا مانده‌ام» */
export function stepProgress(draft: Draft, stepKey: string): { filled: number; total: number; pct: number } {
  const step = WIZ_STEPS.find((s) => s.key === stepKey);
  if (!step) return { filled: 0, total: 0, pct: 0 };
  let filled = 0, total = 0;
  for (const b of step.blocks) {
    if (b.kind === 'field') {
      total++;
      const v = getPath(draft, b.key);
      if (v !== '' && v !== null && v !== undefined && v !== false) filled++;
    } else if (b.kind === 'table') {
      total++;
      const rows = getPath(draft, b.path);
      if (Array.isArray(rows) && rows.some((r) => Object.values(r).some((x) => x !== '' && x != null))) filled++;
    }
  }
  return { filled, total, pct: total ? Math.round((filled / total) * 100) : 100 };
}

export function overallProgress(draft: Draft): number {
  const stats = WIZ_STEPS.filter((s) => s.blocks.length).map((s) => stepProgress(draft, s.key));
  const total = stats.reduce((a, s) => a + s.total, 0);
  const filled = stats.reduce((a, s) => a + s.filled, 0);
  return total ? Math.round((filled / total) * 100) : 0;
}

export const isFieldBlock = (b: WizBlock): b is WizField => b.kind === 'field';
export const isTableBlock = (b: WizBlock): b is WizTable => b.kind === 'table';
