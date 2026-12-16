/* خط نظارت بودجه — منطق خالص، همتای services/budget/budget_svc/engine/review_flow.py.

   هر قاعده‌ای که آنجا عوض شود اینجا هم باید عوض شود؛ آزمون‌های دو طرف روی همان موردهاست
   (services/budget/tests/test_pipelines.py و apps/panel/tests/budget-flow.test.mjs).
   در حالت api سرور مرجع است و این فایل فقط برای نمایش «نوبت شماست» و حالت بدون سرور (mock) به‌کار می‌رود. */
import type { BudgetPipeline, BudgetRole, FlowState, PipelineStage, ReviewFlow } from './types';

export const STAGE_ROLES = ['budget_expert', 'finance_manager', 'council_member', 'unit_owner'] as const;
export const DEFAULT_STAGE_ROLE = 'council_member';
export const MAX_STAGES = 12;

export class FlowError extends Error {}
export class FlowPermissionError extends Error {}

const num = (v: unknown): number | null => {
  if (v === null || v === undefined || v === '') return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
};

/** ctx.totalUses به ریال؛ فیلتر مبلغ به میلیون ریال. */
export function matchPipeline(pipelines: Partial<BudgetPipeline>[], ctx: { fiscalYear?: number; createdBy?: string; totalUses?: number }) {
  const active = pipelines.filter((p) => p.isActive !== false)
    .sort((a, b) => ((num(a.priority) ?? 100) - (num(b.priority) ?? 100)) || String(a.name ?? '').localeCompare(String(b.name ?? '')));
  const million = (num(ctx.totalUses) ?? 0) / 1_000_000;
  for (const p of active) {
    const f = p.filter ?? ({} as BudgetPipeline['filter']);
    const years = (f.fiscalYears ?? []).map(Number).filter(Number.isFinite);
    if (years.length && !years.includes(Number(ctx.fiscalYear ?? 0))) continue;
    const creators = (f.creatorUserIds ?? []).map(String);
    if (creators.length && !creators.includes(String(ctx.createdBy ?? ''))) continue;
    const lo = num(f.minAmount); const hi = num(f.maxAmount);
    if (lo !== null && million < lo) continue;
    if (hi !== null && million > hi) continue;
    return p;
  }
  return active.find((p) => p.isDefault) ?? null;
}

export function normalizeStage(s: Partial<PipelineStage>, i: number): PipelineStage {
  const reviewers = [...new Set((s.reviewerUserIds ?? []).map(String).filter((x) => x.trim()))];
  const role = (s.role || null) as PipelineStage['role'];
  if (role !== null && !(STAGE_ROLES as readonly string[]).includes(role)) throw new FlowError(`نقش مرحلهٔ ${i + 1} نامعتبر است`);
  const sla = num(s.slaDays);
  return {
    id: String(s.id || `s${i + 1}`).slice(0, 40),
    name: (String(s.name ?? '').trim() || `مرحلهٔ ${i + 1}`).slice(0, 120),
    role, reviewerUserIds: reviewers,
    mode: s.mode === 'all' ? 'all' : 'any',
    canApprove: true,
    canReject: s.canReject !== false,
    canRequestRevision: s.canRequestRevision !== false,
    slaDays: sla !== null && sla > 0 ? Math.trunc(sla) : null,
  };
}

export function buildFlow(p: Partial<BudgetPipeline>, atISO: string): ReviewFlow {
  const stages = (p.stages ?? []).map(normalizeStage);
  if (!stages.length) throw new FlowError('خط نظارت بدون مرحله است');
  return {
    pipelineId: String(p.id ?? ''), pipelineName: p.name || 'خط نظارت', state: 'in_progress', startedAtISO: atISO,
    steps: stages.map((s, i) => ({ ...s, status: i === 0 ? 'pending' : 'idle', approvals: [], decidedBy: null, decidedAtISO: null, note: null })),
  };
}

