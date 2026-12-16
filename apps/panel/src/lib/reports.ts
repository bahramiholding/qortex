/* گزارش‌گیری — فراداده، قاعدهٔ دامنه، و موتور محلی.

   ══ سه چیز اینجاست و باید از هم تفکیک شوند ══

   ۱) **فراداده** (`REPORT_SUBJECTS`): کلید و برچسب موضوع‌ها. قرینهٔ
      `backend/app/services/reporting_service.py` است و `tests/reports.test.mjs`
      همان فایل پایتون را می‌خواند و کلید و «فقط‌پلتفرمی بودن» را
      مقایسه می‌کند. اگر یکی عوض شود و دیگری نه، تست قرمز می‌شود.

   ۲) **قاعدهٔ دامنه** (`scopeFor`): از نقش می‌آید، نه از انتخاب کاربر.
      این همان تصمیمی است که سرور هم می‌گیرد. اینجا فقط برای این است
      که رابط چیزی را پیشنهاد ندهد که سرور ردش می‌کند — **لایهٔ امنیتی
      سرور است، نه این**.

   ۳) **موتور محلی** (`runLocalReport`): فقط برای حالت `mock` — وقتی
      بک‌اند بالا نیست و صفحه روی دادهٔ `seed` کار می‌کند. روی دادهٔ
      واقعی هرگز اجرا نمی‌شود؛ آنجا سرور جمع می‌زند و مرتب می‌کند.
      عمداً ساده نگه داشته شده تا وسوسهٔ «موتور چهارم» پیش نیاید. */

import type { Role } from '@/lib/generated/features';

export type ColumnKind = 'text' | 'number' | 'money' | 'percent' | 'date' | 'bool';

export interface ReportColumn {
  key: string;
  label: string;
  kind: ColumnKind;
  groupable: boolean;
  measure: boolean;
}

export interface ReportSubject {
  key: string;
  label: string;
  icon: string;
  dateKey: string;
  defaultSort: string;
  defaultGroup: string;
  platformOnly: boolean;
  columns: ReportColumn[];
}

export interface ReportSpec {
  subject: string;
  dateFrom: string;
  dateTo: string;
  groupBy: string;
  sort: string;
  sortDir: 'asc' | 'desc';
  page: number;
  pageSize: number;
  filters: Record<string, string>;
}

export interface ReportGroup { label: string; count: number; measures: Record<string, number> }

export interface ReportResult {
  subject: string;
  subjectLabel: string;
  columns: { key: string; label: string; kind: ColumnKind; measure: boolean }[];
  rows: Record<string, unknown>[];
  total: number;
  page: number;
  pageSize: number;
  groupBy: string;
  groups: ReportGroup[];
  summary: Record<string, { sum: number; avg: number }>;
  sort: string;
  sortDir: 'asc' | 'desc';
  scope: { level: 'platform' | 'org'; orgId: string | null };
  generatedAt: string;
}

export type ScopeLevel = 'platform' | 'org';
export interface ReportScope { level: ScopeLevel; orgId: string | null }

/** نقش‌هایی که سرور برای گزارش‌گیری می‌پذیرد. */
export const REPORT_ROLES: readonly Role[] = ['super_admin', 'org_admin', 'project_manager'];

/** دامنه فقط از نقش. هیچ ورودی کاربری اینجا راه ندارد — همان قاعدهٔ سرور. */
export function scopeFor(role: Role, orgId: string | null): ReportScope {
  if (role === 'super_admin') return { level: 'platform', orgId: null };
  return { level: 'org', orgId };
}

export const SCHEDULES = ['off', 'daily', 'weekly', 'monthly'] as const;
export type Schedule = (typeof SCHEDULES)[number];
export const SCHEDULE_LABEL: Record<Schedule, string> = {
  off: 'بدون زمان‌بندی', daily: 'روزانه', weekly: 'هفتگی', monthly: 'ماهانه',
};

/* ── فراداده — قرینهٔ سرور ─────────────────────────── */

const col = (key: string, label: string, kind: ColumnKind = 'text',
  o: { groupable?: boolean; measure?: boolean } = {}): ReportColumn =>
  ({ key, label, kind, groupable: o.groupable ?? false, measure: o.measure ?? false });

