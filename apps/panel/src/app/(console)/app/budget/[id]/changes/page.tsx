'use client';
import { displayToRial } from '@/lib/money-display';
/* تغییرات میان‌سال — اصلاحیه، متمم، جابه‌جایی (بخش ۹).
   جمع دلتاها زنده نشان داده می‌شود تا کاربر پیش از ارسال بداند E03 یا
   «جمع صفر» رد می‌شود؛ تصمیم نهایی و قواعد B با سرور است. */
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { Badge, Button, Card, Empty, Field, Icon, Input, Modal, Note, Select, Textarea } from '@/components/ui';
import { T } from '@/components/ui/T';
import { Opt } from '@/components/ui/T';
import { useI18n } from '@/lib/i18n';
import { fmtDate } from '@/lib/format';
import { budgetApi } from '@/lib/budget/service';
import { CHANGE_KIND_LABEL, CHANGE_STATUS_LABEL, faNum, moneyIn, mr, toNum, unitLabel } from '@/lib/budget/meta';
import type { Change, ChartNode } from '@/lib/budget/types';
import { BudgetFrame, MR, useBudget, useBudgetMe, useToast } from '@/components/budget/shared';

export default function ChangesPage() {
  const { budget, reload } = useBudget();
  const { can } = useBudgetMe();
  const { lang } = useI18n();
  const notify = useToast();
  const sp = useSearchParams();
  const [items, setItems] = useState<Change[] | null>(null);
  const [creating, setCreating] = useState(false);
  const [deciding, setDeciding] = useState<Change | null>(null);

  const load = useCallback(async () => {
    if (!budget) return;
    try { setItems(await budgetApi.changes(budget.id)); } catch (e) { notify(e); setItems([]); }
  }, [budget, notify]);
  useEffect(() => { void load(); }, [load]);
  useEffect(() => { if (sp?.get('new')) setCreating(true); }, [sp]);

  if (!budget) return <BudgetFrame>{null}</BudgetFrame>;
  const active = ['approved', 'in_execution'].includes(budget.status);
  const lineCode = (id: string | null) => budget.lines.find((l) => l.id === id);

  return (
    <BudgetFrame actions={active && can('budget.change_request') ? <Button variant="primary" icon="plus" onClick={() => setCreating(true)}>درخواست تغییر</Button> : undefined}>
      {!active && <Note tone="info">تغییر میان‌سال فقط روی بودجهٔ مصوب یا در اجرا ثبت می‌شود؛ پیش از تصویب، خود لایحه را ویرایش کنید.</Note>}
      {items === null ? null : items.length === 0 ? <Card><Empty icon="workflow" title="تغییری ثبت نشده" /></Card> : (
        <div className="grid gap-3">
          {[...items].reverse().map((c) => {
            const canDecide = c.status === 'pending' && can(c.needs_body_approval ? 'budget.approve' : 'budget.approve_transfer');
            return (
              <Card key={c.id} className="animate-in">
                <div className="flex items-start gap-2 flex-wrap">
                  <span className="num font-extrabold text-lg">#{faNum(c.number, lang)}</span>
                  <Badge tone="accent">{CHANGE_KIND_LABEL[c.kind]}</Badge>
                  <Badge tone={c.status === 'approved' ? 'success' : c.status === 'rejected' ? 'danger' : 'warning'} dot>{CHANGE_STATUS_LABEL[c.status]}</Badge>
                  {c.needs_body_approval && <Badge>نیازمند مرجع تصویب</Badge>}
                  <span className="flex-1" />
                  <span className="text-xs text-muted">{c.created_at ? fmtDate(c.created_at, lang) : ''}</span>
                </div>
                <p className="text-sm mt-2">{c.reason}</p>
                <div className="grid gap-1 mt-2">
                  {c.items.map((it) => {
                    const l = lineCode(it.line_id);
                    const d = toNum(it.delta);
                    return (
                      <div key={it.id} className="flex items-center gap-2 text-sm glass-sm px-2 py-1">
                        <span className="num text-xs text-muted">{faNum(l?.chart_code ?? it.new_chart_code ?? '', lang)}</span>
                        <span className="flex-1 min-w-0 truncate">{l?.title ?? it.new_title ?? <T>ردیف تازه</T>}</span>
                        <span style={{ color: `rgb(var(--${d >= 0 ? 'success' : 'danger'}))` }}>
                          <Icon name={d >= 0 ? 'arrowUp' : 'arrowDown'} size={14} />
                        </span>
                        <MR v={Math.abs(d)} />
                      </div>
                    );
                  })}
                </div>
                {c.checks?.some((x) => x.status === 'fail') && (
                  <div className="flex gap-1 flex-wrap mt-2">
                    {c.checks.filter((x) => x.status === 'fail').map((x) => <Badge key={x.code} tone={x.severity === 'error' ? 'danger' : 'warning'}>{x.code} {x.title}</Badge>)}
                  </div>
                )}
                {c.approval_ref?.number && <div className="text-xs text-muted mt-2"><T>مصوبه</T> {c.approval_ref.number} — {faNum(c.approval_ref.date ?? '', lang)}</div>}
                {canDecide && (
                  <div className="flex gap-2 mt-3">
                    <Button size="sm" variant="primary" icon="check" onClick={() => setDeciding(c)}>تعیین تکلیف</Button>
                  </div>
                )}
              </Card>
            );
          })}
        </div>
      )}
      <NewChangeModal open={creating} onClose={() => setCreating(false)} prefill={sp?.get('lines')?.split(',') ?? []}
        onSaved={async () => { setCreating(false); await reload(); await load(); }} />
      <DecideModal change={deciding} onClose={() => setDeciding(null)} onSaved={async () => { setDeciding(null); await reload(); await load(); }} />
    </BudgetFrame>
  );
}

