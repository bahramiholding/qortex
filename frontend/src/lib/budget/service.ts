'use client';
/* دسترسی به میکروسرویس بودجه — تنها جایی که صفحه‌های بودجه داده می‌گیرند.

   دو پیاده‌سازی با یک رابط:
     • api  — سرویس واقعی پشت /api/v1/budget (Caddy به services/budget می‌فرستد)
     • mock — حالت نمایشی بدون سرور؛ داده از اجرای *واقعی* سرویس (fixture.ts)
              است و نوشتن‌ها فقط در حافظهٔ همین تب می‌مانند.

   همزمانی (بخش ۱۲ سند): هر نوشتن روی بودجه If-Match با نسخهٔ بودجه
   می‌فرستد. نسخه از ETag هر پاسخ یا row_version بدنه به‌روز می‌شود؛
   ۴۰۹ به BudgetConflict تبدیل می‌شود تا صفحه تازه شود، نه اینکه بی‌صدا
   روی کار کاربر دیگر بنویسد. */
import { API_BASE, ApiError, DATA_MODE, api as coreApi, request as coreRequest, type RequestOptions, ensureAccessToken } from '@/lib/api/client';

/* ── حالت پشتیبانی سوپرادمین (v1.4.2) ──
   سرویس بودجه برای سوپرادمین سازمانِ صریح می‌خواهد (سرآیند X-Budget-Org، فقط‌خواندنی). پیش‌تر صفحه‌های
   بودجه برای سوپرادمین فقط پیام فنی «X-Budget-Org» نشان می‌دادند. سازمان انتخاب‌شده فقط در همین تب می‌ماند. */
const SUPPORT_KEY = 'qortex_budget_support_org';
export function budgetSupportOrg(): string | null {
  try { return sessionStorage.getItem(SUPPORT_KEY); } catch { return null; }
}
export function setBudgetSupportOrg(id: string | null): void {
  try { if (id) sessionStorage.setItem(SUPPORT_KEY, id); else sessionStorage.removeItem(SUPPORT_KEY); } catch { /* حالت خصوصی */ }
  versions.clear();
}
const supportHeaders = (): Record<string, string> => { const o = budgetSupportOrg(); return o ? { 'X-Budget-Org': o } : {}; };
const withOrg = (o: RequestOptions = {}): RequestOptions => ({ ...o, headers: { ...supportHeaders(), ...(o.headers ?? {}) } });
const api = {
  get: <T = unknown>(p: string, q?: RequestOptions['query'], o?: RequestOptions) => coreApi.get<T>(p, q, withOrg(o)),
  post: <T = unknown>(p: string, b?: unknown, o?: RequestOptions) => coreApi.post<T>(p, b, withOrg(o)),
  put: <T = unknown>(p: string, b?: unknown, o?: RequestOptions) => coreApi.put<T>(p, b, withOrg(o)),
  patch: <T = unknown>(p: string, b?: unknown, o?: RequestOptions) => coreApi.patch<T>(p, b, withOrg(o)),
  del: <T = unknown>(p: string, o?: RequestOptions) => coreApi.del<T>(p, withOrg(o)),
  upload: <T = unknown>(p: string, f: FormData, o?: RequestOptions) => coreApi.upload<T>(p, f, withOrg(o)),
};
const request = <T = unknown>(p: string, o: RequestOptions & { method?: string; formData?: FormData }) => coreRequest<T>(p, withOrg(o) as any);
import { formatLang } from '@/lib/format';
import type {
  Activity, Arrears, Budget, BudgetAlert, RuleDef, BudgetLine, BudgetMe, BudgetProfile, BudgetView, Change, ChartNode,
  ClosingReport, CompareData, HistoryItem, Member, Monitor, Project, TimelineItem, Validation,
  BudgetPipeline, FlowInboxItem, FlowInfo, ReviewFlow,
} from './types';
import * as RF from './review-flow';

export class BudgetConflict extends Error {
  constructor(readonly currentVersion?: number) { super('بودجه در این فاصله توسط کاربر دیگری تغییر کرده است؛ صفحه تازه شد.'); }
}

/** بدنهٔ ساخت‌یافتهٔ خطای سرویس بودجه (code، errors، blocking …) */
export function errorBody(e: unknown): Record<string, any> {
  return ((e as { body?: unknown })?.body as Record<string, any>) ?? {};
}

export interface BudgetApi {
  readonly live: boolean;
  me(): Promise<BudgetMe>;
  profile(): Promise<BudgetProfile | null>;
  saveProfile(body: { kind?: string; name?: string; approval_body?: string; fiscal_year_start?: number;
    calendar?: BudgetProfile['calendar']; rules?: Partial<RuleDef>[] }): Promise<BudgetProfile>;
  chart(): Promise<ChartNode[]>;
  addChart(body: { code: string; title: string; is_sustainable?: boolean }): Promise<ChartNode>;
  activities(): Promise<Activity[]>;
  addActivity(body: Partial<Activity>): Promise<Activity>;
  members(): Promise<Member[]>;
  setMember(body: { user_id: string; role: string; unit_id?: string | null }): Promise<Member>;
  removeMember(userId: string): Promise<void>;
  directory(): Promise<{ users: { id: string; full_name: string; email: string }[]; departments: { id: string; name: string }[] }>;
  arrears(): Promise<Arrears[]>;

  budgets(): Promise<Budget[]>;
  createBudget(body: { fiscal_year: number; origin: string; title?: string }): Promise<Budget>;
  budget(id: string): Promise<BudgetView>;
  patchBudget(id: string, body: { title?: string; assumptions?: Record<string, unknown> }): Promise<Budget>;
  deleteBudget(id: string): Promise<void>;
  addLine(id: string, body: Record<string, unknown>): Promise<BudgetLine>;
  updateLine(id: string, lineId: string, body: Record<string, unknown>): Promise<BudgetLine>;
  deleteLine(id: string, lineId: string): Promise<void>;
  computeLine(id: string, lineId: string): Promise<{ amount_proposed: string; result: any }>;
  computeAll(id: string): Promise<{ computed: Record<string, string>; errors: { chart_code: string; detail: string }[] }>;
  validate(id: string): Promise<Validation>;
  transition(id: string, action: 'submit' | 'review' | 'return' | 'approve' | 'execute', body?: Record<string, unknown>): Promise<Budget>;

  /** خطوط نظارت بودجه (v1.4.0) */
  pipelines(): Promise<{ items: BudgetPipeline[]; can_manage: boolean }>;
  savePipeline(body: Partial<BudgetPipeline>, id?: string, rowVersion?: number): Promise<BudgetPipeline>;
  deletePipeline(id: string): Promise<void>;
  flow(id: string): Promise<FlowInfo>;
  /** لایحه‌هایی که مرحلهٔ جاری‌شان منتظر تصمیم همین کاربر است */
  flowInbox(): Promise<FlowInboxItem[]>;
  decideFlow(id: string, decision: 'approve' | 'revise' | 'reject', note?: string): Promise<Budget>;

  projects(id: string): Promise<Project[]>;
  saveProject(id: string, body: Record<string, unknown>, projectId?: string): Promise<Project>;
  deleteProject(id: string, projectId: string): Promise<void>;
  setProgress(id: string, projectId: string, progress: number): Promise<Project>;

  changes(id: string): Promise<Change[]>;
  createChange(id: string, body: Record<string, unknown>): Promise<Change>;
  decideChange(id: string, changeId: string, body: Record<string, unknown>): Promise<Change>;

  allotments(id: string): Promise<{ line_id: string; period: string; amount: string }[]>;
  postActuals(id: string, rows: Record<string, unknown>[]): Promise<{ imported: number }>;
  uploadActuals(id: string, file: File): Promise<{ imported: number }>;
  monitor(id: string, month?: number): Promise<Monitor>;
  alerts(id: string): Promise<BudgetAlert[]>;
  closing(id: string): Promise<ClosingReport>;
  closingNote(id: string, lineId: string, note: string): Promise<void>;
  close(id: string, body?: Record<string, unknown>, approve?: boolean): Promise<Budget>;
  history(id: string, entityId?: string): Promise<HistoryItem[]>;

