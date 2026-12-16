'use client';
/* کورتکس پلاس — همگام‌سازی فضای کاری کنسول با سرور (فقط DATA_MODE=api).

   ══ چرا ══
   طرح‌ها، نظرات، ناظران، سطل زباله، خطوط نظارت و گردش‌کار تا نسخهٔ ۱.۰ فقط در
   localStorage همین مرورگر بودند. نتیجه در حالت api: مدیر سازمان «طرح‌های نمونهٔ دمو»
   را می‌دید، طرحی که می‌ساخت روی سرور نبود، و همکارش روی دستگاه دیگر هیچ‌چیز نمی‌دید.

   ══ الگو ══
   صفحه‌ها همان `commit` همیشگی را صدا می‌زنند (دمو مرجع رفتار است و کد صفحه‌ها دست
   نمی‌خورد). این ماژول:
     ۱. pull: پس از ورود، کل فضای سازمان را از سرور می‌خواند (یک درخواست /proposals/bundle
        + گردش‌کارها + پیکربندی) و جای دادهٔ محلیِ همان سازمان می‌نشاند. شناسه‌ها همه
        شناسهٔ سرورند؛ نشست هم به شناسهٔ سرور برمی‌گردد (نه «قرینهٔ محلی» دمو).
     ۲. push: هر commit را با آخرین تصویر همگام مقایسه می‌کند و تفاوتِ مجموعه‌های پیگیری‌شده
        را به API می‌فرستد؛ پس از هر دسته دوباره pull می‌کند تا عدد سرور (KPI، نسخه، شناسه)
        مرجع بماند. خطای سرور = پیام + بازگشت به وضعیت سرور (pull) — دادهٔ محلیِ رد‌شده نمی‌ماند.
   تصمیم‌های گردش‌کار diff نیستند؛ از lib/proposals/actions.ts مستقیم به سرور می‌روند. */
import { ApiError, DATA_MODE, api } from './client';
import { rollbackTarget } from '@/lib/async';
import { useAppStore, type Session } from '@/lib/store/app-store';
import type { DB } from '@/lib/store/db';
import { toJalali } from '@/lib/format';
import { STATUS_FA, type FlowStep, type Workflow } from '@/lib/proposals/review-flow';

export const syncIsLive = DATA_MODE === 'api';
export const SYNC_EVENT = 'qortex:workspace-sync';

type Rec = Record<string, any>;
interface Bundle {
  proposals: Rec[]; trash: Rec[]; comments: Record<string, Rec[]>; versions: Record<string, Rec[]>;
  observers: Record<string, Rec[]>; org: { id: string; name: string } | null;
  members: { id: string; full_name: string; email: string; role: string; is_active: boolean }[];
}
const DOC_KEYS = ['reviewPipelines', 'validationRules', 'orgValidationOverrides'] as const;
type DocKey = typeof DOC_KEYS[number];

const state = {
  ready: false,
  applying: false,
  orgId: null as string | null,
  last: null as Snapshot | null,
  docVersion: {} as Record<string, number>,
  queue: Promise.resolve() as Promise<unknown>,
  pulling: null as Promise<void> | null,
};

interface Snapshot { proposals: Rec[]; trash: Rec[]; comments: Rec[]; observers: Rec[]; pipelines: Rec[]; rules: unknown; overrides: unknown; readIds: string[] }
const J = (x: unknown) => JSON.stringify(x ?? null);

function snapshot(db: DB, orgId: string): Snapshot {
  const mine = (xs: Rec[] | undefined) => (xs ?? []).filter((p) => p.orgId === orgId);
  const pids = new Set([...mine(db.proposals), ...mine(db.trashedProposals)].map((p) => p.id));
  return {
    proposals: structuredClone(mine(db.proposals)),
    trash: structuredClone(mine(db.trashedProposals)),
    comments: structuredClone((db.proposalComments ?? []).filter((c: Rec) => pids.has(c.proposalId))),
    observers: structuredClone((db.proposalObservers ?? []).filter((o: Rec) => pids.has(o.proposalId))),
    pipelines: structuredClone(mine(db.reviewPipelines)),
    rules: structuredClone(db.validationRules ?? null),
    overrides: structuredClone(db.orgValidationOverrides?.[orgId] ?? null),
    readIds: (db.notifications ?? []).filter((n: Rec) => n.read && n.server).map((n: Rec) => n.id),
  };
}

