'use client';
/* گزارش‌گیری — یک امضا، دو پیاده‌سازی. همان الگوی `ticket-service.ts`.

   حالت `api`: سرور جمع می‌زند، گروه‌بندی می‌کند و فایل می‌سازد. **دامنهٔ
   داده آنجا بسته می‌شود** و هرچه اینجا فرستاده شود آن را باز نمی‌کند —
   `apps/api/app/services/reporting_service.py › resolve_scope`.

   حالت `mock`: بک‌اند بالا نیست و صفحه روی `seed` کار می‌کند. ردیف‌ها
   همین‌جا از `db` ساخته و به موتور محلی `lib/reports.ts` داده می‌شوند.
   این مسیر فقط برای دمو و اجرای بدون سرور است.

   ⚠️ شکل snake_case سرور به کامپوننت نشت نمی‌کند: نام ستون‌ها همان
   کلیدهای فراداده‌اند و در هر دو حالت یکی‌اند. */

import { formatLang } from '@/lib/format';
import { API_BASE, DATA_MODE, api, ensureAccessToken } from './client';
import { budgetReportRows, budgetReporting } from '@/lib/budget/service';
import {
  BUDGET_REPORT_SUBJECTS, REPORT_SUBJECTS, SUBJECT_BY_KEY, isBudgetSubject, runLocalReport,
  type LocalRow, type ReportResult, type ReportScope, type ReportSpec, type ReportSubject, type Schedule,
} from '@/lib/reports';

export const reportMode: 'api' | 'mock' = DATA_MODE;
export const reportIsLive = reportMode === 'api';

export interface SubjectsInfo {
  scope: ReportScope;
  pdfOnServer: boolean;
  subjects: ReportSubject[];
}

export interface SavedReport {
  id: string;
  name: string;
  subject: string;
  spec: Record<string, unknown>;
  schedule: Schedule;
  scopeLevel: 'platform' | 'org';
  nextRunAt: string | null;
  lastRunAt: string | null;
  createdAt: string | null;
  /** v1.5 — گزارش بودجه (سرویس بودجه نگهش می‌دارد و زمان‌بندی‌اش را اجرا می‌کند) */
  budget?: boolean;
  fmt?: 'xlsx' | 'pdf';
  lastError?: string | null;
}

export interface ReportRun {
  id: string;
  name: string;
  subject: string;
  fmt: 'xlsx' | 'pdf';
  rowCount: number;
  fileName: string;
  fileSize: number;
  savedReportId: string | null;
  createdAt: string | null;
  scheduled?: boolean;
  budget?: boolean;
}

/** بدنهٔ درخواست سرور — کلیدها camelCase‌اند، دقیقاً مثل `SpecIn` روی سرور. */
function body(spec: ReportSpec): Record<string, unknown> {
  return {
    subject: spec.subject,
    dateFrom: spec.dateFrom || null,
    dateTo: spec.dateTo || null,
    filters: spec.filters,
    groupBy: spec.groupBy,
    sort: spec.sort,
    sortDir: spec.sortDir,
    page: spec.page,
    pageSize: spec.pageSize,
  };
}

/* ── فراداده ─────────────────────────────────────────── */

export async function getSubjects(scope: ReportScope, opts: { budget?: boolean } = {}): Promise<SubjectsInfo> {
  if (!reportIsLive) {
    return { scope, pdfOnServer: false, subjects: opts.budget ? [...REPORT_SUBJECTS, ...BUDGET_REPORT_SUBJECTS] : REPORT_SUBJECTS };
  }
  /* موضوع‌های بودجه از سرویس بودجه — اگر کاربر بودجه ندارد (۴۰۲/۴۰۳) بی‌صدا هیچ؛ هسته‌اش جدا جواب می‌دهد */
  const [d, bud] = await Promise.all([
    api.get('/reporting/subjects') as Promise<{ scope: ReportScope; pdfOnServer: boolean; subjects: ReportSubject[] }>,
    opts.budget ? budgetReporting.subjects().catch(() => null) : Promise.resolve(null),
  ]);
  const core = Array.isArray(d.subjects) && d.subjects.length ? d.subjects : REPORT_SUBJECTS;
  return {
    scope: d.scope ?? scope,
    pdfOnServer: d.pdfOnServer === true,
    /* اگر سرور موضوعی برگرداند که فراداده‌اش را نداریم، همان را نشان
       می‌دهیم — سرور مرجع است. ترتیب هم از سرور می‌آید. */
    subjects: [...core, ...((bud?.subjects ?? []) as ReportSubject[])],
  };
}