  compare(budgetId: string, years?: number[]): Promise<CompareData>;
  downloadCompare(budgetId: string, years?: number[]): Promise<void>;
  /** کورتکس پلاس — سری ماهانه برای مقایسهٔ زمانی؛ قالب خالی بارگذاری؛ پشتیبان کامل سازمان */
  timeline(budgetIds: string[], signal?: AbortSignal): Promise<TimelineItem[]>;
  downloadTemplate(): Promise<void>;
  downloadBackup(): Promise<void>;

  download(path: 'export.xlsx' | 'report.pdf', id: string, query?: Record<string, string>): Promise<void>;
  importTemplate(file: File, opts: { budgetId?: string; apply: boolean }): Promise<{ dry_run: boolean; budget_id: string | null; diff: any[] }>;
}

/* ════════════════════════════════════════════════════════
   api — سرویس واقعی
   ════════════════════════════════════════════════════════ */
/* نشانی سرویس بودجه. در استقرار، Caddy مسیر /api/v1/budget/* را به میکروسرویس می‌دهد و
   همین نسبی کافی است. در توسعهٔ محلی بدون Caddy (هسته روی 8000، بودجه روی 8100):
   NEXT_PUBLIC_BUDGET_API_BASE=http://localhost:8100/api/v1/budget */
const BUDGET_BASE = process.env.NEXT_PUBLIC_BUDGET_API_BASE?.replace(/\/$/, '') || undefined;   // خالی = همان مبدأ
const B = BUDGET_BASE ?? '/budget';
const budgetUrl = (path: string) => (BUDGET_BASE ? `${BUDGET_BASE}${path}` : `${API_BASE}/budget${path}`);
const versions = new Map<string, number>();

/* پاسخ از کش آفلاین سرویس‌ورکر؟ (public/sw.js سرآیند X-Qortex-Offline می‌گذارد) */
export const OFFLINE_EVENT = 'qortex-budget-offline';
function signalOffline(res: Response) {
  if (typeof window === 'undefined') return;
  window.dispatchEvent(new CustomEvent(OFFLINE_EVENT, { detail: res.headers.get('X-Qortex-Offline') === '1' }));
}

/* مصرف سهمیه (محاسبه/خروجی) عوض شد ⇒ نوار سهمیه دوباره از سرور خوانده شود.
   پیش‌تر نوار فقط هنگام ورود به ماژول خوانده می‌شد و پس از ۲۲ خروجی هنوز «۰ / ۲۲» نشان می‌داد. */
export const USAGE_EVENT = 'qortex-budget-usage';
function signalUsage() {
  if (typeof window !== 'undefined') window.dispatchEvent(new Event(USAGE_EVENT));
}

