'use client';
/* تفریغ — بخش ۱۰٫۳. ردیف با انحراف بیش از ±۱۰٪ توضیح الزامی دارد؛ پس از
   تصویب تفریغ، بودجه برای همیشه فقط‌خواندنی است و تعهدات، معوقات و ماندهٔ
   نقد به سال بعد پیشنهاد می‌شوند. */
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Card, Field, Input, Modal, Note, SectionTitle, Table, Textarea } from '@/components/ui';
import { T } from '@/components/ui/T';
import { useI18n } from '@/lib/i18n';
import { budgetApi } from '@/lib/budget/service';
import { faNum, pctOf, toNum } from '@/lib/budget/meta';
import type { ClosingReport, ClosingRow } from '@/lib/budget/types';
import { BudgetFrame, MR, errText, useBudget, useBudgetMe, useToast } from '@/components/budget/shared';

export default function ClosingPage() {
  const { budget, reload } = useBudget();
  const { can } = useBudgetMe();
  const { lang } = useI18n();
  const notify = useToast();
  const [rep, setRep] = useState<ClosingReport | null>(null);
  const [err, setErr] = useState('');
  const [note, setNote] = useState<ClosingRow | null>(null);
  const [approve, setApprove] = useState(false);
  const [busy, setBusy] = useState('');

  const load = useCallback(async () => {
    if (!budget) return;
    try { setRep(await budgetApi.closing(budget.id)); setErr(''); } catch (e) { setErr(errText(e)); }
  }, [budget]);
  useEffect(() => { void load(); }, [load]);

  if (!budget) return <BudgetFrame>{null}</BudgetFrame>;
  const run = async (name: string, fn: () => Promise<unknown>, ok: string) => {
    setBusy(name);
    try { await fn(); notify(null, ok); await reload(); await load(); setApprove(false); }
    catch (e) { notify(e); } finally { setBusy(''); }
  };

  const actions = (
    <>
      {budget.status === 'in_execution' && can('budget.submit') && (
        <Button variant="soft" icon="archive" loading={busy === 'start'} onClick={() => run('start', () => budgetApi.close(budget.id), 'بودجه وارد مرحلهٔ بستن شد')}>شروع بستن سال</Button>
      )}
      {budget.status === 'closing' && can('budget.approve') && (
        <Button variant="primary" icon="check" disabled={!!rep?.notes_missing.length} onClick={() => setApprove(true)}>تصویب تفریغ</Button>
      )}
      <Button variant="ghost" icon="print" onClick={() => budgetApi.download('report.pdf', budget.id, { kind: 'closing' }).catch(notify)}>PDF تفریغ</Button>
    </>
  );

  return (
    <BudgetFrame actions={actions}>
      {err && !rep && <Note tone="info">{err}</Note>}
      {budget.status === 'closed' && <Note tone="success">تفریغ تصویب شده و این بودجه برای همیشه فقط‌خواندنی است.</Note>}
      {budget.status === 'in_execution' && <Note tone="info">پیش‌نمایش تفریغ. پس از اسفند «شروع بستن سال» را بزنید؛ ثبت عملکرد و اصلاحات تا مهلت پروفایل باز می‌ماند.</Note>}
      {rep && rep.notes_missing.length > 0 && budget.status === 'closing' && (
        <Note tone="warning"><T>توضیح انحراف برای</T>{' '}{faNum(rep.notes_missing.length, lang)} <T>ردیف بالای ±</T>{faNum(Math.round(Number(rep.deviation_limit) * 100), lang)}<T>٪ الزامی است.</T></Note>
      )}
      {rep && (
        <>
          <Card pad={false}>
            <div className="hidden lg:block">
              <Table head={['کد', 'عنوان', 'مصوب اولیه', 'اصلاحیه و متمم', 'مصوب نهایی', 'عملکرد', 'انحراف', 'تحقق', 'تعهد منتقل', 'توضیح']}>
                {rep.rows.map((r) => (
                  <tr key={r.line_id} data-flag={r.note_missing ? 'danger' : r.note_required ? 'warning' : undefined} className="row-line">
                    <td className="num">{faNum(r.chart_code, lang)}</td><td><T>{r.title}</T></td>
                    <td><MR v={r.approved_initial} /></td><td><MR v={r.changes} /></td><td><MR v={r.approved_final} /></td>
                    <td><MR v={r.actual} /></td>
                    <td style={{ color: toNum(r.deviation) < 0 ? 'rgb(var(--danger))' : undefined }}><MR v={r.deviation} /></td>
                    <td className="num">{pctOf(r.realization_pct, lang)}</td>
                    <td><MR v={r.open_commitment} /></td>
                    <td className="min-w-[160px]">
                      {r.note ? <span className="text-xs" data-i18n-skip>{r.note}</span> : r.note_required ? <Badge tone="danger">الزامی</Badge> : null}
                      {budget.status === 'closing' && can('budget.record_actual') && r.note_required && (
                        <Button size="sm" variant="ghost" icon="edit" onClick={() => setNote(r)} aria-label="نوشتن توضیح" />
                      )}
                    </td>
                  </tr>
                ))}
              </Table>
            </div>
            <div className="lg:hidden grid gap-2 p-2">
              {rep.rows.map((r) => (
                <div key={r.line_id} className="line-card" data-flag={r.note_missing ? 'danger' : undefined}>
                  <div className="flex items-center gap-2"><span className="num text-xs text-muted">{faNum(r.chart_code, lang)}</span><span className="font-semibold flex-1 truncate"><T>{r.title}</T></span><span className="num text-xs">{pctOf(r.realization_pct, lang)}</span></div>
                  <div className="flex justify-between text-xs mt-1"><span className="text-muted"><T>مصوب نهایی</T></span><MR v={r.approved_final} /></div>
                  <div className="flex justify-between text-xs"><span className="text-muted"><T>عملکرد</T></span><MR v={r.actual} /></div>
                  {r.note_required && (
                    <div className="mt-1 text-xs">{r.note ?? <Badge tone="danger">توضیح الزامی</Badge>}
                      {budget.status === 'closing' && can('budget.record_actual') && <Button size="sm" variant="ghost" icon="edit" onClick={() => setNote(r)}>توضیح</Button>}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </Card>
          <Card>
            <SectionTitle icon="restore" title="انتقال به سال بعد" sub="پیشنهاد سامانه؛ هنگام ساخت بودجهٔ سال بعد از «کپی مصوب» اعمال می‌شود" />
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="glass-sm p-3"><div className="text-xs text-muted"><T>تعهدات باز ← ردیف carry_over</T></div>
                <MR v={rep.carry_over.commitments.reduce((a, x) => a + toNum(x.amount), 0)} strong /></div>
              <div className="glass-sm p-3"><div className="text-xs text-muted"><T>مطالبات وصول‌نشده ← معوقات</T></div>
                <MR v={rep.carry_over.arrears.reduce((a, x) => a + toNum(x.amount_open), 0)} strong /></div>
              <div className="glass-sm p-3"><div className="text-xs text-muted"><T>ماندهٔ نقد ← ردیف</T> {faNum(rep.carry_over.cash_balance_code ?? '۳', lang)}</div>
                <MR v={rep.carry_over.cash_balance} strong /></div>
            </div>
          </Card>
        </>
      )}
      <NoteModal row={note} onClose={() => setNote(null)} onSave={(text) => run('note', () => budgetApi.closingNote(budget.id, note!.line_id, text), 'توضیح ثبت شد').then(() => setNote(null))} />
      <CloseModal open={approve} onClose={() => setApprove(false)} busy={busy === 'close'}
        onSubmit={(ref) => run('close', () => budgetApi.close(budget.id, { approval_ref: ref }, true), 'تفریغ تصویب و بودجه بسته شد')} />
    </BudgetFrame>
  );
}

function NoteModal({ row, onClose, onSave }: { row: ClosingRow | null; onClose: () => void; onSave: (t: string) => void }) {
  const [t, setT] = useState('');
  useEffect(() => { setT(row?.note ?? ''); }, [row]);
  if (!row) return null;
  return (
    <Modal open onClose={onClose} title={`توضیح انحراف — ${row.chart_code}`}
      footer={<Button variant="primary" icon="save" disabled={!t.trim()} onClick={() => onSave(t)}>ثبت</Button>}>
      <Field label="چرا عملکرد با مصوب نهایی فاصله دارد؟"><Textarea rows={4} value={t} onChange={(e) => setT(e.target.value)} /></Field>
    </Modal>
  );
}

function CloseModal({ open, onClose, onSubmit, busy }: { open: boolean; onClose: () => void; busy: boolean; onSubmit: (r: Record<string, string>) => void }) {
  const [ref, setRef] = useState({ number: '', date: '', file_ref: '' });
  return (
    <Modal open={open} onClose={onClose} title="تصویب تفریغ"
      footer={<Button variant="primary" icon="check" loading={busy} disabled={!ref.number || !ref.date} onClick={() => onSubmit(ref)}>تصویب و بستن</Button>}>
      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))' }}>
        <Field label="شمارهٔ مصوبه"><Input value={ref.number} onChange={(e) => setRef({ ...ref, number: e.target.value })} /></Field>
        <Field label="تاریخ"><Input ltr value={ref.date} onChange={(e) => setRef({ ...ref, date: e.target.value })} placeholder="1406/06/10" /></Field>
        <Field label="فایل مصوبه"><Input value={ref.file_ref} onChange={(e) => setRef({ ...ref, file_ref: e.target.value })} /></Field>
      </div>
      <p className="text-xs text-muted mt-2"><T>پس از تصویب، بودجه برای همیشه فقط‌خواندنی است و معوقات به جدول مطالبات منتقل می‌شوند.</T></p>
    </Modal>
  );
}