const notify = (detail: Rec) => { try { window.dispatchEvent(new CustomEvent(SYNC_EVENT, { detail })); } catch { /* SSR */ } };
export const errText = (e: unknown) => (e instanceof ApiError ? e.message : e instanceof Error ? e.message : String(e));

/* ── سرور → محلی ─────────────────────────────────────────── */
/* IRR و سربه‌سر می‌توانند «تعریف‌نشده» باشند (null از موتور). ?? 0 آن را به ۰ تبدیل می‌کرد که یعنی
   «سربه‌سر از ابتدا» یا «بازده صفر» — نمایش غلط. null می‌ماند تا UI «—» نشان دهد. */
function kpiOrNull(kpi: Rec | undefined, qx: Rec, k: 'irr' | 'bep'): number | null {
  if (kpi && k in kpi) return kpi[k] ?? null;
  return qx[k] ?? null;
}

function toLocal(c: Rec, orgId: string): Rec {
  const ext = c.extended_sections ?? {};
  const qx = { ...(ext.qx ?? {}) };
  return {
    ...qx,
    id: c.id, orgId, title: c.title,
    status: STATUS_FA[c.status] ?? c.status,
    npv: c.kpi?.npv ?? qx.npv ?? 0, irr: kpiOrNull(c.kpi, qx, 'irr'), bep: kpiOrNull(c.kpi, qx, 'bep'), invest: c.kpi?.invest ?? qx.invest ?? 0,
    updated: c.updated_at ? toJalali(c.updated_at) : qx.updated, updatedAtISO: c.updated_at,
    createdBy: c.created_by, wizard: ext.wizard ?? qx.wizard, serverVersion: c.version,
    ...(c.deleted_at ? { deletedAtISO: c.deleted_at, deletedBy: c.deleted_by, deleteReason: c.delete_reason } : {}),
  };
}

function historyText(h: Rec): { text: string; tone: 'success' | 'danger' | 'accent'; atISO?: string; code?: string; actor?: string; comment?: string | null } {
  const step = h.step_name ? `«${h.step_name}»` : '';
  const tail = h.comment ? `: «${h.comment}»` : '';
  const map: Record<string, [string, 'success' | 'danger' | 'accent']> = {
    submit: [`طرح توسط ${h.actor} برای بررسی ارسال شد${tail}`, 'accent'],
    resubmit: [`طرح پس از اصلاح، دوباره برای ${step} ارسال شد (${h.actor})`, 'accent'],
    approve: [`مرحله ${step} توسط ${h.actor} تأیید شد${tail}`, 'success'],
    reject: [`مرحله ${step} توسط ${h.actor} رد شد${tail}`, 'danger'],
    request_revision: [`برای ${step} توسط ${h.actor} اصلاح درخواست شد${tail}`, 'danger'],
  };
  const [text, tone] = map[h.code] ?? [`${h.action} — ${h.actor}${tail}`, 'accent'];
  return { text, tone, atISO: h.at, code: h.code, actor: h.actor, comment: h.comment };
}

function toWorkflow(w: Rec): Workflow {
  const steps: FlowStep[] = (w.steps ?? []).map((s: Rec) => ({
    name: s.name, role: s.role ?? s.role_required ?? null, reviewerUserIds: (s.reviewerUserIds ?? []).map(String),
    mode: s.mode === 'all' ? 'all' : 'any', canApprove: s.canApprove !== false, canReject: s.canReject !== false,
    canRequestRevision: s.canRequestRevision !== false, slaDays: s.slaDays ?? null,
    status: s.status, approvals: (s.approvals ?? []).map(String), decidedBy: s.decidedBy ?? null,
    decidedAtISO: s.decidedAtISO ?? null, note: s.note ?? null,
  }));
  const run = w.status === 'cancelled' ? 'revision' : w.status;
  return { pipelineName: w.pipeline_name, status: run, steps, history: [...(w.history ?? [])].reverse().map(historyText), canAct: !!w.can_act };
}