function remember(id: string) {
  return (res: Response) => {
    signalOffline(res);
    if (res.headers.get('X-Qortex-Offline') === '1') return;   // نسخهٔ کش‌شده نسخهٔ معتبر نوشتن نیست
    const tag = res.headers.get('ETag');
    if (tag) versions.set(id, Number(tag.replace(/^W\//, '').replace(/"/g, '')));
  };
}

async function write<T>(id: string, fn: (headers: Record<string, string>, onResponse: (r: Response) => void) => Promise<T>): Promise<T> {
  if (!versions.has(id)) await liveApi.budget(id);
  try {
    const out = await fn({ 'If-Match': `"${versions.get(id)}"` }, remember(id));
    signalUsage();
    const rv = (out as { row_version?: number } | undefined)?.row_version;
    if (typeof rv === 'number') versions.set(id, rv);
    return out;
  } catch (e) {
    if (e instanceof ApiError && e.status === 402) signalUsage();
    if (e instanceof ApiError && (e.status === 409 || e.status === 428) && errorBody(e).current_version) {
      versions.set(id, Number(errorBody(e).current_version));
      if (errorBody(e).code === 'version_conflict' || e.status === 428) throw new BudgetConflict(errorBody(e).current_version);
    }
    throw e;
  }
}

async function downloadBlob(url: string, filename: string, init: RequestInit = {}): Promise<void> {
  const at = await ensureAccessToken();
  const res = await fetch(url, { ...init, headers: { 'X-Lang': formatLang(), ...supportHeaders(), ...(init.headers ?? {}), ...(at ? { Authorization: `Bearer ${at}` } : {}) } });
  if (!res.ok) {
    let detail: unknown = null;
    try { detail = (await res.json())?.detail; } catch { /* بدنهٔ غیر JSON */ }
    if (res.status === 402) signalUsage();
    throw new ApiError(res.status, detail);
  }
  signalUsage();
  const blob = await res.blob();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
}

const liveApi: BudgetApi = {
  live: true,
  me: () => api.get<BudgetMe>(`${B}/me`),
  profile: async () => (await api.get<{ profile: BudgetProfile | null }>(`${B}/profile`)).profile,
  saveProfile: async (body) => (await api.put<{ profile: BudgetProfile }>(`${B}/profile`, body)).profile,
  chart: async () => (await api.get<{ items: ChartNode[] }>(`${B}/chart`)).items,
  addChart: (body) => api.post<ChartNode>(`${B}/chart`, body),
  activities: async () => (await api.get<{ items: Activity[] }>(`${B}/activities`)).items,
  addActivity: (body) => api.post<Activity>(`${B}/activities`, body),
  members: async () => (await api.get<{ items: Member[] }>(`${B}/members`)).items,
  setMember: (body) => api.put<Member>(`${B}/members`, body),
  removeMember: (uid) => api.del<void>(`${B}/members/${uid}`),
  /* هم‌سازمانی‌ها و دپارتمان‌ها — سرویس بودجه از هستهٔ کورتکس می‌پرسد */
  directory: () => api.get<any>(`${B}/directory`),
  arrears: async () => (await api.get<{ items: Arrears[] }>(`${B}/arrears`)).items,

  budgets: async () => (await api.get<{ items: Budget[] }>(`${B}/budgets`, undefined, { onResponse: signalOffline })).items,
  createBudget: (body) => api.post<Budget>(`${B}/budgets`, body),
  budget: async (id) => {
    const b = await api.get<BudgetView>(`${B}/budgets/${id}`, undefined, { onResponse: remember(id) });
    versions.set(id, b.row_version);
    return b;
  },
  deleteBudget: async (id) => { await write(id, (headers) => api.del<void>(`${B}/budgets/${id}`, { headers })); versions.delete(id); },
  patchBudget: (id, body) => write(id, (headers, onResponse) => api.patch<Budget>(`${B}/budgets/${id}`, body, { headers, onResponse })),
  addLine: (id, body) => write(id, (headers, onResponse) => api.post<BudgetLine>(`${B}/budgets/${id}/lines`, body, { headers, onResponse })),
  updateLine: (id, lid, body) => write(id, (headers, onResponse) => api.put<BudgetLine>(`${B}/budgets/${id}/lines/${lid}`, body, { headers, onResponse })),
  deleteLine: (id, lid) => write(id, (headers, onResponse) => api.del<void>(`${B}/budgets/${id}/lines/${lid}`, { headers, onResponse })),
  computeLine: (id, lid) => write(id, (headers, onResponse) => api.post<any>(`${B}/budgets/${id}/lines/${lid}/compute`, undefined, { headers, onResponse })),
  computeAll: (id) => write(id, (headers, onResponse) => api.post<any>(`${B}/budgets/${id}/compute`, undefined, { headers, onResponse })),
  validate: (id) => api.post<Validation>(`${B}/budgets/${id}/validate`),
  transition: (id, action, body = {}) => write(id, (headers, onResponse) => api.post<Budget>(`${B}/budgets/${id}/${action}`, body, { headers, onResponse })),
  pipelines: () => api.get<{ items: BudgetPipeline[]; can_manage: boolean }>(`${B}/pipelines`),
  savePipeline: (body, id, rowVersion) => (id
    ? api.put<BudgetPipeline>(`${B}/pipelines/${id}`, body, { headers: rowVersion ? { 'If-Match': `"${rowVersion}"` } : {} })
    : api.post<BudgetPipeline>(`${B}/pipelines`, body)),
  deletePipeline: (id) => api.del<void>(`${B}/pipelines/${id}`),
  flow: (id) => api.get<FlowInfo>(`${B}/budgets/${id}/flow`),
  flowInbox: async () => (await api.get<{ items: FlowInboxItem[] }>(`${B}/flow/inbox`)).items,
  decideFlow: (id, decision, note) => write(id, (headers, onResponse) => api.post<Budget>(`${B}/budgets/${id}/flow/decision`, { decision, note }, { headers, onResponse })),

  projects: async (id) => (await api.get<{ items: Project[] }>(`${B}/budgets/${id}/projects`)).items,
  saveProject: (id, body, pid) => write(id, (headers, onResponse) => pid
    ? api.put<Project>(`${B}/budgets/${id}/projects/${pid}`, body, { headers, onResponse })
    : api.post<Project>(`${B}/budgets/${id}/projects`, body, { headers, onResponse })),
  deleteProject: (id, pid) => write(id, (headers, onResponse) => api.del<void>(`${B}/budgets/${id}/projects/${pid}`, { headers, onResponse })),
  setProgress: (id, pid, progress) => write(id, (headers, onResponse) => api.patch<Project>(`${B}/budgets/${id}/projects/${pid}/progress`, { progress_pct: String(progress) }, { headers, onResponse })),

  changes: async (id) => (await api.get<{ items: Change[] }>(`${B}/budgets/${id}/changes`)).items,
  createChange: (id, body) => write(id, (headers, onResponse) => api.post<Change>(`${B}/budgets/${id}/changes`, body, { headers, onResponse })),
  decideChange: (id, cid, body) => write(id, (headers, onResponse) => api.post<Change>(`${B}/budgets/${id}/changes/${cid}/approve`, body, { headers, onResponse })),

  allotments: async (id) => (await api.get<{ items: any[] }>(`${B}/budgets/${id}/allotments`)).items,
  postActuals: (id, rows) => write(id, (headers, onResponse) => api.post<any>(`${B}/budgets/${id}/actuals`, { rows, source: 'manual' }, { headers, onResponse })),
  uploadActuals: (id, file) => write(id, (headers, onResponse) => {
    const fd = new FormData();
    fd.append('file', file);
    return api.upload<any>(`${B}/budgets/${id}/actuals/upload`, fd, { headers, onResponse });
  }),
  monitor: (id, month) => api.get<Monitor>(`${B}/budgets/${id}/monitor`, { month }, { onResponse: signalOffline }),
  alerts: async (id) => (await api.get<{ items: BudgetAlert[] }>(`${B}/budgets/${id}/alerts`)).items,
  closing: (id) => api.get<ClosingReport>(`${B}/budgets/${id}/closing-report`),
  closingNote: (id, lid, note) => write(id, (headers, onResponse) => api.put<void>(`${B}/budgets/${id}/lines/${lid}/closing-note`, { note }, { headers, onResponse })),
  close: (id, body = {}, approve = false) => write(id, (headers, onResponse) => api.post<Budget>(`${B}/budgets/${id}/close${approve ? '/approve' : ''}`, body, { headers, onResponse })),
  history: async (id, entityId) => (await api.get<{ items: HistoryItem[] }>(`${B}/budgets/${id}/history`, { entity_id: entityId })).items,

  download: (path, id, query = {}) => {
    const qs = new URLSearchParams(query).toString();
    const name = path === 'export.xlsx' ? `budget-${id.slice(0, 8)}.xlsx` : `budget-${query.kind ?? 'report'}.pdf`;
    return downloadBlob(budgetUrl(`/budgets/${id}/${path}${qs ? `?${qs}` : ''}`), name);
  },
  timeline: async (ids, signal) => (await api.get<{ items: TimelineItem[] }>(`${B}/reports/timeline`, { budget_ids: ids.join(',') }, { onResponse: signalOffline, signal })).items,
  downloadTemplate: () => downloadBlob(budgetUrl('/template.xlsx'), 'qortex-budget-template.xlsx'),
  downloadBackup: () => downloadBlob(budgetUrl('/backup.json'), `qortex-budget-backup-${new Date().toISOString().slice(0, 10)}.json`),
  compare: (budgetId, years) => api.get<CompareData>(`${B}/reports/compare`, { budget_id: budgetId, years: years?.join(',') }, { onResponse: signalOffline }),
  downloadCompare: (budgetId, years) => {
    const qs = new URLSearchParams({ budget_id: budgetId, ...(years?.length ? { years: years.join(',') } : {}) }).toString();
    return downloadBlob(budgetUrl(`/reports/compare.xlsx?${qs}`), 'budget-compare.xlsx');
  },
  importTemplate: async (file, { budgetId, apply }) => {
    const fd = new FormData();
    fd.append('file', file);
    const query = { budget_id: budgetId, apply: apply ? 'true' : 'false' };
    if (apply && budgetId) {
      return write(budgetId, (headers, onResponse) => request<any>(`${B}/budgets/import`, { method: 'POST', formData: fd, query, headers, onResponse }));
    }
    return request<any>(`${B}/budgets/import`, { method: 'POST', formData: fd, query });
  },
};

/* ════════════════════════════════════════════════════════
   mock — حالت نمایشی (بدون سرور)
   ════════════════════════════════════════════════════════
   عددها همان خروجی سرویس واقعی‌اند (tools/make_frontend_fixture.py).
   نوشتن‌ها در حافظه می‌مانند و چیزی را دوباره حساب نمی‌کنند — موتور فقط
   در سرور است (CLAUDE.md: «موتور در سه جا» تکرار نمی‌شود). */
const clone = <T,>(x: T): T => JSON.parse(JSON.stringify(x));
/* دادهٔ نمایشی (~۲۹۰ کیلوبایت) فقط در حالت mock و با import پویا بار می‌شود؛ پیش‌تر در حالت api هم در بستهٔ
   اول همهٔ صفحه‌ها می‌آمد و هنگام بارگذاری کپی عمیق می‌شد. */
let F: any = null;
const state = {
  data: null as any,
  identityKey: '' as string,
  extraHistory: {} as Record<string, HistoryItem[]>,
};
let fixtureLoading: Promise<void> | null = null;
function loadFixture(): Promise<void> {
  if (F) return Promise.resolve();
  fixtureLoading ??= import('./fixture').then((m) => { F = m.BUDGET_FIXTURE; state.data = clone(F); });
  return fixtureLoading;
}
/* کورتکس پلاس — حالت بدون سرور (DATA_MODE=mock) هم باید با هویت واقعی کنسول کار کند، نه با
   «کاربران نمونه». اعداد و ساختار بودجه همان خروجی اجرای واقعی سرویس‌اند، ولی هر شناسه، نام، رایانامه و
   نام سازمانِ نمونه به کاربران و سازمانِ واقعیِ نشستِ کنسول نگاشته می‌شود (withIdentity). نقش بودجه‌ای
   هم فقط از نقش کنسول می‌آید — هیچ انتخابگر «نقش نمایشی» در محصول نیست. */
const ROLE_TO_PERSONA: Record<string, string> = { org_admin: 'finance', super_admin: 'finance', project_manager: 'expert', analyst: 'expert', viewer: 'viewer' };
interface ConsoleUser { id: string; name: string; email: string; role: string; orgId: string | null; isActive?: boolean }
function consoleSession(): { userId?: string; localUserId?: string; name?: string; email?: string; role?: string; orgId?: string | null; localOrgId?: string | null } | null {
  try { return JSON.parse(localStorage.getItem('qortex_session_v1') || 'null'); } catch { return null; }
}
function consoleDb(): { users?: ConsoleUser[]; orgs?: { id: string; name: string }[] } | null {
  try { return JSON.parse(localStorage.getItem('qortex_state_v1') || 'null'); } catch { return null; }
}
export function getMockPersona(): string {
  const role = consoleSession()?.role;
  return (role && ROLE_TO_PERSONA[role]) || 'viewer';
}
/** هویت نمونهٔ fixture را با کاربران واقعی سازمانِ نشست جایگزین می‌کند؛ یک‌بار برای هر (کاربر، سازمان). */
function withIdentity() {
  const sess = consoleSession();
  const db = consoleDb();
  const orgId = sess?.localOrgId ?? sess?.orgId ?? null;
  const meId = sess?.localUserId ?? sess?.userId ?? '';
  const key = `${meId}|${orgId}|${(db?.users ?? []).length}`;
  if (!sess || key === state.identityKey) return;
  state.identityKey = key;
  state.data = clone(F);
  state.extraHistory = {};
  /* بودجه‌های نمونه فقط برای سازمان‌های نمونه‌اند؛ سازمانی که کاربر خودش می‌سازد بودجهٔ خالی شروع می‌کند
     (پیش‌تر بودجهٔ ۱۴۰۵ نمونه روی داشبورد سازمانِ تازه هم دیده می‌شد). */
  if (orgId && !/^o\d$/.test(orgId)) { state.data.budgets = []; state.data.snapshots = {}; }
  const org = (db?.orgs ?? []).find((o) => o.id === orgId);
  const people: ConsoleUser[] = (db?.users ?? []).filter((u: any) => u.orgId === orgId && u.isActive !== false && u.active !== false);
  const self: ConsoleUser = people.find((u) => u.id === meId)
    ?? { id: meId || 'me', name: sess.name || '—', email: sess.email || '', role: sess.role || 'viewer', orgId };
  if (!people.some((u) => u.id === self.id)) people.unshift(self);
  /* کاربر نمونهٔ متناظر با نقش نشست → خودِ کاربر؛ بقیه به ترتیب به سایر اعضای سازمان (هم‌نقش مقدم) */
  const personaUid: string = state.data.me[getMockPersona()]?.user_id;
  const fixtureUsers: { id: string; full_name: string; email: string; role: string }[] = state.data.org_users;
  const map = new Map<string, ConsoleUser | null>();
  map.set(personaUid, self);
  const pool = people.filter((u) => u.id !== self.id);
  for (const fu of fixtureUsers) {
    if (map.has(fu.id)) continue;
    const i = pool.findIndex((u) => u.role === fu.role);
    const pick = i >= 0 ? pool.splice(i, 1)[0] : pool.shift();
    map.set(fu.id, pick ?? null);
  }
  const byName = new Map<string, string>();
  const byEmail = new Map<string, string>();
  const byId = new Map<string, string>();
  const keep = new Set<string>();
  for (const fu of fixtureUsers) {
    const cu = map.get(fu.id);
    if (!cu) continue;
    keep.add(fu.id);
    byName.set(fu.full_name, cu.name);
    byEmail.set(fu.email, cu.email);
    byId.set(fu.id, cu.id);
  }
  /* کاربر نمونه‌ای که هم‌تایی در سازمان واقعی ندارد، از عضویت و فهرست کاربران حذف می‌شود */
  state.data.org_users = fixtureUsers.filter((u) => keep.has(u.id));
  state.data.members = state.data.members.filter((m: Member) => keep.has(m.user_id));
  const fixtureOrg: string = state.data.me[getMockPersona()]?.org_name ?? '';
  const walk = (x: any): any => {
    if (typeof x === 'string') {
      if (byId.has(x)) return byId.get(x);
      if (byName.has(x)) return byName.get(x);
      if (byEmail.has(x)) return byEmail.get(x);
      if (org && x === fixtureOrg) return org.name;
      return x;
    }
    if (Array.isArray(x)) { for (let i = 0; i < x.length; i++) x[i] = walk(x[i]); return x; }
    if (x && typeof x === 'object') { for (const k of Object.keys(x)) x[k] = walk(x[k]); return x; }
    return x;
  };
  walk(state.data);
  /* کاربران سازمان که در fixture نبودند هم در فهرست انتخاب عضو بیایند */
  for (const u of people) {
    if (!state.data.org_users.some((x: any) => x.id === u.id)) {
      state.data.org_users.push({ id: u.id, email: u.email, full_name: u.name, role: u.role, org_id: orgId, is_active: true });
    }
  }
}
const snap = (id: string) => {
  const s = state.data.snapshots[id];
  if (!s) throw new ApiError(404, 'بودجه یافت نشد');
  return s;
};
const bump = (id: string, entity: string, action: string, field?: string, oldV?: unknown, newV?: unknown) => {
  const s = snap(id);
  s.budget.row_version += 1;
  const me = state.data.me[getMockPersona()];
  s.history.unshift({ at: new Date().toISOString(), entity, entity_id: id, action, field: field ?? null,
    old: oldV == null ? null : String(oldV), new: newV == null ? null : String(newV), actor_id: me.user_id, actor_name: me.full_name });
};
const can = (cap: string) => !!state.data.me[getMockPersona()].capabilities[cap];
const deny = (cap: string) => { if (!can(cap)) throw new ApiError(403, `این کار به مجوز «${cap}» نیاز دارد`); };
const locked = (id: string) => ['approved', 'in_execution', 'closing', 'closed'].includes(snap(id).budget.status);
const draftOnly = (id: string) => {
  if (locked(id)) throw new ApiError(403, 'بودجهٔ مصوب قفل است؛ تغییر فقط از مسیر اصلاحیه، متمم یا جابه‌جایی');
  if (!['draft', 'returned'].includes(snap(id).budget.status)) throw new ApiError(409, 'در این وضعیت ویرایش لایحه ممکن نیست');
};
const view = (id: string): BudgetView => {
  const b = snap(id).budget;
  const me = state.data.me[getMockPersona()];
  if (me.capabilities['budget.view'] === 'unit') {
    const mine = new Set(state.data.activities.filter((a: Activity) => a.owner_unit_id === me.unit_id).map((a: Activity) => a.id));
    return { ...b, lines: b.lines.filter((l: BudgetLine) => l.activity_id && mine.has(l.activity_id)) };
  }
  return b;
};
const pipes = (): BudgetPipeline[] => (state.data.pipelines ??= []);
const mockCtx = (id: string) => {
  const b = snap(id).budget as BudgetView;
  const kindOf = (code: string) => state.data.chart.find((c: ChartNode) => c.code === code)?.kind;
  const totalUses = b.lines.filter((l: BudgetLine) => (l.kind ?? kindOf(l.chart_code)) === 'use').reduce((a: number, l: BudgetLine) => a + Number(l.amount_proposed ?? 0), 0);
  return { fiscalYear: b.fiscal_year, createdBy: (b as any).created_by ?? '', totalUses };
};
const sleep = (ms = 160) => new Promise((r) => setTimeout(r, ms));
async function mocked<T>(fn: () => T): Promise<T> { await loadFixture(); withIdentity(); await sleep(); return clone(fn()); }
const notInDemo = () => { throw new ApiError(0, 'در نسخهٔ آفلاین فایل ساخته نمی‌شود؛ پس از اتصال به سرور دوباره تلاش کنید.'); };

const mockApi: BudgetApi = {
  live: false,
  me: () => mocked(() => state.data.me[getMockPersona()]),
  profile: () => mocked(() => state.data.profile),
  saveProfile: (body) => mocked(() => { deny('budget.manage'); Object.assign(state.data.profile, body); return state.data.profile; }),
  chart: () => mocked(() => state.data.chart),
  addChart: (body) => mocked(() => {
    deny('budget.manage');
    const parent = body.code.split('.').slice(0, -1).join('.');
    const par = state.data.chart.find((c: ChartNode) => c.code === parent);
    if (!par || body.code.split('.').length < 3) throw new ApiError(422, 'کد والد نیست یا سطح ۱ و ۲ قفل است');
    const node = { ...par, id: `c-${Date.now()}`, code: body.code, parent_code: parent, title: body.title, is_locked: false, level: body.code.split('.').length };
    state.data.chart.push(node);
    return node;
  }),
  activities: () => mocked(() => state.data.activities),
  addActivity: (body) => mocked(() => { const a = { id: `a-${Date.now()}`, kpi_name: null, kpi_target: null, owner_unit_id: null, program: '', title: '', ...body } as Activity; state.data.activities.push(a); return a; }),
  members: () => mocked(() => state.data.members),
  setMember: (body) => mocked(() => {
    deny('budget.manage');
    const u = state.data.org_users.find((x: any) => x.id === body.user_id);
    let m = state.data.members.find((x: Member) => x.user_id === body.user_id);
    if (!m) { m = { id: `m-${Date.now()}`, user_id: body.user_id, display_name: u?.full_name ?? '', capabilities: [] }; state.data.members.push(m); }
    Object.assign(m, { role: body.role, unit_id: body.unit_id ?? null });
    return m;
  }),
  removeMember: (uid) => mocked(() => { state.data.members = state.data.members.filter((m: Member) => m.user_id !== uid); }),
  directory: () => mocked(() => ({ users: state.data.org_users.map((u: any) => ({ id: u.id, full_name: u.full_name, email: u.email })),
    departments: state.data.departments })),
  arrears: () => mocked(() => state.data.arrears),

  budgets: () => mocked(() => state.data.budgets.map((b: Budget) => state.data.snapshots[b.id]?.budget ?? b)),
  createBudget: (body) => mocked(() => {
    deny('budget.edit_draft');
    const src = clone(state.data.draft_example);
    const id = `demo-${Date.now()}`;
    src.budget = { ...src.budget, id, fiscal_year: body.fiscal_year, title: body.title || `بودجهٔ سال ${body.fiscal_year}`,
      origin: body.origin, version_no: 1, status: 'draft', row_version: 1, review_log: [] };
    state.data.snapshots[id] = src;
    state.data.budgets.unshift(src.budget);
    return src.budget;
  }),
  budget: (id) => mocked(() => view(id)),
  deleteBudget: (id) => mocked(() => {
    deny('budget.submit');
    const b = state.data.snapshots[id]?.budget;
    if (!b || b.status !== 'draft' || b.submitted_at) throw new ApiError(409, 'فقط پیش‌نویسی که هرگز تقدیم نشده حذف می‌شود');
    delete state.data.snapshots[id];
    state.data.budgets = state.data.budgets.filter((x: Budget) => x.id !== id);
  }),
  patchBudget: (id, body) => mocked(() => {
    draftOnly(id);
    const b = snap(id).budget;
    if (body.title) b.title = body.title;
    if (body.assumptions) b.assumptions = { ...b.assumptions, ...body.assumptions };
    bump(id, 'budget', 'update_meta');
    return b;
  }),
  addLine: (id, body) => mocked(() => {
    deny('budget.edit_draft'); draftOnly(id);
    const node = state.data.chart.find((c: ChartNode) => c.code === body.chart_code);
    if (!node) throw new ApiError(422, 'کد در کدینگ نیست');
    const line: BudgetLine = { id: `l-${Date.now()}`, chart_code: node.code, title: String(body.title || node.title), kind: node.kind, class: node.class,
      is_sustainable: node.is_sustainable, activity_id: (body.activity_id as string) ?? null, region: null,
      amount_proposed: String(body.amount_proposed ?? '0'), amount_approved: null, amount_current: null, amount_collectible: null,
      collection_rate: (body.collection_rate as string) ?? null, is_cash: node.is_cash, is_carry_over: false, funding_line_id: null,
      seasonality: null, history: null, note: null, closing_note: null,
      driver: body.driver ? { ...(body.driver as any), result: null, computed_at: null } : null, updated_at: new Date().toISOString() };
    snap(id).budget.lines.push(line);
    snap(id).budget.lines.sort((a: BudgetLine, b: BudgetLine) => a.chart_code.localeCompare(b.chart_code));
    bump(id, 'line', 'create', 'chart_code', null, node.code);
    return line;
  }),
  updateLine: (id, lid, body) => mocked(() => {
    deny('budget.edit_draft'); draftOnly(id);
    const l = snap(id).budget.lines.find((x: BudgetLine) => x.id === lid);
    if (!l) throw new ApiError(404, 'ردیف یافت نشد');
    if ('amount_proposed' in body && l.driver && l.driver.method !== 'manual') {
      throw new ApiError(409, `مبلغ این ردیف از محرک «${l.driver.method}» می‌آید`);
    }
    for (const [k, v] of Object.entries(body)) {
      if (k === 'driver') { l.driver = v ? { ...(v as any), result: l.driver?.result ?? null, computed_at: l.driver?.computed_at ?? null } : null; continue; }
      bump(id, 'line', 'update', k, (l as any)[k], v);
      (l as any)[k] = v;
    }
    return l;
  }),
  deleteLine: (id, lid) => mocked(() => { draftOnly(id); snap(id).budget.lines = snap(id).budget.lines.filter((l: BudgetLine) => l.id !== lid); bump(id, 'line', 'delete'); }),
  computeLine: (id, lid) => mocked(() => {
    draftOnly(id);
    const l = snap(id).budget.lines.find((x: BudgetLine) => x.id === lid);
    if (!l?.driver) throw new ApiError(409, 'این ردیف محرک ندارد');
    return { amount_proposed: l.amount_proposed, result: l.driver.result };
  }),
  computeAll: (id) => mocked(() => { draftOnly(id); bump(id, 'budget', 'compute'); return { computed: {}, errors: [] }; }),
  validate: (id) => mocked(() => {
    const s = snap(id);
    const sum = (k: string) => s.budget.lines.filter((l: BudgetLine) => l.kind === k && l.is_cash)
      .reduce((a: number, l: BudgetLine) => a + Number((locked(id) ? l.amount_current : l.amount_proposed) ?? 0), 0);
    const gap = sum('source') - sum('use');
    const v = s.validation;
    const b01 = v.results.find((r: any) => r.code === 'B01');
    if (b01) b01.status = Math.abs(gap) <= 1 ? 'pass' : 'fail';
    v.balance_gap = String(gap);
    v.blocking = v.results.filter((r: any) => r.severity === 'error' && r.status !== 'pass' && r.status !== 'na').map((r: any) => r.code);
    v.can_submit = v.blocking.length === 0;
    v.totals = { ...v.totals, total_sources: String(sum('source')), total_uses: String(sum('use')) };
    return v;
  }),
  transition: (id, action, body = {}) => mocked(() => {
    const b = snap(id).budget;
    const need: Record<string, string> = { submit: 'budget.submit', review: 'budget.review', return: 'budget.review', approve: 'budget.approve', execute: 'budget.submit' };
    deny(need[action]);
    const next: Record<string, [string[], string]> = {
      submit: [['draft', 'returned'], 'submitted'], review: [['submitted'], 'in_review'],
      return: [['submitted', 'in_review'], 'returned'], approve: [['submitted', 'in_review'], 'approved'], execute: [['approved'], 'in_execution'],
    };
    const [from, to] = next[action];
    if (!from.includes(b.status)) throw new ApiError(409, 'این گذار از وضعیت فعلی ممکن نیست');
    if (action === 'submit' && !snap(id).validation.can_submit) throw new ApiError(422, 'قواعد «خطا» رد شده‌اند؛ تقدیم بسته است');
    const flowState = (b.review_flow as ReviewFlow | null | undefined)?.state;
    if ((action === 'review' || action === 'return') && flowState === 'in_progress') {
      throw new ApiError(409, 'این لایحه خط نظارت دارد؛ تصمیم از مراحل خط نظارت گرفته می‌شود');
    }
    if (action === 'approve' && b.review_flow && flowState !== 'approved') throw new ApiError(409, 'مراحل خط نظارت هنوز کامل نشده است');
    if (action === 'submit') {
      b.review_flow = flowState === 'revision' ? RF.resubmit(b.review_flow) : (() => {
        const pipe = RF.matchPipeline(pipes(), mockCtx(id));
        return pipe ? RF.buildFlow(pipe, new Date().toISOString()) : null;
      })();
    }
    if (action === 'return' && !String(body.comment ?? '').trim()) throw new ApiError(422, 'برگشت بدون نظر ثبت‌شده ممکن نیست');
    if (action === 'approve') {
      const ref = (body.approval_ref ?? {}) as Record<string, string>;
      if (!ref.number || !ref.date || !ref.file_ref) throw new ApiError(422, 'شماره، تاریخ و فایل مصوبه لازم است');
      b.approval_ref = ref;
      for (const l of b.lines) { l.amount_approved = l.amount_proposed; l.amount_current = l.amount_proposed; }
    }
    const me = state.data.me[getMockPersona()];
    b.review_log.push({ at: new Date().toISOString(), by: me.user_id, by_name: me.full_name, action, comment: (body.comment as string) ?? null });
    b.status = to; b.is_locked = locked(id);
    bump(id, 'budget', action, 'status', from[0], to);
    return b;
  }),

  pipelines: () => mocked(() => ({ items: pipes().slice().sort((a, b) => a.priority - b.priority), can_manage: can('budget.manage') })),
  savePipeline: (body, id) => mocked(() => {
    deny('budget.manage');
    const name = String(body.name ?? '').trim();
    if (!name) throw new ApiError(422, 'نام خط نظارت لازم است');
    if (!body.stages?.length) throw new ApiError(422, 'خط نظارت دست‌کم یک مرحله لازم دارد');
    const members = new Map(state.data.members.map((m: Member) => [m.user_id, m.role]));
    const stages = body.stages.map((st, i) => {
      const n = RF.normalizeStage(st, i);
      if (n.reviewerUserIds.some((u) => !members.has(u) || members.get(u) === 'viewer')) {
        throw new ApiError(422, `بازبین مرحلهٔ «${n.name}» عضو فعال بودجهٔ سازمان نیست`);
      }
      if (!n.reviewerUserIds.length && !n.role) n.role = RF.DEFAULT_STAGE_ROLE;
      return n;
    });
    const f = body.filter ?? { fiscalYears: [], creatorUserIds: [], minAmount: null, maxAmount: null };
    if (f.minAmount != null && f.maxAmount != null && +f.minAmount > +f.maxAmount) throw new ApiError(422, 'کمینهٔ مبلغ از بیشینه بیشتر است');
    const list = pipes();
    const old = id ? list.find((x) => x.id === id) : undefined;
    if (id && !old) throw new ApiError(404, 'خط نظارت یافت نشد');
    const now = new Date().toISOString();
    const rec: BudgetPipeline = {
      id: id ?? `bp-${Date.now()}`, name, description: String(body.description ?? ''), isActive: body.isActive !== false,
      isDefault: !!body.isDefault, priority: Number(body.priority) || 100, stages,
      filter: { fiscalYears: (f.fiscalYears ?? []).map(Number), creatorUserIds: f.creatorUserIds ?? [], minAmount: f.minAmount ?? null, maxAmount: f.maxAmount ?? null },
      rowVersion: (old?.rowVersion ?? 0) + 1, createdAt: old?.createdAt ?? now, updatedAt: now,
    };
    if (rec.isDefault) for (const x of list) if (x.id !== rec.id) x.isDefault = false;
    state.data.pipelines = old ? list.map((x) => (x.id === rec.id ? rec : x)) : [...list, rec];
    return rec;
  }),
  deletePipeline: (id) => mocked(() => { deny('budget.manage'); state.data.pipelines = pipes().filter((x) => x.id !== id); }),
  flow: (id) => mocked(() => {
    const b = snap(id).budget;
    const flow = (b.review_flow ?? null) as ReviewFlow | null;
    const me = state.data.me[getMockPersona()];
    const i = flow ? RF.currentIndex(flow.steps) : -1;
    const m = ['draft', 'returned'].includes(b.status) && flow?.state !== 'revision' ? RF.matchPipeline(pipes(), mockCtx(id)) : null;
    return {
      flow, matched: m ? { id: String(m.id), name: String(m.name), stages: (m.stages ?? []).length } : null,
      can_act: !!flow && flow.state === 'in_progress' && ['submitted', 'in_review'].includes(b.status) && i >= 0 && RF.canAct(flow.steps[i], me.user_id, me.budget_role),
    };
  }),
  flowInbox: () => mocked(() => {
    const me = state.data.me[getMockPersona()];
    return state.data.budgets.map((x: Budget) => state.data.snapshots[x.id]?.budget ?? x)
      .filter((b: Budget) => ['submitted', 'in_review'].includes(b.status) && b.review_flow?.state === 'in_progress')
      .flatMap((b: Budget) => {
        const f = b.review_flow as ReviewFlow;
        const i = RF.currentIndex(f.steps);
        if (i < 0 || !RF.canAct(f.steps[i], me.user_id, me.budget_role)) return [];
        return [{ ...b, stage: f.steps[i].name, stage_index: i + 1, stages: f.steps.length, pipeline: f.pipelineName }];
      });
  }),
  decideFlow: (id, decision, note) => mocked(() => {
    const b = snap(id).budget;
    if (!['submitted', 'in_review'].includes(b.status)) throw new ApiError(409, 'تصمیم مرحله فقط روی لایحهٔ تقدیم‌شده یا در بررسی');
    if (!b.review_flow) throw new ApiError(409, 'این لایحه خط نظارت ندارد؛ بررسی با گردش کلاسیک شوراست');
    const me = state.data.me[getMockPersona()];
    const flow = b.review_flow as ReviewFlow;
    const stage = flow.steps[RF.currentIndex(flow.steps)];
    try {
      b.review_flow = RF.decide(flow, decision, { userId: me.user_id, budgetRole: me.budget_role, actor: me.full_name, atISO: new Date().toISOString(), note });
    } catch (e) {
      throw new ApiError(e instanceof RF.FlowPermissionError ? 403 : 422, (e as Error).message);
    }
    const st = (b.review_flow as ReviewFlow).state;
    const from = b.status;
    if (st === 'rejected' || st === 'revision') b.status = 'returned';
    else if (b.status === 'submitted') b.status = 'in_review';
    b.review_log.push({ at: new Date().toISOString(), by: me.user_id, by_name: me.full_name, action: `flow_${decision}`, comment: note ?? null, stage: stage?.name });
    bump(id, 'budget', `flow_${decision}`, 'status', from, b.status);
    return b;
  }),

  projects: (id) => mocked(() => snap(id).projects),
  saveProject: (id, body, pid) => mocked(() => {
    draftOnly(id);
    const list = snap(id).projects;
    const p = pid ? list.find((x: Project) => x.id === pid) : null;
    if (p) { Object.assign(p, { title: body.title ?? p.title, location: body.location ?? p.location }); return p; }
    throw new ApiError(0, 'در نسخهٔ آفلاین متره حساب نمی‌شود؛ ساخت پروژهٔ تازه پس از اتصال به سرور ممکن است.');
  }),
  deleteProject: (id, pid) => mocked(() => { draftOnly(id); snap(id).projects = snap(id).projects.filter((p: Project) => p.id !== pid); }),
  setProgress: (id, pid, progress) => mocked(() => { const p = snap(id).projects.find((x: Project) => x.id === pid); p.progress_pct = String(progress); bump(id, 'project', 'progress'); return p; }),

  changes: (id) => mocked(() => snap(id).changes),
  createChange: (id, body) => mocked(() => {
    deny('budget.change_request');
    if (!['approved', 'in_execution'].includes(snap(id).budget.status)) throw new ApiError(409, 'تغییر میان‌سال فقط روی بودجهٔ مصوب یا در اجرا');
    const items = ((body.items as any[]) ?? []).map((it, i) => ({ id: `ci-${i}`, line_id: it.line_id ?? null, new_chart_code: it.new_chart_code ?? null, new_title: it.new_title ?? null, delta: String(it.delta) }));
    const sum = items.reduce((a, it) => a + Number(it.delta), 0);
    if (body.kind !== 'supplement' && sum !== 0) throw new ApiError(422, 'در جابه‌جایی و اصلاحیه جمع دلتاها باید صفر باشد');
    const c: Change = { id: `ch-${Date.now()}`, budget_id: id, number: snap(id).changes.length + 1, kind: body.kind as Change['kind'], status: 'pending',
      reason: String(body.reason ?? ''), approval_ref: null, needs_body_approval: body.kind !== 'transfer', created_by: null, decided_by: null,
      decided_at: null, created_at: new Date().toISOString(), checks: [], items };
    snap(id).changes.push(c);
    bump(id, 'change', 'create');
    return c;
  }),
  decideChange: (id, cid, body) => mocked(() => {
    const c = snap(id).changes.find((x: Change) => x.id === cid);
    if (c.status !== 'pending') throw new ApiError(409, 'این تغییر قبلاً تعیین تکلیف شده است');
    deny(c.needs_body_approval ? 'budget.approve' : 'budget.approve_transfer');
    c.status = body.decision === 'reject' ? 'rejected' : 'approved';
    if (c.status === 'approved') {
      for (const it of c.items) {
        const l = snap(id).budget.lines.find((x: BudgetLine) => x.id === it.line_id);
        if (l) l.amount_current = String(Number(l.amount_current ?? 0) + Number(it.delta));
      }
    }
    c.decided_at = new Date().toISOString();
    bump(id, 'change', c.status);
    return c;
  }),

  allotments: (id) => mocked(() => snap(id).allotments ?? []),
  postActuals: () => mocked(() => notInDemo()),
  uploadActuals: () => mocked(() => notInDemo()),
  monitor: (id, month) => mocked(() => {
    const m = snap(id).monitor;
    if (!m) throw new ApiError(409, 'پایش برای بودجهٔ مصوب است');
    const keys = Object.keys(m).map(Number).sort((a, b) => a - b);
    const k = month && m[String(month)] ? month : keys[keys.length - 1];
    return m[String(k)];
  }),
  alerts: (id) => mocked(() => snap(id).alerts ?? []),
  closing: (id) => mocked(() => { const c = snap(id).closing; if (!c) throw new ApiError(409, 'تفریغ برای بودجهٔ در اجرا است'); return { ...c, status: snap(id).budget.status }; }),
  closingNote: (id, lid, note) => mocked(() => {
    if (snap(id).budget.status !== 'closing') throw new ApiError(409, 'توضیح انحراف فقط در مرحلهٔ بستن ثبت می‌شود');
    const r = snap(id).closing.rows.find((x: any) => x.line_id === lid); r.note = note; r.note_missing = false;
    snap(id).closing.notes_missing = snap(id).closing.rows.filter((x: any) => x.note_missing).map((x: any) => x.chart_code);
  }),
  close: (id, body = {}, approve = false) => mocked(() => {
    const b = snap(id).budget;
    if (!approve) { deny('budget.submit'); if (b.status !== 'in_execution') throw new ApiError(409, 'فقط بودجهٔ در اجرا'); b.status = 'closing'; }
    else {
      deny('budget.approve');
      if (snap(id).closing.notes_missing.length) throw new ApiError(422, 'توضیح انحراف برای ردیف‌های بالای ±۱۰٪ الزامی است');
      const ref = (body.approval_ref ?? {}) as Record<string, string>;
      if (!ref.number || !ref.date) throw new ApiError(422, 'شماره و تاریخ مصوبهٔ تفریغ لازم است');
      b.status = 'closed';
    }
    bump(id, 'budget', approve ? 'close' : 'closing');
    return b;
  }),
  history: (id, entityId) => mocked(() => snap(id).history.filter((h: HistoryItem) => !entityId || h.entity_id === entityId)),
  compare: (id) => mocked(() => {
    const c = state.data.snapshots[id]?.compare;
    if (!c) return { years: [], current: null, rows: [] };
    return c;
  }),
  downloadCompare: async () => notInDemo(),
  downloadTemplate: async () => notInDemo(),
  downloadBackup: async () => notInDemo(),
  /* نسخهٔ آفلاین: برنامهٔ ماهانه از مبلغ مؤثر × الگوی فصلی هر ردیف (همان قاعدهٔ سرور)؛ عملکرد ماهانه در fixture نیست */
  timeline: (ids) => mocked(() => ids.map((id) => {
    const b = snap(id).budget as BudgetView;
    const locked = ['approved', 'in_execution', 'closing', 'closed'].includes(b.status);
    const kindOf = (code: string) => (state.data.chart.find((c: ChartNode) => c.code === code)?.kind ?? (code.startsWith('1') || code.startsWith('2') || code.startsWith('3') ? 'source' : 'use'));
    const plan = { source: Array(12).fill(0), use: Array(12).fill(0) };
    for (const l of b.lines) {
      const amt = Number(locked && l.amount_current != null ? l.amount_current : l.amount_proposed) || 0;
      const s = Array.isArray((l as any).seasonality) && (l as any).seasonality.length === 12 ? (l as any).seasonality.map(Number) : Array(12).fill(1);
      const tot = s.reduce((a: number, x: number) => a + x, 0) || 12;
      const k = kindOf(l.chart_code) as 'source' | 'use';
      s.forEach((x: number, i: number) => { plan[k][i] += (amt * x) / tot; });
    }
    const pad = (n: number) => String(n).padStart(2, '0');
    return {
      budget_id: b.id, fiscal_year: b.fiscal_year, title: b.title, status: b.status, has_actual: false,
      series: Array.from({ length: 12 }, (_, i) => ({ period: `${b.fiscal_year}-${pad(i + 1)}`, month: i + 1,
        plan_source: String(Math.round(plan.source[i])), plan_use: String(Math.round(plan.use[i])), actual_source: '0', actual_use: '0' })),
    };
  })),
  download: async () => notInDemo(),
  importTemplate: async () => notInDemo(),
};

/** آیا حالت نمایشی است؟ (در پوسته نوار «نمایشی» نشان داده می‌شود) */
export const budgetIsLive = DATA_MODE === 'api';
/* هر متد نمایشی پیش از اجرا دادهٔ نمایشی را بار می‌کند (حتی متدهایی که از mocked() نمی‌گذرند) */
const mockApiLazy = Object.fromEntries(Object.entries(mockApi).map(([k, v]) => [k,
  typeof v === 'function' ? async (...a: unknown[]) => { await loadFixture(); return (v as (...x: unknown[]) => unknown)(...a); } : v])) as unknown as BudgetApi;
export const budgetApi: BudgetApi = budgetIsLive ? liveApi : mockApiLazy;

/** پاک‌کردن کش آفلاین بودجه هنگام خروج — دادهٔ مالی نباید برای کاربر بعدی بماند. */
export function clearBudgetOfflineCache(): void {
  try { navigator.serviceWorker?.controller?.postMessage('CLEAR_BUDGET_CACHE'); } catch { /* بدون SW */ }
  versions.clear();
  setBudgetSupportOrg(null);
}

/* ════════════════════════════════════════════════════════
   گزارش‌ساز — موضوع‌های budget_* صفحهٔ «گزارش‌ها» (v1.4.0)
   ════════════════════════════════════════════════════════
   حالت api: همان قرارداد /reporting هسته روی سرویس بودجه (services/report_service.py).
   حالت mock: ردیف‌ها از همان دادهٔ نمایشی این فایل ساخته می‌شوند و موتور محلی lib/reports جمع می‌زند. */
export const budgetReporting = {
  subjects: () => api.get<{ subjects: any[]; pdfOnServer: boolean }>(`${B}/reporting/subjects`),
  run: (body: Record<string, unknown>) => api.post<any>(`${B}/reporting/run`, body),
  export: async (body: Record<string, unknown>): Promise<Blob> => {
    const at = await ensureAccessToken();
    const res = await fetch(budgetUrl('/reporting/export'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Lang': formatLang(), ...supportHeaders(), ...(at ? { Authorization: `Bearer ${at}` } : {}) },
      body: JSON.stringify(body),
    });
    if (!res.ok) {
      let detail: unknown = null;
      try { detail = (await res.json())?.detail; } catch { /* بدنهٔ غیر JSON */ }
      if (res.status === 402) signalUsage();
      throw new ApiError(res.status, detail);
    }
    signalUsage();
    return res.blob();
  },
  /* v1.5 — گزارش ذخیره‌شده و زمان‌بندی‌شدهٔ بودجه (BUD-RPT-02) */
  saved: {
    list: () => api.get<{ items: any[] }>(`${B}/reporting/saved`),
    create: (body: Record<string, unknown>) => api.post<any>(`${B}/reporting/saved`, body),
    update: (id: string, body: Record<string, unknown>) => api.patch<any>(`${B}/reporting/saved/${id}`, body),
    remove: (id: string) => api.del<void>(`${B}/reporting/saved/${id}`),
    run: async (id: string) => { const r = await api.post<any>(`${B}/reporting/saved/${id}/run`); signalUsage(); return r; },
  },
  runs: {
    list: () => api.get<{ items: any[] }>(`${B}/reporting/runs`),
    download: async (id: string): Promise<Blob> => {
      const at = await ensureAccessToken();
      const res = await fetch(budgetUrl(`/reporting/runs/${id}/download`), {
        headers: { 'X-Lang': formatLang(), ...supportHeaders(), ...(at ? { Authorization: `Bearer ${at}` } : {}) },
      });
      if (!res.ok) throw new ApiError(res.status, null);
      return res.blob();
    },
  },
};

const R_STATUS: Record<string, string> = { draft: 'پیش‌نویس', submitted: 'تقدیم‌شده', in_review: 'در بررسی', approved: 'مصوب',
  in_execution: 'در اجرا', closing: 'در حال بستن', closed: 'بسته', returned: 'برگشتی' };
const R_KIND: Record<string, string> = { source: 'منابع', use: 'مصارف' };
const R_CLASS: Record<string, string> = { opex: 'هزینه‌ای (جاری)', capex: 'تملک دارایی (عمرانی)', financial: 'مالی' };
const R_ACTION: Record<string, string> = { submit: 'تقدیم', review: 'شروع بررسی', return: 'برگشت برای اصلاح', approve: 'تصویب',
  execute: 'شروع اجرا', flow_approve: 'تأیید مرحله', flow_revise: 'درخواست اصلاح (خط نظارت)', flow_reject: 'رد (خط نظارت)', closing: 'شروع تفریغ', closed: 'تصویب تفریغ و بستن' };
const LOCKED = ['approved', 'in_execution', 'closing', 'closed'];

/** فقط حالت mock — ردیف‌های آمادهٔ یک موضوع بودجه برای موتور محلی گزارش. */
export async function budgetReportRows(subject: string): Promise<Record<string, unknown>[]> {
  const list = await budgetApi.budgets();
  const views = await Promise.all(list.map((b) => budgetApi.budget(b.id).catch(() => null)));
  const out: Record<string, unknown>[] = [];
  const title = (b: Budget) => `${b.title || 'بودجه'} — ${b.fiscal_year} (نسخهٔ ${b.version_no})`;
  for (const v of views) {
    if (!v) continue;
    const eff = (l: BudgetLine) => Number((LOCKED.includes(v.status) && l.amount_current != null ? l.amount_current : l.amount_proposed) ?? 0);
    if (subject === 'budget_budgets') {
      const src = v.lines.filter((l) => l.kind === 'source').reduce((a, l) => a + eff(l), 0);
      const use = v.lines.filter((l) => l.kind === 'use').reduce((a, l) => a + eff(l), 0);
      out.push({ title: v.title || 'بودجه', fiscal_year: String(v.fiscal_year), version_no: v.version_no, status: R_STATUS[v.status] ?? v.status,
        pipeline: v.review_flow?.pipelineName ?? 'گردش کلاسیک', lines: v.lines.length, total_sources: src, total_uses: use, balance: src - use,
        submitted_at: v.submitted_at, approved_at: v.approved_at, created_at: v.created_at });
    } else if (subject === 'budget_lines' || subject === 'budget_execution') {
      if (subject === 'budget_execution' && !LOCKED.includes(v.status)) continue;
      for (const l of v.lines) {
        const base = { budget: title(v), fiscal_year: String(v.fiscal_year), chart_code: l.chart_code, title: l.title, kind: R_KIND[l.kind ?? ''] ?? '—' };
        out.push(subject === 'budget_lines'
          ? { ...base, status: R_STATUS[v.status] ?? v.status, class: R_CLASS[l.class ?? ''] ?? '—', section: l.chart_code.split('.')[0],
            amount_proposed: Number(l.amount_proposed ?? 0), amount_approved: l.amount_approved == null ? null : Number(l.amount_approved),
            amount_current: l.amount_current == null ? null : Number(l.amount_current), created_at: v.created_at }
          : { ...base, amount_current: Number(l.amount_current ?? 0), committed: null, actual: null, realization: null,
            remaining: Number(l.amount_current ?? 0), approved_at: v.approved_at });
      }
    } else if (subject === 'budget_reviews') {
      for (const e of v.review_log ?? []) {
        out.push({ budget: title(v), fiscal_year: String(v.fiscal_year), action: R_ACTION[e.action] ?? e.action, by: e.by_name || '—',
          stage: (e as any).stage ?? '', pipeline: (e as any).pipeline ?? v.review_flow?.pipelineName ?? '', comment: e.comment ?? '', at: e.at });
      }
    } else if (subject === 'budget_changes') {
      for (const c of await budgetApi.changes(v.id).catch(() => [] as Change[])) {
        out.push({ budget: title(v), number: c.number, kind: ({ amendment: 'اصلاحیه', supplement: 'متمم', transfer: 'جابه‌جایی' } as Record<string, string>)[c.kind] ?? c.kind,
          status: c.status, reason: c.reason, items: c.items.length,
          amount: c.items.reduce((a, it) => a + Math.max(0, Number(it.delta)), 0), created_at: c.created_at, decided_at: c.decided_at });
      }
    } else if (subject === 'budget_projects') {
      for (const p of await budgetApi.projects(v.id).catch(() => [] as Project[])) {
        const line = v.lines.find((l) => l.id === (p as any).line_id);
        out.push({ budget: title(v), fiscal_year: String(v.fiscal_year), title: p.title, chart_code: line?.chart_code ?? '—',
          pattern: (p as any).pattern, duration: (p as any).duration_months, total_cost: Number((p as any).total_cost ?? 0),
          year_cost: Number(((p as any).cost_by_year ?? {})[String(v.fiscal_year)] ?? 0) || null,
          progress: Math.round(Number((p as any).progress_pct ?? 0) * 1000) / 10, continuing: !!(p as any).is_continuing, created_at: v.created_at });
      }
    }
  }
  return out;
}