export const REPORT_SUBJECTS: ReportSubject[] = [
  {
    key: 'users', label: 'کاربران', icon: 'users', dateKey: 'created_at',
    defaultSort: 'created_at', defaultGroup: 'role', platformOnly: false,
    columns: [
      col('name', 'نام و نام خانوادگی'),
      col('email', 'ایمیل'),
      col('role', 'نقش', 'text', { groupable: true }),
      col('org', 'سازمان', 'text', { groupable: true }),
      col('is_active', 'فعال', 'bool', { groupable: true }),
      col('verified', 'ایمیل تأییدشده', 'bool', { groupable: true }),
      col('last_login', 'آخرین ورود', 'date'),
      col('created_at', 'تاریخ عضویت', 'date'),
    ],
  },
  {
    key: 'orgs', label: 'سازمان‌ها', icon: 'building', dateKey: 'created_at',
    defaultSort: 'created_at', defaultGroup: 'license_type', platformOnly: true,
    columns: [
      col('name', 'نام سازمان'),
      col('slug', 'شناسهٔ یکتا'),
      col('license_type', 'نوع لایسنس', 'text', { groupable: true }),
      col('is_active', 'فعال', 'bool', { groupable: true }),
      col('members', 'تعداد عضو', 'number', { measure: true }),
      col('proposals', 'تعداد طرح', 'number', { measure: true }),
      col('license_expires', 'انقضای لایسنس', 'date'),
      col('created_at', 'تاریخ ثبت', 'date'),
    ],
  },
  {
    key: 'proposals', label: 'طرح‌ها', icon: 'file', dateKey: 'created_at',
    defaultSort: 'created_at', defaultGroup: 'status', platformOnly: false,
    columns: [
      col('title', 'عنوان طرح'),
      col('code', 'کد طرح'),
      col('status', 'وضعیت', 'text', { groupable: true }),
      col('priority', 'اولویت', 'text', { groupable: true }),
      col('company', 'شرکت مجری'),
      col('industry', 'صنعت', 'text', { groupable: true }),
      col('province', 'استان', 'text', { groupable: true }),
      col('org', 'سازمان', 'text', { groupable: true }),
      col('creator', 'ثبت‌کننده', 'text', { groupable: true }),
      col('npv', 'NPV', 'money', { measure: true }),
      col('irr', 'IRR', 'percent', { measure: true }),
      col('payback', 'دورهٔ بازگشت (سال)', 'number', { measure: true }),
      col('investment', 'سرمایه‌گذاری کل', 'money', { measure: true }),
      col('created_at', 'تاریخ ثبت', 'date'),
      col('updated_at', 'آخرین تغییر', 'date'),
    ],
  },
  {
    key: 'purchases', label: 'خریدها و درخواست‌ها', icon: 'card', dateKey: 'created_at',
    defaultSort: 'created_at', defaultGroup: 'status', platformOnly: false,
    columns: [
      col('org', 'سازمان', 'text', { groupable: true }),
      col('plan', 'پلن', 'text', { groupable: true }),
      col('request_type', 'نوع درخواست', 'text', { groupable: true }),
      col('status', 'وضعیت', 'text', { groupable: true }),
      col('requester', 'درخواست‌دهنده', 'text', { groupable: true }),
      col('list_price', 'مبلغ پلن', 'money', { measure: true }),
      col('paid', 'پرداخت‌شده', 'money', { measure: true }),
      col('created_at', 'تاریخ درخواست', 'date'),
      col('decided_at', 'تاریخ تصمیم', 'date'),
    ],
  },
  {
    key: 'licenses', label: 'لایسنس‌ها', icon: 'key', dateKey: 'created_at',
    defaultSort: 'created_at', defaultGroup: 'status', platformOnly: false,
    columns: [
      col('license_number', 'شمارهٔ لایسنس'),
      col('org', 'سازمان', 'text', { groupable: true }),
      col('plan', 'پلن', 'text', { groupable: true }),
      col('status', 'وضعیت', 'text', { groupable: true }),
      col('source', 'منشأ', 'text', { groupable: true }),
      col('price_paid', 'مبلغ پرداختی', 'money', { measure: true }),
      col('max_proposals', 'سقف طرح', 'number', { measure: true }),
      col('proposals_used', 'طرح مصرف‌شده', 'number', { measure: true }),
      col('starts_at', 'شروع', 'date'),
      col('expires_at', 'انقضا', 'date'),
      col('created_at', 'تاریخ صدور', 'date'),
    ],
  },
  {
    key: 'audit_logs', label: 'لاگ‌ها و اخطارها', icon: 'shield', dateKey: 'created_at',
    defaultSort: 'created_at', defaultGroup: 'severity', platformOnly: true,
    columns: [
      col('action', 'رخداد', 'text', { groupable: true }),
      col('severity', 'شدت', 'text', { groupable: true }),
      col('success', 'موفق', 'bool', { groupable: true }),
      col('user_email', 'کاربر', 'text', { groupable: true }),
      col('org', 'سازمان', 'text', { groupable: true }),
      col('resource_type', 'نوع منبع', 'text', { groupable: true }),
      col('ip_address', 'نشانی IP'),
      col('created_at', 'زمان', 'date'),
    ],
  },
];