async function getDoc(key: DocKey): Promise<unknown> {
  const r = await api.get<{ data: unknown; version: number }>(`/workspace/${key}`);
  state.docVersion[key] = r.version;
  return r.data;
}

/** کل فضای کاری سازمان را از سرور می‌خواند و جای دادهٔ محلی می‌نشاند. */
export function pullWorkspace(): Promise<void> {
  if (!syncIsLive) return Promise.resolve();
  if (state.pulling) return state.pulling;
  state.pulling = (async () => {
    const session = useAppStore.getState().session;
    if (!session) return;
    notify({ phase: 'pulling' });
    try {
      const [bundle, wfs, pipelines, rules, overrides, alerts, fx] = await Promise.all([
        api.get<Bundle>('/proposals/bundle'),
        session.orgId ? api.get<Rec[]>('/workflow/').catch(() => [] as Rec[]) : Promise.resolve([] as Rec[]),
        session.orgId ? getDoc('reviewPipelines').catch(() => null) : Promise.resolve(null),
        getDoc('validationRules').catch(() => null),
        session.orgId ? getDoc('orgValidationOverrides').catch(() => null) : Promise.resolve(null),
        api.get<Rec[]>('/user-mgmt/alerts/me').catch(() => null),
        api.get<Rec>('/analytics/currency/rates').catch(() => null),
      ]);
      apply(session, bundle, wfs, pipelines, rules, overrides, alerts, fx);
      notify({ phase: 'ready' });
    } catch (e) {
      notify({ phase: 'error', message: errText(e) });
      throw e;
    } finally {
      state.pulling = null;
    }
  })();
  return state.pulling;
}

