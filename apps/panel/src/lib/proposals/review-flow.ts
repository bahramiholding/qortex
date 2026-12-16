/* کورتکس پلاس — منطقِ خالصِ خط نظارت و تصمیم مرحله‌ای.
   همتای سرور: apps/api/app/services/review_flow.py — هر قاعده‌ای اینجا عوض شود، آنجا هم.
   حالت api: سرور تصمیم می‌گیرد و این فقط برای نمایش (حق تصمیم، مرحلهٔ جاری) است.
   حالت mock: همین توابع گردش‌کار محلی را می‌سازند و جلو می‌برند. */

export type StepStatus = 'pending' | 'idle' | 'approved' | 'rejected' | 'revise';
export type RunStatus = 'in_progress' | 'approved' | 'rejected' | 'revision';
export interface FlowStep {
  name: string; role?: string | null; reviewerUserIds: string[]; mode: 'any' | 'all';
  canApprove: boolean; canReject: boolean; canRequestRevision: boolean; slaDays?: number | null;
  status: StepStatus; approvals: string[]; decidedBy: string | null; decidedAtISO: string | null; note: string | null;
}
export interface FlowHistory { text: string; tone: 'success' | 'danger' | 'accent'; atISO?: string; code?: string; actor?: string; comment?: string | null }
export interface Workflow { pipelineId?: string | null; pipelineName: string; status: RunStatus; steps: FlowStep[]; history: FlowHistory[]; canAct?: boolean }
export interface Pipeline {
  id: string; orgId?: string; name: string; isActive?: boolean; isDefault?: boolean; priority?: number;
  filter?: { projectTypes?: string[]; creatorUserIds?: string[]; minInvest?: number | string; maxInvest?: number | string };
  stages?: { name?: string; role?: string; reviewerUserIds?: string[]; mode?: string; canApprove?: boolean; canReject?: boolean; canRequestRevision?: boolean; slaDays?: number | null }[];
}

export const ROLE_RANK: Record<string, number> = { super_admin: 99, org_admin: 3, project_manager: 2, analyst: 1, viewer: 0 };
export const DEFAULT_PIPELINE_NAME = 'مسیر پیش‌فرض (نقش‌محور)';
export const DEFAULT_ROLE_STEPS = [
  { name: 'بررسی فنی', role: 'analyst' },
  { name: 'بررسی مالی', role: 'project_manager' },
  { name: 'تأیید نهایی', role: 'org_admin' },
];

const num = (v: unknown): number | null => (v === '' || v == null || Number.isNaN(Number(v)) ? null : Number(v));

export function matchPipeline(pipelines: Pipeline[], p: { projectType?: string | null; createdBy?: string | null; invest?: number | null }): Pipeline | null {
  const active = pipelines.filter((x) => x.isActive !== false).sort((a, b) => (num(a.priority) ?? 100) - (num(b.priority) ?? 100));
  const invest = num(p.invest) ?? 0;
  for (const x of active) {
    const f = x.filter ?? {};
    if ((f.projectTypes ?? []).length && !(f.projectTypes ?? []).includes(String(p.projectType ?? ''))) continue;
    if ((f.creatorUserIds ?? []).length && !(f.creatorUserIds ?? []).includes(String(p.createdBy ?? ''))) continue;
    const lo = num(f.minInvest); const hi = num(f.maxInvest);
    if (lo != null && invest < lo) continue;
    if (hi != null && invest > hi) continue;
    return x;
  }
  return active.find((x) => x.isDefault) ?? null;
}

export function buildSteps(pipeline: Pipeline | null): { name: string; steps: FlowStep[] } {
  const base = (pipeline?.stages?.length ? pipeline.stages.map((s) => ({
    name: s.name || 'مرحله', role: s.role ?? null, reviewerUserIds: (s.reviewerUserIds ?? []).map(String),
    mode: (s.mode === 'all' ? 'all' : 'any') as 'any' | 'all',
    canApprove: s.canApprove !== false, canReject: s.canReject !== false, canRequestRevision: s.canRequestRevision !== false,
    slaDays: s.slaDays ?? null,
  })) : DEFAULT_ROLE_STEPS.map((s) => ({ ...s, reviewerUserIds: [] as string[], mode: 'any' as const, canApprove: true, canReject: true, canRequestRevision: true, slaDays: null })));
  return {
    name: pipeline?.stages?.length ? (pipeline.name || DEFAULT_PIPELINE_NAME) : DEFAULT_PIPELINE_NAME,
    steps: base.map((s, i) => ({ ...s, status: (i === 0 ? 'pending' : 'idle') as StepStatus, approvals: [], decidedBy: null, decidedAtISO: null, note: null })),
  };
}

export const currentIndex = (steps: FlowStep[]) => steps.findIndex((s) => s.status === 'pending' || s.status === 'revise');

export function canAct(step: FlowStep | undefined, userId: string, role: string): boolean {
  if (!step) return false;
  const reviewers = (step.reviewerUserIds ?? []).map(String);
  if (reviewers.length) return reviewers.includes(String(userId)) && !(step.approvals ?? []).map(String).includes(String(userId));
  return (ROLE_RANK[role] ?? 0) >= (ROLE_RANK[step.role || 'org_admin'] ?? 99);
}

