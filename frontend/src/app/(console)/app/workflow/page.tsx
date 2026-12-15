'use client';
/* گردش‌کار تأیید — کورتکس پلاس.
   مراحل از «خط نظارت» سازمان می‌آیند (بازبینِ نام‌برده یا نقش). حق تصمیم را در حالت api سرور
   می‌سنجد و اینجا فقط نمایش داده می‌شود (review-flow.ts › canAct ≡ backend review_flow.can_act). */
import { T } from '@/components/ui/T';
import { useMemo, useState } from 'react';
import Link from 'next/link';
import { Badge, Button, Card, Empty, Field, Icon, Modal, Note, SectionTitle, Textarea } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { ROLE_LABEL } from '@/lib/generated/features';
import { fromNow, toFaDigits, toJalali } from '@/lib/format';
import { canEditProposals } from '@/lib/rbac';
import { canAct, normalizeWorkflow, type FlowStep } from '@/lib/proposals/review-flow';
import { decideStep, resubmitProposal } from '@/lib/proposals/actions';
import { BudgetFlowInbox } from '@/components/budget/FlowInbox';
import { syncIsLive } from '@/lib/api/workspace-sync';

const LABEL: Record<string, string> = { approved: 'تأییدشده', rejected: 'ردشده', revise: 'نیازمند اصلاح', pending: 'در انتظار تصمیم', idle: 'نوبت نرسیده' };
const TONE: Record<string, any> = { approved: 'success', rejected: 'danger', revise: 'accent', pending: 'warning', idle: 'default' };
const RUN: Record<string, [string, any]> = { in_progress: ['در جریان', 'warning'], approved: ['تأیید نهایی', 'success'], rejected: ['ردشده', 'danger'], revision: ['منتظر اصلاح', 'accent'] };