type Row = { line_id: string; new_chart_code: string; new_title: string; delta: string };

function NewChangeModal({ open, onClose, onSaved, prefill }: { open: boolean; onClose: () => void; onSaved: () => Promise<void>; prefill: string[] }) {
  const { budget } = useBudget();
  const { lang } = useI18n();
  const notify = useToast();
  const [kind, setKind] = useState<'transfer' | 'amendment' | 'supplement'>('transfer');
  const [reason, setReason] = useState('');
  const [rows, setRows] = useState<Row[]>([]);
  const [chart, setChart] = useState<ChartNode[]>([]);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!open) return;
    budgetApi.chart().then(setChart).catch(() => {});
    setRows(prefill.length ? prefill.map((id) => ({ line_id: id, new_chart_code: '', new_title: '', delta: '' }))
      : [{ line_id: '', new_chart_code: '', new_title: '', delta: '' }, { line_id: '', new_chart_code: '', new_title: '', delta: '' }]);
  }, [open, prefill.join(',')]); // eslint-disable-line react-hooks/exhaustive-deps

  const sums = useMemo(() => {
    let src = 0; let use = 0;
    for (const r of rows) {
      const d = Number(r.delta || 0);
      const l = budget?.lines.find((x) => x.id === r.line_id);
      const node = l ? { kind: l.kind } : chart.find((c) => c.code === r.new_chart_code);
      if (node?.kind === 'source') src += d; else if (node?.kind === 'use') use += d;
    }
    /* دلتاها به واحد نمایش و با اعشارند؛ جمع شناور ۰٫۱+۰٫۲ صفر نمی‌شد و «ثبت» بسته می‌ماند */
    const r6 = (x: number) => Math.round(x * 1e6) / 1e6;
    return { src: r6(src), use: r6(use) };
  }, [rows, budget, chart]);
  if (!open || !budget) return null;
  const ok = kind === 'supplement' ? sums.use === sums.src && sums.use > 0 : sums.src === 0 && sums.use === 0;
  const parents = new Set(chart.map((c) => c.parent_code));
  const leaves = chart.filter((c) => !parents.has(c.code) && c.level >= 2);

  const save = async () => {
    setBusy(true);
    try {
      await budgetApi.createChange(budget.id, { kind, reason, items: rows.filter((r) => r.delta && (r.line_id || r.new_chart_code)).map((r) => ({
        line_id: r.line_id || undefined, new_chart_code: r.line_id ? undefined : r.new_chart_code || undefined,
        new_title: r.line_id ? undefined : r.new_title || undefined, delta: moneyIn(r.delta) })) });
      notify(null, 'درخواست تغییر ثبت شد');
      await onSaved();
    } catch (e) { notify(e); } finally { setBusy(false); }
  };

  return (
    <Modal open wide onClose={onClose} title="درخواست تغییر"
      footer={<Button variant="primary" icon="send" loading={busy} disabled={!reason.trim() || !ok} onClick={save}>ثبت درخواست</Button>}>
      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
        <Field label="نوع تغییر">
          <Select value={kind} onChange={(e) => setKind(e.target.value as typeof kind)}>
            <Opt value="transfer">جابه‌جایی — بین ردیف‌های مصرف، بدون تغییر سقف</Opt>
            <Opt value="amendment">اصلاحیه — تغییر مبلغ ردیف‌ها، بدون تغییر سقف</Opt>
            <Opt value="supplement">متمم — افزایش سقف با منبع جدید</Opt>
          </Select>
        </Field>
        <Field label="دلیل" className="col-span-full"><Textarea rows={2} value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
      </div>
      <div className="grid gap-2 mt-3">
        {rows.map((r, i) => (
          <div key={i} className="driver-row">
            <Field label="ردیف">
              <Select value={r.line_id || (r.new_chart_code ? `new:${r.new_chart_code}` : '')} onChange={(e) => {
                const v = e.target.value; const next = rows.slice();
                next[i] = v.startsWith('new:') ? { ...r, line_id: '', new_chart_code: v.slice(4) } : { ...r, line_id: v, new_chart_code: '' };
                setRows(next);
              }}>
                <Opt value="">—</Opt>
                {budget.lines.map((l) => <Opt key={l.id} value={l.id}>{faNum(l.chart_code, lang)} — {l.title}</Opt>)}
                {kind === 'supplement' && <optgroup label="ردیف تازه">{leaves.map((c) => <Opt key={c.id} value={`new:${c.code}`}>{faNum(c.code, lang)} — {c.title}</Opt>)}</optgroup>}
              </Select>
            </Field>
            {r.new_chart_code && (
              <Field label="عنوان ردیف تازه"><Input value={r.new_title} onChange={(e) => { const n = rows.slice(); n[i] = { ...r, new_title: e.target.value }; setRows(n); }} /></Field>
            )}
            <Field label={`دلتا (${unitLabel()}؛ منفی = کاهش)`}>
              <Input ltr value={r.delta} onChange={(e) => { const n = rows.slice(); n[i] = { ...r, delta: e.target.value.replace(/[^\d.-]/g, '') }; setRows(n); }} />
            </Field>
            <Button size="sm" variant="ghost" aria-label="حذف" onClick={() => setRows(rows.filter((_, j) => j !== i))}><Icon name="trash" size={14} /></Button>
          </div>
        ))}
        <Button size="sm" variant="soft" icon="plus" onClick={() => setRows([...rows, { line_id: '', new_chart_code: '', new_title: '', delta: '' }])}>ردیف</Button>
      </div>
      <div className={`balance-bar mt-3 ${ok ? 'ok' : 'bad'}`}>
        <Icon name={ok ? 'check' : 'alert'} size={16} />
        <span className="flex-1">
          {kind === 'supplement' ? <T>متمم: افزایش مصارف باید دقیقاً برابر افزایش منابع باشد (E03)</T> : <T>جمع دلتای منابع و مصارف هر کدام صفر</T>}
        </span>
        <span className="text-xs num">Δ<T>منابع</T> {mr(displayToRial(sums.src), lang)} · Δ<T>مصارف</T> {mr(displayToRial(sums.use), lang)}</span>
      </div>
    </Modal>
  );
}