/* ── موضوع‌های بودجه (v1.4.0) — قرینهٔ services/budget/budget_svc/services/report_service.py ──
   این‌ها در پایگاه دادهٔ سرویس بودجه‌اند؛ report-service موضوع budget_* را به آن سرویس می‌فرستد. */
export const BUDGET_SUBJECT_PREFIX = 'budget_';
export const isBudgetSubject = (key: string) => key.startsWith(BUDGET_SUBJECT_PREFIX);
const g = { groupable: true };
const m = { measure: true };
const bsub = (key: string, label: string, icon: string, dateKey: string, defaultSort: string, defaultGroup: string,
  columns: ReportColumn[]): ReportSubject => ({ key, label, icon, dateKey, defaultSort, defaultGroup, platformOnly: false, columns });
export const BUDGET_REPORT_SUBJECTS: ReportSubject[] = [
  bsub('budget_budgets', 'بودجه — لایحه‌ها و نسخه‌ها', 'wallet', 'created_at', 'fiscal_year', 'status', [
    col('title', 'عنوان'), col('fiscal_year', 'سال مالی', 'text', g), col('version_no', 'نسخه', 'number'),
    col('status', 'وضعیت', 'text', g), col('pipeline', 'خط نظارت', 'text', g), col('lines', 'تعداد ردیف', 'number', m),
    col('total_sources', 'جمع منابع', 'money', m), col('total_uses', 'جمع مصارف', 'money', m), col('balance', 'تراز', 'money', m),
    col('submitted_at', 'تقدیم', 'date'), col('approved_at', 'تصویب', 'date'), col('created_at', 'ساخت', 'date')]),
  bsub('budget_lines', 'بودجه — ردیف‌ها (منابع و مصارف)', 'grid', 'created_at', 'amount_proposed', 'kind', [
    col('budget', 'بودجه', 'text', g), col('fiscal_year', 'سال مالی', 'text', g), col('status', 'وضعیت بودجه', 'text', g),
    col('chart_code', 'کد'), col('title', 'عنوان ردیف'), col('kind', 'نوع', 'text', g), col('class', 'طبقه', 'text', g),
    col('section', 'بخش', 'text', g), col('amount_proposed', 'پیشنهادی', 'money', m), col('amount_approved', 'مصوب', 'money', m),
    col('amount_current', 'مصوب جاری', 'money', m), col('created_at', 'ساخت بودجه', 'date')]),
  bsub('budget_execution', 'بودجه — عملکرد و تحقق', 'gauge', 'approved_at', 'realization', 'kind', [
    col('budget', 'بودجه', 'text', g), col('fiscal_year', 'سال مالی', 'text', g), col('chart_code', 'کد'), col('title', 'عنوان ردیف'),
    col('kind', 'نوع', 'text', g), col('amount_current', 'مصوب جاری', 'money', m), col('committed', 'تعهد', 'money', m),
    col('actual', 'عملکرد (پرداخت/وصول)', 'money', m), col('realization', 'درصد تحقق', 'percent'),
    col('remaining', 'مانده', 'money', m), col('approved_at', 'تصویب', 'date')]),
  bsub('budget_changes', 'بودجه — اصلاحیه، متمم و جابه‌جایی', 'workflow', 'created_at', 'created_at', 'kind', [
    col('budget', 'بودجه', 'text', g), col('number', 'شماره', 'number'), col('kind', 'نوع', 'text', g), col('status', 'وضعیت', 'text', g),
    col('reason', 'دلیل'), col('items', 'ردیف‌ها', 'number', m), col('amount', 'مبلغ افزایش', 'money', m),
    col('created_at', 'ثبت', 'date'), col('decided_at', 'تصمیم', 'date')]),
  bsub('budget_projects', 'بودجه — پروژه‌های عمرانی', 'building', 'created_at', 'total_cost', 'budget', [
    col('budget', 'بودجه', 'text', g), col('fiscal_year', 'سال مالی', 'text', g), col('title', 'پروژه'), col('chart_code', 'ردیف'),
    col('pattern', 'الگو', 'text', g), col('duration', 'مدت (ماه)', 'number'), col('total_cost', 'برآورد کل', 'money', m),
    col('year_cost', 'سهم همین سال', 'money', m), col('progress', 'پیشرفت', 'percent'),
    col('continuing', 'تملک ادامه‌دار', 'bool', g), col('created_at', 'ثبت', 'date')]),
  bsub('budget_reviews', 'بودجه — گردش بررسی و خط نظارت', 'shield', 'at', 'at', 'action', [
    col('budget', 'بودجه', 'text', g), col('fiscal_year', 'سال مالی', 'text', g), col('action', 'اقدام', 'text', g),
    col('by', 'انجام‌دهنده', 'text', g), col('stage', 'مرحله', 'text', g), col('pipeline', 'خط نظارت', 'text', g),
    col('comment', 'نظر'), col('at', 'زمان', 'date')]),
];