export class FlowError extends Error {}

export function decide(steps: FlowStep[], decision: 'approve' | 'reject' | 'revise',
  o: { userId: string; role: string; actor: string; atISO: string; note?: string | null }): { steps: FlowStep[]; run: RunStatus } {
  const out = steps.map((s) => ({ ...s, approvals: [...(s.approvals ?? [])] }));
  const i = currentIndex(out);
  if (i < 0 || out[i].status !== 'pending') throw new FlowError('مرحلهٔ بازی برای تصمیم وجود ندارد');
  const s = out[i];
  if (!canAct(s, o.userId, o.role)) throw new FlowError('تصمیم این مرحله با شما نیست');
  if (decision === 'approve') {
    if (!s.canApprove) throw new FlowError('این مرحله تأیید ندارد');
    s.approvals.push(String(o.userId));
    const reviewers = s.reviewerUserIds ?? [];
    if (s.mode === 'all' && reviewers.length && !reviewers.every((r) => s.approvals.includes(String(r)))) {
      s.decidedBy = o.actor; s.decidedAtISO = o.atISO;
      return { steps: out, run: 'in_progress' };
    }
    Object.assign(s, { status: 'approved', decidedBy: o.actor, decidedAtISO: o.atISO, note: o.note ?? null });
    if (i + 1 < out.length) { out[i + 1].status = 'pending'; return { steps: out, run: 'in_progress' }; }
    return { steps: out, run: 'approved' };
  }
  if (!o.note || !o.note.trim()) throw new FlowError('نوشتن دلیل الزامی است');
  if (decision === 'reject') {
    if (!s.canReject) throw new FlowError('این مرحله امکان رد ندارد');
    Object.assign(s, { status: 'rejected', decidedBy: o.actor, decidedAtISO: o.atISO, note: o.note });
    return { steps: out, run: 'rejected' };
  }
  if (!s.canRequestRevision) throw new FlowError('این مرحله درخواست اصلاح ندارد');
  Object.assign(s, { status: 'revise', decidedBy: o.actor, decidedAtISO: o.atISO, note: o.note });
  return { steps: out, run: 'revision' };
}

export function resubmit(steps: FlowStep[]): FlowStep[] {
  const out = steps.map((s) => ({ ...s }));
  const i = currentIndex(out);
  if (i < 0 || out[i].status !== 'revise') throw new FlowError('این طرح منتظر اصلاح نیست');
  Object.assign(out[i], { status: 'pending', approvals: [], decidedBy: null, decidedAtISO: null, note: null });
  return out;
}

/* ── وضعیت طرح: واژگان سرور ↔ برچسب فارسی کنسول ── */
export const STATUS_FA: Record<string, string> = {
  draft: 'پیش‌نویس', in_progress: 'نیازمند اصلاح', under_review: 'در حال بررسی',
  approved: 'تأییدشده', rejected: 'ردشده', archived: 'بایگانی',
};
export const RUN_TO_FA: Record<RunStatus, string> = { in_progress: 'در حال بررسی', approved: 'تأییدشده', rejected: 'ردشده', revision: 'نیازمند اصلاح' };
/** وضعیتی که «ارسال برای بررسی» را مجاز می‌کند */
export const canSubmitStatus = (fa: string | undefined) => !fa || fa === 'پیش‌نویس';

/** گردش‌کارهای قدیمی (seed دمو) با status «idle/pending/done» و فیلد by/date را به شکل تازه درمی‌آورد */
export function normalizeWorkflow(wf: any): Workflow | null {
  if (!wf || !Array.isArray(wf.steps)) return null;
  const steps: FlowStep[] = wf.steps.map((s: any) => ({
    name: s.name, role: s.role ?? null, reviewerUserIds: (s.reviewerUserIds ?? []).map(String), mode: s.mode === 'all' ? 'all' : 'any',
    canApprove: s.canApprove !== false, canReject: s.canReject !== false, canRequestRevision: s.canRequestRevision !== false,
    slaDays: s.slaDays ?? null,
    status: (s.status === 'done' ? 'approved' : s.status === 'revision' ? 'revise' : s.status) as StepStatus,
    approvals: (s.approvals ?? []).map(String), decidedBy: s.decidedBy ?? s.by ?? null, decidedAtISO: s.decidedAtISO ?? null, note: s.note ?? s.comment ?? null,
  }));
  const run: RunStatus = wf.status ?? (steps.some((s) => s.status === 'rejected') ? 'rejected'
    : steps.some((s) => s.status === 'revise') ? 'revision'
    : steps.every((s) => s.status === 'approved') ? 'approved' : 'in_progress');
  return { pipelineId: wf.pipelineId ?? null, pipelineName: wf.pipelineName ?? DEFAULT_PIPELINE_NAME, status: run, steps, history: wf.history ?? [], canAct: wf.canAct };
}