/* ── اجرا ────────────────────────────────────────────── */

export async function runReport(
  spec: ReportSpec, scope: ReportScope, db: Record<string, unknown>,
): Promise<ReportResult> {
  const subject = SUBJECT_BY_KEY[spec.subject] ?? REPORT_SUBJECTS[0];
  if (isBudgetSubject(subject.key)) {
    if (reportIsLive) return (await budgetReporting.run(body(spec))) as ReportResult;
    /* حالت بدون سرور: دادهٔ نمایشی بودجه متعلق به سازمانِ نشست است (service.ts › withIdentity) */
    const rows = (await budgetReportRows(subject.key)).map((r) => ({ ...r, _orgId: scope.orgId }));
    return runLocalReport(rows, spec, subject, scope);
  }
  if (!reportIsLive) return runLocalReport(localRows(subject.key, db), spec, subject, scope);
  return (await api.post('/reporting/run', body(spec))) as ReportResult;
}

/* ── خروجی فایل ──────────────────────────────────────── */

export interface ExportResult { blob: Blob; fileName: string }

/** خروجی سرور را به‌صورت Blob می‌گیرد. `api.post` پاسخ را JSON فرض
    می‌کند، پس اینجا مثل `attachment-store` مستقیم fetch می‌زنیم. */
export async function exportReport(
  spec: ReportSpec, fmt: 'xlsx' | 'pdf', title: string, savedReportId?: string,
): Promise<ExportResult> {
  if (isBudgetSubject(spec.subject)) {
    try {
      return { blob: await budgetReporting.export({ ...body(spec), fmt, title }), fileName: `${title}.${fmt}` };
    } catch (e) {
      throw e instanceof Error ? e : new Error('ساخت خروجی ناموفق بود');
    }
  }
  const at = await ensureAccessToken();
  const res = await fetch(`${API_BASE}/reporting/export`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Lang': formatLang(), ...(at ? { Authorization: `Bearer ${at}` } : {}) },
    body: JSON.stringify({ ...body(spec), fmt, title, savedReportId: savedReportId ?? null }),
  });
  if (!res.ok) throw new Error(await humanError(res));
  return { blob: await res.blob(), fileName: `${title}.${fmt}` };
}

/** HTML آمادهٔ چاپ — همان چیزی که PDF سرور از رویش ساخته می‌شود. */
export async function printHtml(spec: ReportSpec, title: string): Promise<string> {
  const at = await ensureAccessToken();
  const res = await fetch(`${API_BASE}/reporting/print`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Lang': formatLang(), ...(at ? { Authorization: `Bearer ${at}` } : {}) },
    body: JSON.stringify({ ...body(spec), title }),
  });
  if (!res.ok) throw new Error(await humanError(res));
  return res.text();
}

export async function downloadRun(runId: string, fileName: string, budget = false): Promise<ExportResult> {
  if (budget) return { blob: await budgetReporting.runs.download(runId), fileName };
  const at = await ensureAccessToken();
  const res = await fetch(`${API_BASE}/reporting/runs/${runId}/download`, {
    headers: { 'X-Lang': formatLang(), ...(at ? { Authorization: `Bearer ${at}` } : {}) },
  });
  if (!res.ok) throw new Error(await humanError(res));
  return { blob: await res.blob(), fileName };
}