export default function WorkflowPage() {
  const db = useAppStore((s) => s.db);
  const session = useAppStore((s) => s.session)!;
  const toast = useAppStore((s) => s.toast);
  const scope = useLocalScope();
  const [reason, setReason] = useState<{ pid: string; kind: 'reject' | 'revise' } | null>(null);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [filter, setFilter] = useState<'mine' | 'open' | 'all'>('open');

  const actor = { userId: scope.userId, role: session.role, name: session.name, orgId: scope.orgId };
  const userName = (id: string) => (db.users ?? []).find((u: any) => u.id === id)?.name ?? '—';
  const proposals = useMemo(() => new Map<string, any>((db.proposals ?? []).filter((p: any) => p.orgId === scope.orgId).map((p: any) => [p.id, p])), [db.proposals, scope.orgId]);

  /* فقط گردش‌کار طرح‌های سازمانِ جاری */
  const entries = useMemo(() => Object.entries(db.workflowByProposal ?? {})
    .filter(([pid]) => proposals.has(pid))
    .map(([pid, raw]) => [pid, normalizeWorkflow(raw)] as const)
    .filter((x): x is readonly [string, NonNullable<ReturnType<typeof normalizeWorkflow>>] => !!x[1]), [db.workflowByProposal, proposals]);

  const myTurn = (steps: FlowStep[]) => { const s = steps.find((x) => x.status === 'pending'); return !!s && canAct(s, scope.userId, session.role); };
  const shown = entries.filter(([, wf]) => filter === 'all' || (filter === 'open' ? ['in_progress', 'revision'].includes(wf.status) : wf.status === 'in_progress' && (syncIsLive ? wf.canAct : myTurn(wf.steps))));

  const act = async (pid: string, decision: 'approve' | 'reject' | 'revise', note?: string) => {
    setBusy(pid);
    try { toast(await decideStep(pid, decision, actor, note), decision === 'approve' ? 'success' : 'info'); }
    catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
    finally { setBusy(null); }
  };
  const again = async (pid: string) => {
    setBusy(pid);
    try { toast(await resubmitProposal(pid, actor), 'success'); }
    catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
    finally { setBusy(null); }
  };

  return (
    <div className="grid gap-3">
      <PageHeader icon="workflow" title="گردش‌کار تأیید" sub="هر مرحله را بازبینِ تعیین‌شده در خط نظارت (یا نقشِ متناظر) تصمیم می‌گیرد"
        action={<Link href="/app/pipelines"><Button size="sm" variant="soft" icon="settings"><T>خطوط نظارت</T></Button></Link>} />

      {/* کورتکس پلاس v1.4.0 — لایحه‌های بودجه در نوبتِ همین کاربر (خط نظارت بودجه) */}
      <BudgetFlowInbox />

      <div className="flex gap-1 flex-wrap">
        {([['open', 'در جریان'], ['mine', 'نوبت من'], ['all', 'همه']] as const).map(([k, l]) => (
          <Button key={k} size="sm" variant={filter === k ? 'primary' : 'ghost'} onClick={() => setFilter(k)}>
            <T>{l}</T>{k === 'mine' && <span className="badge num" style={{ marginInlineStart: 6 }}>{toFaDigits(entries.filter(([, wf]) => wf.status === 'in_progress' && (syncIsLive ? wf.canAct : myTurn(wf.steps))).length)}</span>}
          </Button>
        ))}
      </div>

      {!shown.length && (
        <Card><Empty icon="workflow" title={entries.length ? 'موردی با این فیلتر نیست' : 'گردش‌کاری فعال نیست'}
          hint="از صفحهٔ هر طرح با «ارسال برای بررسی» مسیر تأیید ساخته می‌شود."
          action={<Link href="/app/proposals"><Button variant="primary" icon="file"><T>رفتن به طرح‌ها</T></Button></Link>} /></Card>
      )}

      {shown.map(([pid, wf]) => {
        const p = proposals.get(pid);
        const idx = wf.steps.findIndex((s) => s.status === 'pending' || s.status === 'revise');
        const cur = idx >= 0 ? wf.steps[idx] : null;
        const mine = wf.status === 'in_progress' && cur?.status === 'pending' && (syncIsLive ? !!wf.canAct : canAct(cur, scope.userId, session.role));
        const [runLabel, runTone] = RUN[wf.status] ?? ['—', 'default'];
        const who = (s: FlowStep) => s.reviewerUserIds.length ? s.reviewerUserIds.map(userName).join('، ') : ROLE_LABEL[(s.role || 'org_admin') as keyof typeof ROLE_LABEL];
        return (
          <Card key={pid}>
            <SectionTitle icon="file" title={p?.title ?? pid} sub={wf.pipelineName}
              action={<div className="flex gap-1 items-center">
                <Badge tone={runTone} dot>{runLabel}</Badge>
                <Link href={`/app/proposal/${pid}`}><Button size="sm" variant="ghost" icon="eye"><T>جزئیات</T></Button></Link>
              </div>} />

            <div className="grid gap-2">
              {wf.steps.map((s, i) => (
                <div key={i} className="glass-sm p-2 flex items-center gap-2 flex-wrap">
                  <span className="badge num">{toFaDigits(i + 1)}</span>
                  <div className="min-w-0">
                    <div className="font-semibold">{toFaDigits(s.name)}</div>
                    <div className="text-xs text-muted truncate">{who(s)}{s.mode === 'all' && s.reviewerUserIds.length > 1 ? ' — همه باید تأیید کنند' : ''}</div>
                    {s.decidedBy && <div className="text-xs text-muted">{s.decidedBy}{s.decidedAtISO ? ` · ${toJalali(s.decidedAtISO)}` : ''}</div>}
                    {s.note && <div className="text-xs" style={{ color: 'rgb(var(--danger))' }} data-i18n-skip>«{s.note}»</div>}
                  </div>
                  <div className="flex-1" />
                  {s.mode === 'all' && s.reviewerUserIds.length > 1 && s.status === 'pending' && (
                    <span className="text-xs text-muted num">{toFaDigits(s.approvals.length)}/{toFaDigits(s.reviewerUserIds.length)}</span>
                  )}
                  <Badge tone={TONE[s.status] ?? 'default'} dot>{LABEL[s.status] ?? s.status}</Badge>
                  {i === idx && mine && (
                    <div className="flex gap-1">
                      {s.canApprove && <Button size="sm" variant="primary" icon="check" loading={busy === pid} onClick={() => act(pid, 'approve')}><T>تأیید</T></Button>}
                      {s.canRequestRevision && <Button size="sm" variant="soft" icon="edit" disabled={busy === pid} onClick={() => { setReason({ pid, kind: 'revise' }); setText(''); }}><T>اصلاح</T></Button>}
                      {s.canReject && <Button size="sm" variant="danger" icon="x" disabled={busy === pid} onClick={() => { setReason({ pid, kind: 'reject' }); setText(''); }}><T>رد</T></Button>}
                    </div>
                  )}
                </div>
              ))}
            </div>

            <div className="mt-2">
              {wf.status === 'revision' ? (
                <Note tone="danger">
                  <T>این طرح منتظر اصلاح است و به مرحلهٔ بعد نمی‌رود.</T>
                  {canEditProposals(session.role) && <span className="flex gap-1 mt-2 flex-wrap">
                    <Link href={`/app/proposals/new?edit=${pid}`}><Button size="sm" variant="soft" icon="edit"><T>ویرایش طرح</T></Button></Link>
                    <Button size="sm" variant="primary" icon="send" loading={busy === pid} onClick={() => again(pid)}><T>ارسال دوباره</T></Button>
                  </span>}
                </Note>
              ) : wf.status === 'rejected' ? <Note tone="danger"><T>طرح رد شد و گردش‌کار بسته است.</T></Note>
                : wf.status === 'approved' ? <Note tone="success"><T>همهٔ مراحل تأیید شده‌اند.</T></Note>
                : mine ? <Note tone="info">نوبتِ شماست — مرحلهٔ «{toFaDigits(cur?.name ?? "")}» منتظر تصمیم شماست.</Note>
                : cur ? <Note tone="info">در انتظار «{who(cur)}» برای مرحلهٔ «{toFaDigits(cur.name)}» — این طبیعی است، خرابی نیست.</Note> : null}
            </div>

            {wf.history.length > 0 && (
              <details className="mt-2">
                <summary className="text-sm text-muted cursor-pointer"><T>تاریخچه</T> ({toFaDigits(wf.history.length)})</summary>
                <ul className="grid gap-1 mt-2 text-sm">
                  {wf.history.map((h, i) => (
                    <li key={i} className="flex items-start gap-2">
                      <Icon name={h.tone === 'danger' ? 'x' : h.tone === 'success' ? 'check' : 'send'} size={14}
                        className={h.tone === 'danger' ? 'text-[rgb(var(--danger))] mt-1' : h.tone === 'success' ? 'text-[rgb(var(--success))] mt-1' : 'text-muted mt-1'} />
                      <span className="flex-1">{toFaDigits(h.text)}</span>
                      {h.atISO && <span className="text-xs text-muted shrink-0">{fromNow(h.atISO)}</span>}
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </Card>
        );
      })}

      <Modal open={!!reason} onClose={() => setReason(null)} title={reason?.kind === 'reject' ? 'دلیل رد' : 'موارد نیازمند اصلاح'}
        footer={<>
          <Button variant="primary" icon="check" disabled={!text.trim()}
            onClick={() => { if (reason) void act(reason.pid, reason.kind, text.trim()); setReason(null); }}><T>ثبت</T></Button>
          <Button variant="ghost" onClick={() => setReason(null)}><T>انصراف</T></Button>
        </>}>
        <Field label="دلیل" hint="برای پیشنهاددهنده و ثبت در تاریخچه لازم است">
          <Textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} autoFocus
            placeholder="مثلاً: پیش‌بینی فروش با شواهد بازار همخوانی ندارد" />
        </Field>
      </Modal>
    </div>
  );
}
