'use client';
/* کورتکس پلاس — اقدامات معنایی روی طرح (ارسال برای بررسی، تصمیم مرحله، ارسال دوباره).

   یک امضا، دو پیاده‌سازی (همان الگوی ticket-service):
     • api  — سرور تصمیم می‌گیرد و حق تصمیم را خودش می‌سنجد؛ بعد فضای کاری دوباره خوانده می‌شود.
     • mock — همان قواعد (review-flow.ts ≡ apps/api/app/services/review_flow.py) روی دادهٔ محلی.
   پیام خطا به‌صورت Error برمی‌گردد تا صفحه toast کند. */
import { api } from '@/lib/api/client';
import { flushWorkspace, pullWorkspace, syncIsLive } from '@/lib/api/workspace-sync';
import { useAppStore } from '@/lib/store/app-store';
import {
  RUN_TO_FA, buildSteps, decide, matchPipeline, normalizeWorkflow, resubmit, type FlowHistory, type Workflow,
} from './review-flow';

/** شناسهٔ طرح تازه — UUID تا همان شناسه روی سرور هم بنشیند (proposals.create › id) */
export function newProposalId(): string {
  try { if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) return crypto.randomUUID(); } catch { /* محیط قدیمی */ }
  const h = () => Math.floor(Math.random() * 0x10000).toString(16).padStart(4, '0');
  return `${h()}${h()}-${h()}-4${h().slice(1)}-a${h().slice(1)}-${h()}${h()}${h()}`;
}

interface Actor { userId: string; role: string; name: string; orgId: string | null }
const now = () => new Date().toISOString();
const hist = (text: string, tone: FlowHistory['tone']): FlowHistory => ({ text, tone, atISO: now() });

export async function submitForReview(pid: string, actor: Actor, comment?: string): Promise<string> {
  if (syncIsLive) {
    await flushWorkspace();    // اگر طرح همین حالا ساخته/ویرایش شده، اول به سرور برسد
    const r = await api.post<{ pipeline_name: string; step_name: string }>(`/workflow/${pid}/start`, { comment: comment ?? null });
    await pullWorkspace();
    return `طرح برای بررسی ارسال شد — «${r.pipeline_name}»، مرحلهٔ اول: ${r.step_name}`;
  }
  const { db, commit } = useAppStore.getState();
  const p = (db.proposals ?? []).find((x: any) => x.id === pid);
  if (!p) throw new Error('طرح پیدا نشد');
  const pipelines = (db.reviewPipelines ?? []).filter((x: any) => x.orgId === actor.orgId);
  const pl = matchPipeline(pipelines, { projectType: p.wizard?.general?.projectType ?? p.projectType, createdBy: p.createdBy, invest: p.invest });
  const { name, steps } = buildSteps(pl);
  commit((d) => {
    const wf: Workflow = { pipelineId: pl?.id ?? null, pipelineName: name, status: 'in_progress', steps,
      history: [hist(`طرح توسط ${actor.name} برای بررسی ارسال شد${comment ? `: «${comment}»` : ''}`, 'accent')] };
    d.workflowByProposal = { ...(d.workflowByProposal ?? {}), [pid]: wf };
    const q = (d.proposals ?? []).find((x: any) => x.id === pid);
    if (q) q.status = RUN_TO_FA.in_progress;
  });
  return `طرح برای بررسی ارسال شد — «${name}»، مرحلهٔ اول: ${steps[0].name}`;
}

export async function decideStep(pid: string, decision: 'approve' | 'reject' | 'revise', actor: Actor, note?: string): Promise<string> {
  if (syncIsLive) {
    const r = await api.post<{ message: string }>(`/workflow/${pid}/${decision}`, { comment: note ?? null });
    await pullWorkspace();
    return r.message;
  }
  const { db, commit } = useAppStore.getState();
  const wf = normalizeWorkflow(db.workflowByProposal?.[pid]);
  if (!wf) throw new Error('گردش‌کاری برای این طرح نیست');
  const i = wf.steps.findIndex((s) => s.status === 'pending');
  const { steps, run } = decide(wf.steps, decision, { userId: actor.userId, role: actor.role, actor: actor.name, atISO: now(), note });
  const step = wf.steps[i]?.name ?? '';
  const label = { approve: 'تأیید شد', reject: 'رد شد', revise: 'نیازمند اصلاح شد' }[decision];
  commit((d) => {
    d.workflowByProposal[pid] = {
      ...wf, steps, status: run,
      history: [hist(`مرحله «${step}» توسط ${actor.name} ${label}${note ? `: «${note}»` : ''}`, decision === 'approve' ? 'success' : 'danger'), ...wf.history],
    };
    const q = (d.proposals ?? []).find((x: any) => x.id === pid);
    if (q) q.status = RUN_TO_FA[run];
  });
  return run === 'approved' ? 'طرح تأیید نهایی شد.' : run === 'rejected' ? 'طرح رد شد.' : run === 'revision' ? 'درخواست اصلاح ثبت شد.' : 'تصمیم ثبت شد.';
}

export async function resubmitProposal(pid: string, actor: Actor, note?: string): Promise<string> {
  if (syncIsLive) {
    await flushWorkspace();
    const r = await api.post<{ message: string }>(`/workflow/${pid}/resubmit`, { comment: note ?? null });
    await pullWorkspace();
    return r.message;
  }
  const { db, commit } = useAppStore.getState();
  const wf = normalizeWorkflow(db.workflowByProposal?.[pid]);
  if (!wf) throw new Error('گردش‌کاری برای این طرح نیست');
  const steps = resubmit(wf.steps);
  const i = steps.findIndex((s) => s.status === 'pending');
  commit((d) => {
    d.workflowByProposal[pid] = { ...wf, steps, status: 'in_progress',
      history: [hist(`طرح پس از اصلاح، دوباره برای «${steps[i].name}» ارسال شد (${actor.name})`, 'accent'), ...wf.history] };
    const q = (d.proposals ?? []).find((x: any) => x.id === pid);
    if (q) q.status = RUN_TO_FA.in_progress;
  });
  return 'طرح دوباره برای بررسی ارسال شد.';
}