export function currentIndex(steps: ReviewFlow['steps']): number {
  return steps.findIndex((s) => s.status === 'pending' || s.status === 'revise' || s.status === 'rejected');
}

export function canAct(step: ReviewFlow['steps'][number] | undefined, userId: string, budgetRole: BudgetRole | null | undefined): boolean {
  if (!step || step.status !== 'pending') return false;
  const reviewers = (step.reviewerUserIds ?? []).map(String);
  if (reviewers.length) return reviewers.includes(String(userId)) && !(step.approvals ?? []).map(String).includes(String(userId));
  return !!budgetRole && budgetRole === (step.role || DEFAULT_STAGE_ROLE);
}

export function decide(flow: ReviewFlow, decision: 'approve' | 'revise' | 'reject',
  o: { userId: string; budgetRole: BudgetRole | null | undefined; actor: string; atISO: string; note?: string | null }): ReviewFlow {
  if (!flow || flow.state !== 'in_progress') throw new FlowError('این لایحه مرحلهٔ بازی برای تصمیم ندارد');
  const steps = flow.steps.map((s) => ({ ...s, approvals: [...(s.approvals ?? [])] }));
  const i = currentIndex(steps);
  if (i < 0 || steps[i].status !== 'pending') throw new FlowError('مرحلهٔ بازی برای تصمیم وجود ندارد');
  const s = steps[i];
  if (!canAct(s, o.userId, o.budgetRole)) throw new FlowPermissionError('تصمیم این مرحله با شما نیست');
  const note = (o.note ?? '').trim() || null;
  let state: FlowState = 'in_progress';
  if (decision === 'approve') {
    s.approvals = [...s.approvals, String(o.userId)];
    const reviewers = s.reviewerUserIds.map(String);
    if (s.mode === 'all' && reviewers.length && !reviewers.every((r) => s.approvals.includes(r))) {
      s.decidedBy = o.actor; s.decidedAtISO = o.atISO;
    } else {
      Object.assign(s, { status: 'approved', decidedBy: o.actor, decidedAtISO: o.atISO, note });
      if (i + 1 < steps.length) steps[i + 1].status = 'pending';
      else state = 'approved';
    }
  } else if (decision === 'reject' || decision === 'revise') {
    if (!note) throw new FlowError('نوشتن دلیل الزامی است');
    if (decision === 'reject') {
      if (!s.canReject) throw new FlowError('این مرحله امکان رد ندارد');
      Object.assign(s, { status: 'rejected', decidedBy: o.actor, decidedAtISO: o.atISO, note });
      state = 'rejected';
    } else {
      if (!s.canRequestRevision) throw new FlowError('این مرحله درخواست اصلاح ندارد');
      Object.assign(s, { status: 'revise', decidedBy: o.actor, decidedAtISO: o.atISO, note });
      state = 'revision';
    }
  } else {
    throw new FlowError('تصمیم نامعتبر');
  }
  return { ...flow, steps, state };
}

export function resubmit(flow: ReviewFlow): ReviewFlow {
  const steps = flow.steps.map((s) => ({ ...s }));
  const i = currentIndex(steps);
  if (flow.state !== 'revision' || i < 0 || steps[i].status !== 'revise') throw new FlowError('این لایحه منتظر اصلاح نیست');
  Object.assign(steps[i], { status: 'pending', approvals: [], decidedBy: null, decidedAtISO: null, note: null });
  return { ...flow, steps, state: 'in_progress' };
}

export const FLOW_STATE_LABEL: Record<FlowState, string> = {
  in_progress: 'در جریان', approved: 'همهٔ مراحل تأیید شد', rejected: 'رد شد', revision: 'منتظر اصلاح',
};
export const STAGE_ROLE_LABEL: Record<string, string> = {
  budget_expert: 'کارشناس بودجه', finance_manager: 'مدیر مالی', council_member: 'عضو شورا / مجمع', unit_owner: 'مسئول واحد',
};