function apply(session: Session, b: Bundle, wfs: Rec[], pipelines: unknown, rules: unknown, overrides: unknown, alerts: Rec[] | null, fx: Rec | null) {
  const store = useAppStore.getState();
  const org = b.org;
  state.applying = true;
  try {
    /* نشست: در حالت api شناسهٔ «محلی» همان شناسهٔ سرور است — دادهٔ نمونهٔ دمو دیگر دامنه نیست */
    if (org && (session.localUserId !== session.userId || session.localOrgId !== org.id)) {
      store.setSession({ ...session, localUserId: session.userId, localOrgId: org.id });
    }
    store.commit((d) => {
      if (org) {
        const oid = org.id;
        d.orgs = [...(d.orgs ?? []).filter((o: Rec) => o.id !== oid), { id: oid, name: org.name, type: 'org', parent: null }];
        d.users = [
          ...(d.users ?? []).filter((u: Rec) => u.orgId !== oid && !b.members.some((m) => m.id === u.id)),
          ...b.members.map((m) => ({ id: m.id, name: m.full_name, email: m.email, role: m.role, orgId: oid, active: m.is_active, isActive: m.is_active })),
        ];
        d.memberships = [
          ...(d.memberships ?? []).filter((m: Rec) => !(m.userId === session.userId && m.orgId === oid)),
          { id: `ms-${session.userId}`, userId: session.userId, orgId: oid, orgRole: session.role, status: 'active' },
        ];
        const props = b.proposals.map((c) => toLocal(c, oid));
        const trash = b.trash.map((c) => toLocal(c, oid));
        const pids = new Set([...props, ...trash].map((p) => p.id));
        const nameOf = (id: string) => b.members.find((m) => m.id === id)?.full_name ?? '—';
        d.proposals = [...(d.proposals ?? []).filter((p: Rec) => p.orgId !== oid), ...props];
        d.trashedProposals = [...(d.trashedProposals ?? []).filter((p: Rec) => p.orgId !== oid), ...trash];
        d.proposalComments = [
          ...(d.proposalComments ?? []).filter((c: Rec) => !pids.has(c.proposalId)),
          ...Object.entries(b.comments).flatMap(([pid, cs]) => cs.map((c) => ({
            id: c.id, proposalId: pid, authorId: c.user_id, authorName: c.author_name ?? nameOf(c.user_id),
            content: c.content, createdAtISO: c.created_at,
          }))),
        ];
        d.proposalVersions = {
          ...Object.fromEntries(Object.entries(d.proposalVersions ?? {}).filter(([k]) => !pids.has(k))),
          ...Object.fromEntries(Object.entries(b.versions).map(([pid, vs]) => [pid, vs.map((v) => ({
            version: v.version_number, editedBy: v.changed_by_name ?? nameOf(v.changed_by), date: toJalali(v.created_at),
            summary: v.change_note ?? '—', npv: v.npv ?? null, irr: v.irr ?? null,
          }))])),
        };
        d.proposalObservers = [
          ...(d.proposalObservers ?? []).filter((o: Rec) => !pids.has(o.proposalId)),
          ...Object.entries(b.observers).flatMap(([pid, os]) => os.map((o) => ({
            id: o.id, proposalId: pid, contactEmail: o.contact_email, contactPhone: o.contact_phone, inviteCode: o.invite_code,
            status: o.status, userId: o.user_id ?? b.members.find((m) => m.email === o.contact_email)?.id ?? null,
            createdAtISO: o.created_at, invitedAtISO: o.created_at,
          }))),
        ];
        const wfMap: Record<string, Workflow> = {};
        for (const w of wfs) wfMap[w.proposal_id] = toWorkflow(w);
        /* فقط گردش‌کار طرح‌های همین سازمان — گردش‌کار نمونهٔ دمو (p1…) در حالت api معنا ندارد */
        d.workflowByProposal = wfMap;
        d.reviewPipelines = [
          ...(d.reviewPipelines ?? []).filter((p: Rec) => p.orgId !== oid),
          ...(Array.isArray(pipelines) ? pipelines : []).map((p: Rec) => ({ ...p, orgId: oid })),
        ];
        state.orgId = oid;
      }
      /* اعلان‌ها: از جدول alerts سرور (گردش‌کار، بودجه، تغییر نقش…) — نه اعلان‌های نمونهٔ دمو */
      if (Array.isArray(alerts)) {
        d.notifications = alerts.map((a) => ({
          id: a.id, server: true, type: a.alert_type, title: a.title, body: a.body, read: !!a.is_read,
          severity: String(a.severity ?? 'info').toUpperCase(), createdAtISO: a.created_at,
        }));
      }
      /* نرخ ارز از سرور (currency_service: نرخ API یا پیش‌فرض سرور) — برای «نمایش مبالغ بر حسب» در طرح
         و بودجه. در حالت api نرخ سرور مرجع است؛ عددهای نمونهٔ دمو جای آن را نمی‌گیرند. */
      if (fx && fx.rates && typeof fx.rates === 'object') {
        const list: Rec[] = [...(d.currencies ?? [])];
        for (const [code, r] of Object.entries(fx.rates as Record<string, Rec>)) {
          const rate = Number(r?.rate);
          if (!(rate > 0)) continue;
          const i = list.findIndex((c) => c.code === code);
          if (i < 0) list.push({ code, name: r.label ?? code, rialRate: Math.round(rate), source: 'سرور', updatedAtISO: fx.updated_at });
          else list[i] = { ...list[i], rialRate: Math.round(rate), source: 'سرور', updatedAtISO: fx.updated_at };
        }
        d.currencies = list;
      }
      if (Array.isArray(rules)) d.validationRules = rules;
      if (state.orgId && overrides && typeof overrides === 'object') d.orgValidationOverrides = { ...(d.orgValidationOverrides ?? {}), [state.orgId]: overrides };
    });
    const db = useAppStore.getState().db;
    state.last = snapshot(db, state.orgId ?? '__no_org__');
    state.ready = true;
  } finally {
    state.applying = false;
  }
}

