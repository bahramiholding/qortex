'use client';
/* خط نظارت روی صفحهٔ بودجه — مراحل، وضعیت هر مرحله، و دکمه‌های تصمیم برای کسی که نوبتش است.

   «نوبت شما» را سرور می‌گوید (GET /budgets/{id}/flow › can_act) نه نقش کنسول؛ دکمه‌ها فقط راهنمایی‌اند و
   سرور دوباره می‌سنجد. پیش از تقدیم نشان می‌دهد کدام خط جور می‌شود تا تقدیم‌کننده غافلگیر نشود. */
import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { Badge, Button, Field, Modal, Note, SectionTitle, Textarea } from '@/components/ui';
import { T } from '@/components/ui/T';
import { useT } from '@/lib/i18n';
import { toFaDigits } from '@/lib/format';
import { budgetApi } from '@/lib/budget/service';
import { ROLE_LABEL } from '@/lib/budget/meta';
import { FLOW_STATE_LABEL } from '@/lib/budget/review-flow';
import type { BudgetView, FlowInfo, FlowStepStatus } from '@/lib/budget/types';
import { useToast } from './shared';

const STEP_TONE: Record<FlowStepStatus, 'default' | 'success' | 'danger' | 'warning' | 'accent'> = {
  pending: 'accent', idle: 'default', approved: 'success', rejected: 'danger', revise: 'warning',
};
const STEP_LABEL: Record<FlowStepStatus, string> = {
  pending: 'در انتظار تصمیم', idle: 'هنوز نرسیده', approved: 'تأیید شد', rejected: 'رد شد', revise: 'درخواست اصلاح',
};

export function FlowPanel({ budget, onChanged }: { budget: BudgetView; onChanged: () => Promise<void> | void }) {
  const t = useT();
  const notify = useToast();
  const [info, setInfo] = useState<FlowInfo | null>(null);
  const [modal, setModal] = useState<'' | 'revise' | 'reject'>('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState('');
  const load = useCallback(() => { budgetApi.flow(budget.id).then(setInfo).catch(() => setInfo(null)); }, [budget.id]);
  useEffect(load, [load, budget.row_version]);

  const decide = async (decision: 'approve' | 'revise' | 'reject') => {
    setBusy(decision);
    try {
      await budgetApi.decideFlow(budget.id, decision, decision === 'approve' ? undefined : note);
      notify(null, decision === 'approve' ? 'تأیید مرحله ثبت شد' : decision === 'revise' ? 'لایحه برای اصلاح برگشت داده شد' : 'لایحه در خط نظارت رد شد');
      setModal(''); setNote('');
      await onChanged();
    } catch (e) { notify(e); await onChanged(); } finally { setBusy(''); load(); }
  };

  const flow = info?.flow ?? budget.review_flow ?? null;
  if (!flow) {
    if (!['draft', 'returned'].includes(budget.status)) return null;
    return (
      <div className="grid gap-2" data-flow="preview">
        <SectionTitle icon="workflow" title="خط نظارت" />
        {info?.matched
          ? <p className="text-sm"><T>با تقدیم، این لایحه وارد خط</T>{' '}<b>«{info.matched.name}»</b>{' '}<T>با</T>{' '}{toFaDigits(info.matched.stages)}{' '}<T>مرحله می‌شود.</T></p>
          : <p className="text-sm text-muted"><T>خط نظارتی جور نیست؛ بررسی و تصویب با گردش کلاسیک شوراست.</T></p>}
        <Link href="/app/budget/pipelines" className="text-xs text-accent font-semibold"><T>خطوط نظارت بودجه</T></Link>
      </div>
    );
  }
  const active = flow.state === 'in_progress';
  const current = flow.steps.find((s) => s.status === 'pending');
  return (
    <div className="grid gap-2" data-flow={flow.state}>
      <SectionTitle icon="workflow" title="خط نظارت" sub={flow.pipelineName} />
      <div className="flex items-center gap-2 flex-wrap">
        <Badge tone={flow.state === 'approved' ? 'success' : flow.state === 'in_progress' ? 'accent' : flow.state === 'rejected' ? 'danger' : 'warning'} dot>
          {t(FLOW_STATE_LABEL[flow.state])}
        </Badge>
        {flow.state === 'approved' && ['submitted', 'in_review'].includes(budget.status) && (
          <span className="text-xs text-muted"><T>اکنون مصوبهٔ رسمی ثبت می‌شود.</T></span>
        )}
      </div>
      <ol className="grid gap-1.5" style={{ listStyle: 'none', padding: 0, margin: 0 }}>
        {flow.steps.map((s, i) => (
          <li key={s.id} className="glass-sm p-2" data-step={s.status}>
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <div className="font-semibold text-sm min-w-0">{toFaDigits(i + 1)}. {s.name}</div>
              <Badge tone={STEP_TONE[s.status]}>{t(STEP_LABEL[s.status])}</Badge>
            </div>
            <div className="text-xs text-muted mt-1">
              {s.reviewerUserIds.length
                ? `${toFaDigits(s.reviewerUserIds.length)} ${t('بازبین مشخص')}${s.mode === 'all' ? ` — ${t('همه باید تأیید کنند')} (${toFaDigits(s.approvals.length)}/${toFaDigits(s.reviewerUserIds.length)})` : ''}`
                : t(ROLE_LABEL[s.role ?? 'council_member'])}
              {s.slaDays ? `، ${t('مهلت')} ${toFaDigits(s.slaDays)} ${t('روز')}` : ''}
            </div>
            {s.decidedBy && s.status !== 'pending' && <div className="text-xs mt-1"><T>تصمیم:</T> {s.decidedBy}</div>}
            {s.note && <div className="text-xs mt-1" style={{ color: 'rgb(var(--warning))' }} data-i18n-skip>{s.note}</div>}
          </li>
        ))}
      </ol>
      {active && info?.can_act && current && (
        <div className="flex gap-1 flex-wrap" data-flow-actions>
          <Button size="sm" variant="primary" icon="check" loading={busy === 'approve'} onClick={() => decide('approve')}><T>تأیید مرحله</T></Button>
          {current.canRequestRevision && <Button size="sm" variant="soft" icon="restore" onClick={() => setModal('revise')}><T>درخواست اصلاح</T></Button>}
          {current.canReject && <Button size="sm" variant="danger" icon="x" onClick={() => setModal('reject')}><T>رد</T></Button>}
        </div>
      )}
      {active && info && !info.can_act && current && <Note tone="info"><T>نوبت این مرحله با شما نیست.</T></Note>}
      <Modal open={!!modal} onClose={() => setModal('')} title={modal === 'reject' ? 'رد لایحه در خط نظارت' : 'درخواست اصلاح'}
        footer={<Button variant={modal === 'reject' ? 'danger' : 'primary'} loading={busy === modal} disabled={!note.trim()}
          onClick={() => modal && decide(modal)}><T>ثبت</T></Button>}>
        <Field label="دلیل (الزامی)" hint={modal === 'reject' ? 'پس از رد، تقدیم دوباره خط را از مرحلهٔ اول شروع می‌کند' : 'پس از اصلاح و تقدیم دوباره، همین مرحله باز می‌شود'}>
          <Textarea rows={3} value={note} autoFocus onChange={(e) => setNote(e.target.value)} />
        </Field>
      </Modal>
    </div>
  );
}