export const SUBJECT_BY_KEY: Record<string, ReportSubject> =
  Object.fromEntries([...REPORT_SUBJECTS, ...BUDGET_REPORT_SUBJECTS].map((s) => [s.key, s]));

/** موضوع‌هایی که این دامنه اجازه دارد — موضوع فقط‌پلتفرمی برای سازمان بسته است. */
export function subjectsFor(scope: ReportScope, all: ReportSubject[] = REPORT_SUBJECTS): ReportSubject[] {
  return all.filter((s) => scope.level === 'platform' || !s.platformOnly);
}

export function defaultSpec(subject: ReportSubject): ReportSpec {
  return {
    subject: subject.key,
    dateFrom: '', dateTo: '',
    groupBy: subject.defaultGroup,
    sort: subject.defaultSort,
    sortDir: 'desc',
    page: 1, pageSize: 20,
    filters: {},
  };
}

/** ورودی نامعتبر بی‌صدا به مقدار امن برمی‌گردد — نه خطا، نه رسیدن به سرور. */
export function normalizeSpec(spec: ReportSpec, subject: ReportSubject): ReportSpec {
  const keys = new Set(subject.columns.map((c) => c.key));
  const groupOk = subject.columns.some((c) => c.key === spec.groupBy && c.groupable);
  return {
    ...spec,
    subject: subject.key,
    groupBy: groupOk ? spec.groupBy : '',
    sort: keys.has(spec.sort) ? spec.sort : subject.defaultSort,
    sortDir: spec.sortDir === 'asc' ? 'asc' : 'desc',
    page: Math.max(1, spec.page || 1),
    pageSize: Math.min(500, Math.max(1, spec.pageSize || 20)),
    filters: Object.fromEntries(
      Object.entries(spec.filters ?? {}).filter(([k, v]) => keys.has(k) && String(v).trim() !== ''),
    ),
  };
}

/* ── موتور محلی — فقط حالت mock ─────────────────────
   ورودی‌اش ردیف‌های *آمادهٔ* هر موضوع است (`localRows` در
   report-service آنها را از `db` می‌سازد). دامنه قبل از ورود به اینجا
   اعمال می‌شود، ولی برای اطمینان یک بار دیگر هم فیلتر می‌شود: ردیفی
   که `_orgId` دارد و با دامنه نمی‌خواند حذف می‌شود. */

export interface LocalRow extends Record<string, unknown> { _orgId?: string | null }