/* ── محلی → سرور ─────────────────────────────────────────── */
const SKIP_FIELDS = new Set(['id', 'orgId', 'wizard', 'npv', 'irr', 'bep', 'invest', 'updated', 'updatedAtISO', 'serverVersion', 'status', 'createdBy', 'deletedAtISO', 'deletedBy', 'deleteReason']);
function proposalBody(p: Rec, withId: boolean): Rec {
  const qx: Rec = {};
  for (const [k, v] of Object.entries(p)) if (!SKIP_FIELDS.has(k)) qx[k] = v;
  /* عدد مرورگر فقط برای مقایسه نگه داشته می‌شود؛ سرور خودش از روی ویزارد حساب می‌کند */
  Object.assign(qx, { npv: p.npv, irr: p.irr, bep: p.bep, invest: p.invest, projectType: p.wizard?.general?.projectType ?? p.projectType ?? null });
  let title = String(p.title ?? '').trim() || 'طرح بدون عنوان';
  if (title.length < 3) title = `طرح ${title}`;
  return {
    ...(withId ? { id: p.id } : {}),
    title: title.slice(0, 300),
    company_name: p.wizard?.applicant?.companyName ?? p.wizard?.applicant?.name ?? undefined,
    industry: p.wizard?.general?.industry ?? undefined,
    extended_sections: { wizard: p.wizard ?? null, qx },
  };
}
const sameProposal = (a: Rec, b: Rec) => J(proposalBody(a, false)) === J(proposalBody(b, false));

type Op = () => Promise<unknown>;
function diff(prev: Snapshot, next: Snapshot, db: DB): Op[] {
  const ops: Op[] = [];
  const byId = (xs: Rec[]) => new Map(xs.map((x) => [x.id, x]));
  const P0 = byId(prev.proposals); const P1 = byId(next.proposals);
  const T0 = byId(prev.trash); const T1 = byId(next.trash);

  for (const [id, p] of P1) {
    const old = P0.get(id);
    if (!old && T0.has(id)) ops.push(() => api.post(`/proposals/${id}/restore`));
    else if (!old) ops.push(() => api.post('/proposals/', proposalBody(p, true)));
    else if (!sameProposal(old, p)) ops.push(() => api.put(`/proposals/${id}`, { ...proposalBody(p, false), change_note: p.changeNote || 'ویرایش طرح' }));
  }
  for (const [id, p] of P0) {
    if (P1.has(id)) continue;
    if (T1.has(id)) {
      const reason = T1.get(id)?.deleteReason || 'حذف از فهرست طرح‌ها';
      /* سطل زباله قابلیت پلن است؛ اگر نبود، حذف نرم ساده (سهمیه آزاد می‌شود) */
      ops.push(() => api.post(`/proposals/${id}/trash`, { reason }).catch((e) => {
        if (e instanceof ApiError && (e.status === 402 || e.status === 403)) return api.del(`/proposals/${id}`);
        throw e;
      }));
    } else ops.push(() => api.del(`/proposals/${id}`));
    void p;
  }
  for (const [id] of T0) {
    if (!T1.has(id) && !P1.has(id)) {
      ops.push(() => api.del(`/proposals/${id}/purge`).catch((e) => {
        if (e instanceof ApiError && e.status === 403) {
          /* سیاست سازمان: پاک‌سازی نهایی با تأیید سوپرادمین — درخواست ثبت می‌شود و طرح در سطل می‌ماند */
          return api.post(`/proposals/${id}/purge-request`, { reason: 'درخواست پاک‌سازی از سطل زباله' })
            .then(() => 'پاک‌سازی نهایی در این سازمان به تأیید مدیر پلتفرم نیاز دارد — درخواست ثبت شد و طرح تا تأیید در سطل زباله می‌ماند.');
        }
        throw e;
      }));
    }
  }
  const C0 = new Set(prev.comments.map((c) => c.id));
  for (const c of next.comments) if (!C0.has(c.id)) ops.push(() => api.post(`/proposals/${c.proposalId}/comments`, { content: c.content }));

  const O0 = byId(prev.observers); const O1 = byId(next.observers);
  for (const [id, o] of O1) {
    if (O0.has(id)) continue;
    const email = o.contactEmail ?? (db.users ?? []).find((u: Rec) => u.id === o.userId)?.email;
    ops.push(() => api.post(`/observers/proposals/${o.proposalId}/invite`, { contact_email: email ?? null, contact_phone: o.contactPhone ?? null }));
  }
  for (const [id] of O0) if (!O1.has(id)) ops.push(() => api.post(`/observers/${id}/revoke`));

  if (J(prev.pipelines) !== J(next.pipelines)) {
    const data = next.pipelines.map(({ orgId: _o, ...rest }) => rest);
    ops.push(() => putDoc('reviewPipelines', data));
  }
  const R0 = new Set(prev.readIds);
  for (const id of next.readIds) if (!R0.has(id)) ops.push(() => api.patch(`/user-mgmt/alerts/${id}/read`));
  if (J(prev.rules) !== J(next.rules)) ops.push(() => putDoc('validationRules', next.rules));
  if (J(prev.overrides) !== J(next.overrides)) ops.push(() => putDoc('orgValidationOverrides', next.overrides));
  return ops;
}