function DecideModal({ change, onClose, onSaved }: { change: Change | null; onClose: () => void; onSaved: () => Promise<void> }) {
  const { budget } = useBudget();
  const notify = useToast();
  const [ref, setRef] = useState({ number: '', date: '' });
  const [comment, setComment] = useState('');
  const [busy, setBusy] = useState('');
  if (!change || !budget) return null;
  const go = async (decision: 'approve' | 'reject') => {
    setBusy(decision);
    try {
      await budgetApi.decideChange(budget.id, change.id, { decision, comment, approval_ref: change.needs_body_approval ? ref : undefined });
      notify(null, decision === 'approve' ? 'تغییر تأیید و در مصوب جاری اعمال شد' : 'تغییر رد شد');
      await onSaved();
    } catch (e) { notify(e); } finally { setBusy(''); }
  };
  return (
    <Modal open onClose={onClose} title={`تعیین تکلیف تغییر #${change.number}`}
      footer={<>
        <Button variant="primary" icon="check" loading={busy === 'approve'} disabled={change.needs_body_approval && (!ref.number || !ref.date)} onClick={() => go('approve')}>تأیید</Button>
        <Button variant="danger" icon="x" loading={busy === 'reject'} onClick={() => go('reject')}>رد</Button>
      </>}>
      {change.needs_body_approval && (
        <div className="grid gap-2 mb-2" style={{ gridTemplateColumns: '1fr 1fr' }}>
          <Field label="شمارهٔ مصوبه"><Input value={ref.number} onChange={(e) => setRef({ ...ref, number: e.target.value })} /></Field>
          <Field label="تاریخ"><Input ltr value={ref.date} onChange={(e) => setRef({ ...ref, date: e.target.value })} placeholder="1405/03/01" /></Field>
        </div>
      )}
      <Field label="نظر"><Textarea rows={3} value={comment} onChange={(e) => setComment(e.target.value)} /></Field>
      <p className="text-xs text-muted mt-2"><T>تغییر تأییدشده مصوب جاری ردیف‌ها را به‌روز می‌کند و دیگر ویرایش نمی‌شود؛ اصلاح فقط با تغییر جدید.</T></p>
    </Modal>
  );
}