export function runLocalReport(
  rows: LocalRow[], rawSpec: ReportSpec, subject: ReportSubject, scope: ReportScope,
): ReportResult {
  const spec = normalizeSpec(rawSpec, subject);
  const cols = subject.columns;

  let data = rows;
  if (scope.level === 'org') data = data.filter((r) => (r._orgId ?? null) === scope.orgId);

  if (spec.dateFrom || spec.dateTo) {
    data = data.filter((r) => {
      const v = String(r[subject.dateKey] ?? '').slice(0, 10);
      if (!v) return false;
      if (spec.dateFrom && v < spec.dateFrom) return false;
      if (spec.dateTo && v > spec.dateTo) return false;
      return true;
    });
  }
  for (const [key, needle] of Object.entries(spec.filters)) {
    const low = needle.toLowerCase();
    data = data.filter((r) => String(r[key] ?? '').toLowerCase().includes(low));
  }

  const sortCol = cols.find((c) => c.key === spec.sort) ?? cols[0];
  const dir = spec.sortDir === 'asc' ? 1 : -1;
  const numeric = sortCol.kind === 'number' || sortCol.kind === 'money' || sortCol.kind === 'percent';
  data = data.slice().sort((a, b) => {
    const x = a[sortCol.key], y = b[sortCol.key];
    if (numeric) return ((Number(x) || 0) - (Number(y) || 0)) * dir;
    return String(x ?? '').localeCompare(String(y ?? ''), 'fa') * dir;
  });

  const measures = cols.filter((c) => c.measure);
  const summary: ReportResult['summary'] = {};
  for (const m of measures) {
    const sum = data.reduce((a, r) => a + (Number(r[m.key]) || 0), 0);
    summary[m.key] = { sum, avg: data.length ? sum / data.length : 0 };
  }

  const groups: ReportGroup[] = [];
  if (spec.groupBy) {
    const map = new Map<string, ReportGroup>();
    for (const r of data) {
      const label = String(r[spec.groupBy] ?? '—') || '—';
      const g = map.get(label) ?? { label, count: 0, measures: Object.fromEntries(measures.map((m) => [m.key, 0])) };
      g.count += 1;
      for (const m of measures) g.measures[m.key] += Number(r[m.key]) || 0;
      map.set(label, g);
    }
    groups.push(...[...map.values()].sort((a, b) => b.count - a.count));
  }

  const start = (spec.page - 1) * spec.pageSize;
  const page = data.slice(start, start + spec.pageSize).map((r) => {
    const out: Record<string, unknown> = {};
    for (const c of cols) out[c.key] = r[c.key] ?? null;
    return out;
  });

  return {
    subject: subject.key,
    subjectLabel: subject.label,
    columns: cols.map((c) => ({ key: c.key, label: c.label, kind: c.kind, measure: c.measure })),
    rows: page,
    total: data.length,
    page: spec.page,
    pageSize: spec.pageSize,
    groupBy: spec.groupBy,
    groups,
    summary,
    sort: spec.sort,
    sortDir: spec.sortDir,
    scope: { level: scope.level, orgId: scope.orgId },
    generatedAt: new Date().toISOString(),
  };
}

/* ── CSV — خروجی محلی وقتی سرور نیست ────────────────
   BOM لازم است وگرنه اکسل ویندوز فارسی را «ØªØ³Øª» نشان می‌دهد. */
export const CSV_BOM = '﻿';

export function toCsv(result: ReportResult): string {
  /* امنیت — «تزریق فرمول CSV»: خانه‌ای که با = + - @ (یا تب/CR) شروع شود را اکسل فرمول می‌خواند؛
     عنوان طرحی مثل ‎=HYPERLINK(…)‎ روی دستگاه گیرنده اجرا می‌شد. پیشوند ' آن را متن نگه می‌دارد.
     عدد منفیِ خالص (‎-12.5‎) دست نمی‌خورد. */
  const guard = (v: string) => (/^[=+\-@\t\r]/.test(v) && !/^-?\d+([.,]\d+)?$/.test(v) ? `'${v}` : v);
  const esc = (v: string) => `"${guard(v).replace(/"/g, '""')}"`;
  const head = result.columns.map((c) => esc(c.label)).join(',');
  const body = result.rows
    .map((r) => result.columns.map((c) => esc(cellText(r[c.key], c.kind))).join(','))
    .join('\n');
  /* کورتکس پلاس — پانوشت نام سامانه (سطر آخر؛ این فایل دوباره وارد سامانه نمی‌شود) */
  return `${CSV_BOM}${head}\n${body}\n\n${esc('کورتکس پلاس — Qortex Plus · سامانهٔ طرح تجاری و بودجهٔ سالانه')}`;
}

/** متن نمایشی یک سلول — همان قاعده‌ای که سرور در خروجی فایل دارد. */
export function cellText(value: unknown, kind: ColumnKind): string {
  if (value === null || value === undefined || value === '') return '—';
  if (kind === 'bool') return value ? 'بله' : 'خیر';
  if (kind === 'date') return String(value).slice(0, 10);
  return String(value);
}