async function putDoc(key: DocKey, data: unknown) {
  const r = await api.put<{ version: number }>(`/workspace/${key}`, { data, version: state.docVersion[key] ?? 0 });
  state.docVersion[key] = r.version;
}

export { rollbackTarget };  // FE-SYNC-04 — منطق خالص در lib/async.ts (آزمون: tests/async.test.mjs)

function onChange(db: DB, prevDb?: DB) {
  if (!state.ready || state.applying || !state.last) return;
  const next = snapshot(db, state.orgId ?? '__no_org__');
  const ops = diff(state.last, next, db);
  const lastBefore = state.last;
  state.last = next;
  if (!ops.length) return;
  state.queue = state.queue.then(async () => {
    notify({ phase: 'saving' });
    let failed: unknown = null;
    for (const op of ops) {
      try {
        const r = await op();
        if (typeof r === 'string') useAppStore.getState().toast(r, 'info');
      } catch (e) { failed = e; break; }
    }
    if (failed) {
      const back = prevDb ? rollbackTarget(useAppStore.getState().db, db, prevDb) : null;
      if (back) {
        state.applying = true;
        try { useAppStore.setState({ db: back }); state.last = lastBefore; } finally { state.applying = false; }
      }
      useAppStore.getState().toast(`ذخیره روی سرور ناموفق بود: ${errText(failed)}`, 'error');
      notify({ phase: 'error', message: errText(failed) });
    }
    await pullWorkspace().catch(() => { /* پیام از قبل داده شد */ });
  });
}

let started = false;
/** یک‌بار پس از ورود (AppShell). در حالت mock کاری نمی‌کند. */
export function startWorkspaceSync(): void {
  if (!syncIsLive || started || typeof window === 'undefined') return;
  started = true;
  useAppStore.subscribe((s, prev) => { if (s.db !== prev.db) onChange(s.db, prev.db); });
}

/** پس از خروج: دادهٔ سازمان قبلی نباید به نشست بعدی برسد */
export function resetWorkspaceSync(): void {
  state.ready = false; state.last = null; state.orgId = null; state.docVersion = {};
}

/** صبر تا صفِ ارسال خالی شود — برای اقداماتی که بلافاصله به نتیجهٔ سرور نیاز دارند */
export const flushWorkspace = () => state.queue;
export const workspaceReady = () => state.ready;

/* برای آزمون واحد */
export const __test = { proposalBody, diff, snapshot, toLocal, toWorkflow };
