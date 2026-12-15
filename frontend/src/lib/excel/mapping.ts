/* نگاشت پیش‌نویس ↔ ردیف‌های کاربرگ.
   قرارداد سلول‌ها همان قرارداد qortex_schema.py است:
     فیلد ساده : [مسیر کامل، برچسب، مقدار]
     جدول      : یک ردیف هدر که سلول‌هایش مسیرهای دارای [] هستند، سپس n ردیف
   هیچ نگاشت دستی نوشته نشده — همه از اسکیما حلقه می‌خورد (تصمیم ۳.۲). */
import { WIZ_STEPS } from '@/lib/generated/wizard-schema';
import { getPath, readCell, setPath, workbookColKey, writeCell, type Draft } from '@/lib/wizard/draft';

export type Row = (string | number)[];

export function draftToWorkbookRows(draft: Draft): Row[] {
  const rows: Row[] = [];
  for (const step of WIZ_STEPS) {
    if (!step.blocks.length) continue;
    rows.push([`### ${step.sheetId ?? step.key}`, step.title, '']);
    for (const b of step.blocks) {
      if (b.kind === 'section') { rows.push(['', `— ${b.title} —`, '']); continue; }
      if (b.kind === 'note') { rows.push(['', b.text, '']); continue; }
      if (b.kind === 'field') { rows.push([b.key, b.label, normalize(getPath(draft, b.key))]); continue; }
      // جدول — کلید هدر عیناً همان چیزی است که build_xlsx.py می‌نویسد:
      // «{path}[].{col}» — هم یکتاست هم با فایل رسمی اکسل می‌خواند.
      rows.push(b.cols.map((c) => workbookColKey(b.path, c.key)));
      rows.push(b.cols.map((c) => c.label));
      const list = getPath(draft, b.path) ?? [];
      for (const r of list) rows.push(b.cols.map((c) => normalize(readCell(r, c.key))));
      rows.push(['', '', '']); // مرز جدول — بدون این، خواننده ردیف‌های جدول بعدی را ادامهٔ همین می‌خواند
    }
  }
  return rows;
}

const normalize = (v: unknown): string | number => {
  if (v === true) return 'بله';
  if (v === false) return 'خیر';
  if (v == null) return '';
  return typeof v === 'number' ? v : String(v);
};

const denormalize = (raw: string, type: string): any => {
  const s = String(raw ?? '').trim();
  if (s === '') return '';
  if (type === 'bool') return s === 'بله' || s === 'true' || s === '1';
  if (type === 'number' || type === 'percent') {
    const n = parseFloat(s.replace(/[,٬\s]/g, '').replace(/[۰-۹]/g, (d) => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d))));
    return isFinite(n) ? n : '';
  }
  return s;
};

/** خواندن ردیف‌ها روی پیش‌نویس موجود — فقط سلول‌های پرشده اعمال می‌شوند */
export function parseWorkbookRows(rows: Row[], base: Draft): Draft {
  let draft = { ...base };
  const fieldByKey = new Map<string, { type: string }>();
  const tableByHeader = new Map<string, { path: string; cols: { key: string; type: string }[] }>();

  for (const step of WIZ_STEPS) {
    for (const b of step.blocks) {
      if (b.kind === 'field') fieldByKey.set(b.key, { type: b.type });
      if (b.kind === 'table') {
        const cols = b.cols.map((c) => ({ key: c.key, type: c.type }));
        tableByHeader.set(b.cols.map((c) => workbookColKey(b.path, c.key)).join('|'), { path: b.path, cols });
      }
    }
  }

  let activeTable: { path: string; cols: { key: string; type: string }[] } | null = null;
  let collected: any[] = [];
  let justSawHeader = false;

  const flush = () => {
    if (activeTable && collected.length) draft = setPath(draft, activeTable.path, collected);
    activeTable = null; collected = [];
  };

  for (const row of rows) {
    const cells = row.map((c) => String(c ?? '').trim());
    const headerKey = cells.join('|');
    if (tableByHeader.has(headerKey)) { flush(); activeTable = tableByHeader.get(headerKey)!; justSawHeader = true; continue; }

    if (activeTable) {
      // ردیف کاملاً خالی = پایان جدول (مرزبندی)
      if (cells.every((c) => c === '')) { flush(); justSawHeader = false; continue; }
      // ردیفِ بلافاصله بعد از هدر، ردیف برچسب‌هاست نه داده
      if (justSawHeader) { justSawHeader = false; continue; }
      let obj: Record<string, any> = {};
      activeTable.cols.forEach((c, i) => { obj = writeCell(obj, c.key, denormalize(cells[i], c.type)); });
      if (JSON.stringify(Object.values(obj)).replace(/[\[\]",]/g, '') !== '') collected.push(obj);
      continue;
    }

    const [key, , value] = cells;
    const meta = fieldByKey.get(key);
    if (meta && value !== undefined && value !== '') draft = setPath(draft, key, denormalize(value, meta.type));
  }
  flush();
  return draft;
}

const LABELS = new Map<string, string>();
for (const step of WIZ_STEPS) {
  for (const b of step.blocks) {
    if (b.kind === 'table') b.cols.forEach((c) => LABELS.set(workbookColKey(b.path, c.key), c.label));
    if (b.kind === 'field') LABELS.set(b.key, b.label);
  }
}
export const labelOf = (key?: string) => (key ? LABELS.get(key) ?? '' : '');

/** آمار پوشش — در تست استفاده می‌شود تا مطمئن شویم هیچ فیلدی از قلم نیفتاده */
export function schemaStats() {
  let fields = 0, tables = 0, cols = 0;
  for (const s of WIZ_STEPS) for (const b of s.blocks) {
    if (b.kind === 'field') fields++;
    if (b.kind === 'table') { tables++; cols += b.cols.length; }
  }
  return { steps: WIZ_STEPS.length, fields, tables, cols };
}
