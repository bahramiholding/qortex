'use client';
/* جزئیات یک ردیف — «هر عدد قابل‌کلیک است و نشان می‌دهد از کدام محرک و
   فرمول آمده» (بخش ۱۳). چهار برگه: محاسبه، محرک، مشخصات، تاریخچه. */
import { useEffect, useState } from 'react';
import { Badge, Button, Empty, Field, Input, Modal, Note, Select, Tabs, Textarea } from '@/components/ui';
import { T } from '@/components/ui/T';
import { Opt } from '@/components/ui/T';
import { useI18n } from '@/lib/i18n';
import { fmtDateTime } from '@/lib/format';
import { budgetApi } from '@/lib/budget/service';
import { METHODS, faNum, formToParams, methodsFor, moneyIn, moneyOut, paramsToForm, pctOf, rl } from '@/lib/budget/meta';
import type { Activity, BudgetLine, BudgetView, HistoryItem } from '@/lib/budget/types';
import { DriverForm } from './DriverForm';
import { MR, useBudgetMe, useToast } from './shared';

export function LineDrawer({ budget, line, activities, onClose, onSaved }: {
  budget: BudgetView; line: BudgetLine | null; activities: Activity[];
  onClose: () => void; onSaved: () => Promise<void> | void;
}) {
  const { lang } = useI18n();
  const { can, unitOnly, me } = useBudgetMe();
  const notify = useToast();
  const [tab, setTab] = useState('calc');
  const [method, setMethod] = useState('manual');
  const [form, setForm] = useState<Record<string, any>>({});
  const [info, setInfo] = useState({ title: '', note: '', collection_rate: '', activity_id: '', amount: '' });
  const [hist, setHist] = useState<HistoryItem[] | null>(null);
  const [busy, setBusy] = useState(false);
  /* تأیید حذف داخل خودِ مودال — نه window.confirm که در PWA نصب‌شده و
     قاب‌های امن ممکن است بی‌صدا false برگرداند. */
  const [confirmDel, setConfirmDel] = useState(false);

  const draft = budget.status === 'draft' || budget.status === 'returned';
  const mineUnit = !unitOnly('budget.edit_draft') || (line?.activity_id && activities.find((a) => a.id === line.activity_id)?.owner_unit_id === me?.unit_id);
  const editable = draft && can('budget.edit_draft') && !!mineUnit;

  useEffect(() => {
    if (!line) return;
    setTab('calc');
    setHist(null);
    setConfirmDel(false);
    const m = line.driver?.method ?? 'manual';
    setMethod(m);
    setForm(m === 'manual' ? { amount: moneyOut(line.amount_proposed) } : paramsToForm(m, line.driver?.params ?? {}));
    setInfo({ title: line.title, note: line.note ?? '', collection_rate: line.collection_rate ?? '', activity_id: line.activity_id ?? '',
      amount: moneyOut(line.amount_proposed) });
  }, [line]);

  useEffect(() => {
    if (tab !== 'history' || !line || hist) return;
    budgetApi.history(budget.id, line.id).then(setHist).catch(() => setHist([]));
  }, [tab, line, hist, budget.id]);

  if (!line) return null;
  const res = line.driver?.result;
  const methods = methodsFor((line.kind ?? 'use') as 'source' | 'use', line.class);
  const askCollection = line.kind === 'source' && (METHODS[method]?.collection === 'required' || METHODS[method]?.collection === 'optional');

  const saveDriver = async () => {
    setBusy(true);
    try {
      if (method === 'manual') {
        await budgetApi.updateLine(budget.id, line.id, { driver: null });
        await budgetApi.updateLine(budget.id, line.id, { amount_proposed: moneyIn(form.amount ?? '0') });
      } else {
        const body: Record<string, unknown> = { driver: { method, params: formToParams(method, form) } };
        /* نرخ وصول کنار محرک: روش‌های «وصول لازم» بدون آن حساب نمی‌شوند (B11 و بخش ۶٫۳) —
           کاربر نباید برای فهمیدن این به برگهٔ «مشخصات» برود. */
        if (askCollection && info.collection_rate !== (line.collection_rate ?? '')) body.collection_rate = info.collection_rate || null;
        await budgetApi.updateLine(budget.id, line.id, body);
        if (method !== 'projects') await budgetApi.computeLine(budget.id, line.id);
      }
      notify(null, 'محرک ذخیره و مبلغ دوباره حساب شد');
      await onSaved();
      setTab('calc');
    } catch (e) { notify(e); } finally { setBusy(false); }
  };

  const saveInfo = async () => {
    setBusy(true);
    try {
      const body: Record<string, unknown> = { title: info.title, note: info.note || null, activity_id: info.activity_id || null };
      if (line.kind === 'source') body.collection_rate = info.collection_rate || null;
      await budgetApi.updateLine(budget.id, line.id, body);
      notify(null, 'ردیف ذخیره شد');
      await onSaved();
    } catch (e) { notify(e); } finally { setBusy(false); }
  };

  const remove = async () => {
    if (!confirmDel) { setConfirmDel(true); return; }
    setBusy(true);
    try { await budgetApi.deleteLine(budget.id, line.id); notify(null, 'ردیف حذف شد'); await onSaved(); onClose(); }
    catch (e) { notify(e); } finally { setBusy(false); }
  };

  return (
    <Modal open={!!line} onClose={onClose} wide title={`${faNum(line.chart_code, lang)} — ${line.title}`}
      footer={tab === 'driver' && editable ? (
        <Button variant="primary" icon="check" loading={busy} onClick={saveDriver}>ذخیره و محاسبه</Button>
      ) : tab === 'info' && editable ? (
        <>
          <Button variant="primary" icon="save" loading={busy} onClick={saveInfo}>ذخیره</Button>
          <Button variant="danger" icon="trash" disabled={busy} onClick={remove}>{confirmDel ? 'تأیید حذف — برگشت‌ناپذیر' : 'حذف ردیف'}</Button>
        </>
      ) : undefined}>
      <div className="flex gap-2 flex-wrap mb-3">
        <Badge tone="accent">{line.kind === 'source' ? 'منبع' : 'مصرف'}</Badge>
        {line.class && <Badge>{line.class === 'opex' ? 'جاری' : line.class === 'capex' ? 'عمرانی' : 'مالی'}</Badge>}
        {line.is_sustainable && <Badge tone="success">پایدار</Badge>}
        {!line.is_cash && <Badge tone="warning">غیرنقدی</Badge>}
        {line.is_carry_over && <Badge tone="warning">تعهد منتقل‌شده</Badge>}
        {line.driver && <Badge>{METHODS[line.driver.method]?.label ?? line.driver.method}</Badge>}
      </div>
      <div className="grid gap-2 mb-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))' }}>
        <Stat label="پیشنهادی" v={line.amount_proposed} />
        <Stat label="مصوب" v={line.amount_approved} />
        <Stat label="مصوب جاری" v={line.amount_current} />
        {line.kind === 'source' && <Stat label="قابل‌وصول" v={line.amount_collectible} />}
      </div>
      <Tabs active={tab} onChange={setTab} tabs={[
        { key: 'calc', label: 'محاسبه', icon: 'percent' },
        { key: 'driver', label: 'محرک', icon: 'settings' },
        { key: 'info', label: 'مشخصات', icon: 'info' },
        { key: 'history', label: 'تاریخچه', icon: 'clock' },
      ]} />

      {tab === 'calc' && (res ? (
        <div className="grid gap-2">
          <ol className="calc-steps">
            {res.steps.map((s, i) => (
              <li key={i}>
                <span className="flex-1 min-w-0"><span className="font-semibold">{s.label}</span>
                  {s.formula && <span className="text-xs text-muted num block truncate" dir="ltr">{s.formula}</span>}</span>
                <span className="num font-bold">{s.value === null ? '—' : faNum(Number(s.value).toLocaleString('en-US', { maximumFractionDigits: Math.abs(Number(s.value)) >= 1000 ? 0 : 4 }).replace(/,/g, lang === 'fa' ? '٬' : ','), lang)}</span>
              </li>
            ))}
          </ol>
          {res.extra?.proposed_rate && (
            <Note tone="info"><T>نرخ پیشنهادی حق شارژ:</T> <b className="num">{rl(res.extra.proposed_rate, lang)}</b> <T>ریال برای هر متر وزنی در ماه</T>
              {res.extra.current_rate ? <> — <T>تغییر نسبت به نرخ فعلی</T> <b className="num">{pctOf(res.extra.rate_change_pct, lang)}</b></> : null}</Note>
          )}
          {res.extra?.realism?.optimistic && <Note tone="warning">{res.extra.realism.reasons.join('؛ ')}</Note>}
          {res.warnings?.map((w, i) => <Note key={i} tone="warning">{w}</Note>)}
          <p className="text-xs text-muted"><T>مبالغ گام‌های محاسبه به ریال‌اند؛ نرخ‌ها کسر اعشاری.</T></p>
        </div>
      ) : (
        <Empty icon="percent" title={line.driver ? 'هنوز محاسبه نشده' : 'مبلغ این ردیف دستی است'}
          hint={line.driver ? 'از برگهٔ «محرک» ذخیره و محاسبه کنید.' : 'برای ساخت مبلغ از فرمول، در برگهٔ «محرک» روشی انتخاب کنید.'} />
      ))}

      {tab === 'driver' && (
        <div className="grid gap-3">
          {!editable && <Note tone="info">{draft ? 'برای این ردیف مجوز ویرایش ندارید.' : 'بودجه قفل است؛ تغییر از مسیر «تغییرات».'}</Note>}
          <Field label="روش محرک">
            <Select value={method} disabled={!editable} onChange={(e) => {
              const m = e.target.value; setMethod(m);
              setForm(m === line.driver?.method ? paramsToForm(m, line.driver?.params ?? {}) : m === 'manual' ? { amount: info.amount } : {});
            }}>
              {methods.map((m) => <Opt key={m} value={m}>{METHODS[m].label}</Opt>)}
            </Select>
          </Field>
          <DriverForm method={method} form={form} onChange={setForm} disabled={!editable} />
          {askCollection && (
            <Field label="نرخ وصول این ردیف" hint={METHODS[method]?.collection === 'required' ? 'لازم — بدون سابقهٔ عملکرد، سامانه عدد پیش‌فرض نمی‌گذارد' : 'اختیاری'}>
              <Input ltr disabled={!editable} value={info.collection_rate} placeholder="0.85"
                onChange={(e) => setInfo({ ...info, collection_rate: e.target.value.replace(/[^\d.]/g, '') })} />
            </Field>
          )}
          {method === 'projects' && <Note tone="info">مبلغ این ردیف از کارت‌های پروژه در برگهٔ «پروژه‌های عمرانی» ساخته می‌شود.</Note>}
        </div>
      )}

      {tab === 'info' && (
        <fieldset disabled={!editable} className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
          <Field label="عنوان"><Input value={info.title} onChange={(e) => setInfo({ ...info, title: e.target.value })} /></Field>
          <Field label="فعالیت (درخت عملکردی)">
            <Select value={info.activity_id} onChange={(e) => setInfo({ ...info, activity_id: e.target.value })}>
              <Opt value="">—</Opt>
              {activities.map((a) => <Opt key={a.id} value={a.id}>{a.program} › {a.title}</Opt>)}
            </Select>
          </Field>
          {line.kind === 'source' && (
            <Field label="نرخ وصول" hint="بدون سابقه، سامانه عدد پیش‌فرض نمی‌گذارد">
              <Input ltr value={info.collection_rate} onChange={(e) => setInfo({ ...info, collection_rate: e.target.value })} placeholder="0.80" />
            </Field>
          )}
          <Field label="یادداشت" className="col-span-full"><Textarea rows={3} value={info.note} onChange={(e) => setInfo({ ...info, note: e.target.value })} /></Field>
        </fieldset>
      )}

      {tab === 'history' && (hist === null ? <div className="text-sm text-muted"><T>در حال بارگذاری…</T></div> : hist.length === 0
        ? <Empty icon="clock" title="تاریخچه‌ای ثبت نشده" />
        : (
          <ul className="grid gap-1">
            {hist.map((h, i) => (
              <li key={i} className="glass-sm p-2 text-sm flex gap-2 flex-wrap items-center">
                <span className="font-semibold">{h.actor_name || '—'}</span>
                <span className="text-xs text-muted">{h.at ? fmtDateTime(h.at, lang) : ''}</span>
                <Badge>{h.action}</Badge>
                {h.field && <span className="text-xs">{h.field}: <span className="num" dir="ltr">{h.old ?? '∅'} → {h.new ?? '∅'}</span></span>}
              </li>
            ))}
          </ul>
        ))}
    </Modal>
  );
}

function Stat({ label, v }: { label: string; v: string | null }) {
  return (
    <div className="glass-sm p-2">
      <div className="text-xs text-muted"><T>{label}</T></div>
      <MR v={v} strong />
    </div>
  );
}