async function humanError(res: Response): Promise<string> {
  try {
    const d = JSON.parse(await res.text()) as { detail?: unknown };
    if (typeof d?.detail === 'string') return d.detail;
  } catch { /* بدنهٔ غیر-JSON */ }
  return `ساخت خروجی ناموفق بود (${res.status})`;
}

/** ذخیرهٔ Blob روی دیسک کاربر. */
export function saveBlob(blob: Blob, fileName: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = fileName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  /* آزادکردن فوری، آدرس را قبل از شروع دانلود در بعضی مرورگرها باطل
     می‌کند. یک tick صبر می‌کنیم. */
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/* ── گزارش‌های ذخیره‌شده ─────────────────────────────── */

/* گزارش‌های بودجه (BUD-RPT-02) در سرویس بودجه ذخیره و زمان‌بندی می‌شوند (/budget/reporting/saved)؛
   فهرست‌ها اینجا با گزارش‌های هسته ادغام می‌شوند و برچسب `budget` مسیر هر عمل را تعیین می‌کند. */
export async function listSaved(opts: { budget?: boolean } = {}): Promise<SavedReport[]> {
  if (!reportIsLive) return [];
  const [core, bud] = await Promise.all([
    api.get('/reporting/saved').then((d) => ((d as { items?: SavedReport[] })?.items ?? [])).catch(() => [] as SavedReport[]),
    opts.budget ? budgetReporting.saved.list().then((d) => d.items.map((r: any) => ({ ...r, scopeLevel: 'org', budget: true }))).catch(() => [] as SavedReport[]) : Promise.resolve([] as SavedReport[]),
  ]);
  return [...bud, ...core].sort((a, b) => String(b.createdAt ?? '').localeCompare(String(a.createdAt ?? '')));
}

export async function createSaved(name: string, spec: ReportSpec, schedule: Schedule, fmt: 'xlsx' | 'pdf' = 'xlsx'): Promise<SavedReport> {
  if (isBudgetSubject(spec.subject)) return { ...(await budgetReporting.saved.create({ name, schedule, fmt, spec: body(spec) })), budget: true } as SavedReport;
  return (await api.post('/reporting/saved', { name, schedule, spec: body(spec) })) as SavedReport;
}

export async function updateSaved(id: string, patch: {
  name?: string; spec?: ReportSpec; schedule?: Schedule; fmt?: 'xlsx' | 'pdf';
}, budget = false): Promise<SavedReport> {
  const payload: Record<string, unknown> = {};
  if (patch.name !== undefined) payload.name = patch.name;
  if (patch.schedule !== undefined) payload.schedule = patch.schedule;
  if (patch.spec !== undefined) payload.spec = body(patch.spec);
  if (budget) {
    if (patch.fmt !== undefined) payload.fmt = patch.fmt;
    return { ...(await budgetReporting.saved.update(id, payload)), budget: true } as SavedReport;
  }
  return (await api.patch(`/reporting/saved/${id}`, payload)) as SavedReport;
}

export async function deleteSaved(id: string, budget = false): Promise<void> {
  if (budget) { await budgetReporting.saved.remove(id); return; }
  await api.del(`/reporting/saved/${id}`);
}

/** اجرای فوری گزارش ذخیره‌شدهٔ بودجه — فایل ساخته و در «خروجی‌های ساخته‌شده» نگه داشته می‌شود */
export async function runBudgetSaved(id: string): Promise<ReportRun> {
  return { ...(await budgetReporting.saved.run(id)).run, budget: true } as ReportRun;
}

export async function listRuns(opts: { budget?: boolean } = {}): Promise<ReportRun[]> {
  if (!reportIsLive) return [];
  const [core, bud] = await Promise.all([
    api.get('/reporting/runs').then((d) => ((d as { items?: ReportRun[] })?.items ?? [])).catch(() => [] as ReportRun[]),
    opts.budget ? budgetReporting.runs.list().then((d) => d.items.map((r: any) => ({ ...r, budget: true }))).catch(() => [] as ReportRun[]) : Promise.resolve([] as ReportRun[]),
  ]);
  return [...bud, ...core].sort((a, b) => String(b.createdAt ?? '').localeCompare(String(a.createdAt ?? '')));
}

/* ══ حالت mock — ردیف‌ها از دادهٔ محلی ═══════════════
   شکل `db` همان `lib/generated/seed.ts` است. نام فیلدها آنجا با نام
   ستون‌های سرور یکی نیست، پس نگاشت *فقط اینجا* انجام می‌شود. */

type Row = Record<string, any>;

export function localRows(subject: string, db: Record<string, unknown>): LocalRow[] {
  const users = (db.users ?? []) as Row[];
  const orgs = (db.orgs ?? []) as Row[];
  const proposals = (db.proposals ?? []) as Row[];
  const licenses = (db.licenses ?? []) as Row[];
  const plans = (db.licensePlans ?? []) as Row[];
  const requests = (db.purchaseRequests ?? []) as Row[];
  const logs = (db.auditLogs ?? []) as Row[];

  const orgName = (id: unknown) => orgs.find((o) => o.id === id)?.name ?? '—';
  const planName = (id: unknown) => plans.find((p) => p.id === id)?.name ?? '—';

  switch (subject) {
    case 'users':
      return users.map((u) => ({
        name: u.name, email: u.email, role: u.role, org: orgName(u.orgId),
        is_active: u.active !== false, verified: u.twoFactorEnabled === true,
        last_login: null, created_at: null, _orgId: u.orgId ?? null,
      }));
    case 'orgs':
      return orgs.map((o) => ({
        name: o.name, slug: o.id, license_type: o.plan ?? '—', is_active: true,
        members: users.filter((u) => u.orgId === o.id).length,
        proposals: proposals.filter((p) => p.orgId === o.id).length,
        license_expires: licenses.find((l) => l.subjectId === o.id)?.expiresAtISO ?? null,
        created_at: null, _orgId: o.id,
      }));
    case 'proposals':
      return proposals.map((p) => ({
        title: p.title, code: p.id, status: p.status, priority: '—',
        company: p.title, industry: '—', province: '—', org: orgName(p.orgId),
        creator: '—', npv: p.npv ?? 0, irr: p.irr ?? null, payback: 0, investment: p.invest ?? 0,
        created_at: null, updated_at: p.updated ?? null, _orgId: p.orgId ?? null,
      }));
    case 'purchases':
      return requests.map((r) => ({
        org: r.subjectName ?? '—', plan: planName(r.planId),
        request_type: r.requestType ?? 'new', status: r.status,
        requester: r.requestedByName ?? '—',
        list_price: plans.find((p) => p.id === r.planId)?.priceRial ?? 0,
        paid: r.amountRial ?? 0,
        created_at: r.createdAtISO ?? null, decided_at: null,
        _orgId: r.subjectType === 'organization' ? (r.subjectId ?? null) : null,
      }));
    case 'licenses':
      return licenses.map((l) => ({
        license_number: l.licenseNumber, org: l.subjectName ?? '—', plan: planName(l.planId),
        status: l.status, source: l.isFree ? 'admin_grant' : 'purchase',
        price_paid: l.pricePaidRial ?? 0, max_proposals: l.maxProposals ?? 0,
        proposals_used: l.proposalsUsed ?? 0,
        starts_at: l.startsAtISO ?? null, expires_at: l.expiresAtISO ?? null,
        created_at: l.startsAtISO ?? null,
        _orgId: l.subjectType === 'organization' ? (l.subjectId ?? null) : null,
      }));
    case 'audit_logs':
      return logs.map((a) => ({
        action: a.action, severity: a.severity, success: a.severity !== 'HIGH',
        user_email: a.actor, org: a.org, resource_type: '—', ip_address: '—',
        created_at: a.time ?? null, _orgId: null,
      }));
    default:
      return [];
  }
}
