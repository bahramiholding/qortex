'use client';
/* پایش ماهانه و هشدارها — بخش ۱۰.
   «هر ماه عملکرد با انتظار تا امروز مقایسه می‌شود، نه با کل سال.»
   ورود عملکرد از حسابداری: فایل CSV/اکسل (کد ردیف، ماه، تعهد، پرداخت یا وصول، شمارهٔ سند). */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import { Badge, Button, Card, Empty, Field, Note, SectionTitle, Select, StatCard, Table } from '@/components/ui';
import { T } from '@/components/ui/T';
import { Opt } from '@/components/ui/T';
import { useI18n } from '@/lib/i18n';
import { fmtDec } from '@/lib/format';
import { budgetApi } from '@/lib/budget/service';
import { JALALI_MONTHS, faNum, monthShort, mr, pctOf, toNum, unitLabel, toMillion } from '@/lib/budget/meta';
import type { BudgetAlert, Monitor } from '@/lib/budget/types';
import { BudgetFrame, MR, MonthlyBars, RatioBar, errText, useBudget, useBudgetMe, useToast } from '@/components/budget/shared';

export default function MonitorPage() {
  const { budget, reload } = useBudget();
  const { can } = useBudgetMe();
  const { lang } = useI18n();
  const notify = useToast();
  const [month, setMonth] = useState<number | undefined>(undefined);
  const [mon, setMon] = useState<Monitor | null>(null);
  const [err, setErr] = useState('');
  const [alerts, setAlerts] = useState<BudgetAlert[]>([]);
  const [side, setSide] = useState<'source' | 'use'>('source');
  const [upErr, setUpErr] = useState<{ row: number; error: string }[]>([]);
  /* ۴۲۲ با کد E01: فایل سالم است ولی تعهد/پرداخت چند ردیف از مانده بیشتر است —
     سرور فهرست ردیف‌ها را می‌دهد؛ کاربر باید ببیند کدام‌ها و از کجا اصلاحیه بسازد. */
  const [overrun, setOverrun] = useState<{ chart_code: string; line_id: string; used: string; available_limit: string }[]>([]);
  const fileRef = useRef<HTMLInputElement>(null);

  const load = useCallback(async () => {
    if (!budget) return;
    /* ماه فقط وقتی فرستاده می‌شود که کاربر انتخابش کرده باشد: ارزیابیِ بی‌ماه همان «امروز» است و
       فقط همان، هشدارهای رفع‌شده را می‌بندد (سرویس: resolve=month is None). */
    try { const m = await budgetApi.monitor(budget.id, month); setMon(m); setErr(''); }
    catch (e) { setErr(errText(e)); }
    budgetApi.alerts(budget.id).then(setAlerts).catch(() => {});
  }, [budget, month]);
  useEffect(() => { void load(); }, [load]);

  const latestAlerts = useMemo(() => {
    const seen = new Set<string>();
    return alerts.filter((a) => { const k = `${a.code}:${a.line_id ?? a.message}`; if (seen.has(k)) return false; seen.add(k); return true; });
  }, [alerts]);

  if (!budget) return <BudgetFrame>{null}</BudgetFrame>;
  if (err && !mon) return <BudgetFrame><Note tone="info">{err}</Note></BudgetFrame>;

  const upload = async (f: File) => {
    setUpErr([]); setOverrun([]);
    try { const r = await budgetApi.uploadActuals(budget.id, f); notify(null, `عملکرد ثبت شد (${faNum(r.imported, lang)} ردیف‌ماه)`); await reload(); await load(); }
    catch (e) {
      const body = (e as { body?: any })?.body;
      if (Array.isArray(body?.errors)) setUpErr(body.errors);
      if (body?.code === 'E01' && Array.isArray(body?.lines)) setOverrun(body.lines);
      notify(e);
    }
  };

  const lines = (mon?.lines ?? []).filter((l) => l.kind === side);
  return (
    <BudgetFrame actions={
      <>
        {can('budget.record_actual') && ['in_execution', 'closing', 'approved'].includes(budget.status) && (
          <>
            <input ref={fileRef} type="file" accept=".csv,.xlsx" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) void upload(f); e.target.value = ''; }} />
            <Button variant="soft" icon="upload" onClick={() => fileRef.current?.click()}>ورود عملکرد (CSV/اکسل)</Button>
          </>
        )}
        <Field label="" className="w-[150px]">
          <Select value={month ?? mon?.month ?? ''} onChange={(e) => setMonth(Number(e.target.value) || undefined)} aria-label="ماه">
            {JALALI_MONTHS.map((m, i) => <Opt key={m} value={i + 1}><T>تا پایان</T> {m}</Opt>)}
          </Select>
        </Field>
      </>
    }>
      {upErr.length > 0 && (
        <Note tone="danger">
          <b><T>فایل رد شد؛ هیچ سطری ثبت نشد:</T></b>
          <ul className="mt-1">{upErr.slice(0, 8).map((x) => <li key={x.row}><T>سطر</T> {faNum(x.row, lang)}: {x.error}</li>)}</ul>
        </Note>
      )}
      {overrun.length > 0 && (
        <Note tone="danger">
          <b><T>فایل رد شد؛ هیچ سطری ثبت نشد — تعهد یا پرداخت این ردیف‌ها از ماندهٔ مصوب بیشتر است (E01):</T></b>
          <ul className="mt-1 grid gap-1">
            {overrun.map((x) => {
              const t = budget.lines.find((l) => l.id === x.line_id)?.title ?? '';
              return (
                <li key={x.line_id} className="flex flex-wrap gap-x-2">
                  <span className="num">{faNum(x.chart_code, lang)}</span><span>{t}:</span>
                  <span><T>ثبت‌شده</T> <b className="num">{mr(x.used, lang)}</b></span>
                  <span className="text-muted">/</span>
                  <span><T>سقف</T> <b className="num">{mr(x.available_limit, lang)}</b></span>
                  <span>{unitLabel(lang)}</span>
                </li>
              );
            })}
          </ul>
          {can('budget.change_request') && budget.status === 'in_execution' && (
            <Link href={`/app/budget/${budget.id}/changes?new=1&lines=${overrun.map((x) => x.line_id).join(',')}`} className="btn btn-soft btn-sm mt-2">
              <T>ساخت جابه‌جایی یا اصلاحیه برای این ردیف‌ها</T>
            </Link>
          )}
        </Note>
      )}
      {mon && (
        <>
          <div className="grid gap-3 grid-cols-1 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard icon="wallet" label={`مصوب جاری مصارف (${unitLabel(lang)})`} value={mr(mon.cards.approved_current_uses, lang)} />
            <StatCard icon="trend" label="تحقق منابع تا امروز" value={pctOf(mon.cards.sources_realization, lang)} tone={toNum(mon.cards.sources_realization) < 0.85 ? 'warning' : 'success'} />
            <StatCard icon="gauge" label="جذب مصارف تا امروز" value={pctOf(mon.cards.uses_absorption, lang)} />
            <StatCard icon={toNum(mon.cards.forecast_balance) >= 0 ? 'arrowUp' : 'arrowDown'}
              label={toNum(mon.cards.forecast_balance) >= 0 ? 'پیش‌بینی مازاد پایان سال' : 'پیش‌بینی کسری پایان سال'}
              value={mr(Math.abs(toNum(mon.cards.forecast_balance)), lang)} tone={toNum(mon.cards.forecast_balance) >= 0 ? 'success' : 'danger'} />
          </div>

          <div className="grid gap-3 lg:grid-cols-2">
            {(['source', 'use'] as const).map((k) => (
              <Card key={k}>
                <SectionTitle icon={k === 'source' ? 'arrowDown' : 'arrowUp'} title={k === 'source' ? 'منابع ماه‌به‌ماه' : 'مصارف ماه‌به‌ماه'} sub="میله = عملکرد · خط‌چین = انتظار" />
                <MonthlyBars months={monthShort(lang)}
                  expected={mon.series.map((r) => toMillion(k === 'source' ? r.expected_source : r.expected_use))}
                  actual={mon.series.map((r) => toMillion(k === 'source' ? r.actual_source : r.actual_use))} />
              </Card>
            ))}
          </div>

          <Card>
            <SectionTitle icon="alert" title="هشدارها" sub="تازه‌ترینِ هر هشدار؛ هر کدام از سیستم اعلان کورتکس هم فرستاده شده" />
            {latestAlerts.length === 0 ? <Empty icon="check" title="هشداری نیست" /> : (
              <ul className="grid gap-2">
                {latestAlerts.map((a, i) => (
                  <li key={i} className="glass-sm p-2 flex items-start gap-2 flex-wrap text-sm">
                    <Badge tone={a.severity === 'critical' ? 'danger' : 'warning'}>{a.code}</Badge>
                    <span className="flex-1 min-w-[200px]">{faNum(a.message, lang)}</span>
                    {a.change_prefill && can('budget.change_request') && budget.status === 'in_execution' && (
                      <Link href={`/app/budget/${budget.id}/changes?new=1&lines=${a.change_prefill.line_ids.join(',')}`} className="btn btn-soft btn-sm">
                        <T>ساخت درخواست اصلاحیه</T>
                      </Link>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card pad={false}>
            <div className="p-3 flex items-center gap-2 flex-wrap">
              <SectionTitle icon="grid" title="ردیف‌ها" />
              <span className="flex-1" />
              <Button size="sm" variant={side === 'source' ? 'primary' : 'ghost'} onClick={() => setSide('source')}>منابع</Button>
              <Button size="sm" variant={side === 'use' ? 'primary' : 'ghost'} onClick={() => setSide('use')}>مصارف</Button>
            </div>
            <div className="hidden md:block">
              <Table head={['کد', 'عنوان', 'مصوب جاری', 'انتظار تا امروز', 'عملکرد', 'تحقق', side === 'use' ? 'ماندهٔ قابل مصرف' : 'پیش‌بینی پایان سال']}>
                {lines.map((l) => (
                  <tr key={l.line_id}>
                    <td className="num">{faNum(l.chart_code, lang)}</td>
                    <td><T>{l.title}</T></td>
                    <td><MR v={l.approved_current} /></td>
                    <td><MR v={l.expected_to_date} /></td>
                    <td><MR v={l.actual_to_date} /></td>
                    <td className="w-[140px]"><div className="flex items-center gap-1"><RatioBar value={l.realization ? Number(l.realization) : null} warnBelow={side === 'source' ? 0.85 : undefined} /><span className="num text-xs">{pctOf(l.realization, lang)}</span></div></td>
                    <td><MR v={side === 'use' ? l.available : l.forecast} /></td>
                  </tr>
                ))}
              </Table>
            </div>
            <div className="md:hidden grid gap-2 p-2">
              {lines.map((l) => (
                <div key={l.line_id} className="line-card">
                  <div className="flex items-center gap-2"><span className="num text-xs text-muted">{faNum(l.chart_code, lang)}</span><span className="font-semibold flex-1 truncate"><T>{l.title}</T></span></div>
                  <div className="flex justify-between text-xs mt-1"><span className="text-muted"><T>انتظار</T></span><MR v={l.expected_to_date} /></div>
                  <div className="flex justify-between text-xs"><span className="text-muted"><T>عملکرد</T></span><MR v={l.actual_to_date} /></div>
                  <div className="flex items-center gap-2 mt-1"><RatioBar value={l.realization ? Number(l.realization) : null} warnBelow={0.85} /><span className="num text-xs">{pctOf(l.realization, lang)}</span></div>
                </div>
              ))}
            </div>
          </Card>

          {mon.projects.length > 0 && (
            <Card>
              <SectionTitle icon="building" title="پروژه‌ها — ارزش کسب‌شده" sub="SPI زیر ۰٫۸ یا CPI زیر ۰٫۹ هشدار M04" />
              <Table head={['پروژه', 'سهم امسال', 'PV', 'EV', 'AC', 'SPI', 'CPI', 'EAC']}>
                {mon.projects.map((p) => (
                  <tr key={p.id}>
                    <td><T>{p.title}</T></td><td><MR v={p.k_y} /></td><td><MR v={p.pv} /></td><td><MR v={p.ev} /></td><td><MR v={p.ac} /></td>
                    <td><Badge tone={p.spi && Number(p.spi) < 0.8 ? 'danger' : 'success'}>{p.spi ? fmtDec(Number(p.spi), 2, lang) : '—'}</Badge></td>
                    <td><Badge tone={p.cpi && Number(p.cpi) < 0.9 ? 'danger' : 'success'}>{p.cpi ? fmtDec(Number(p.cpi), 2, lang) : '—'}</Badge></td>
                    <td><MR v={p.eac} /></td>
                  </tr>
                ))}
              </Table>
            </Card>
          )}
        </>
      )}
    </BudgetFrame>
  );
}
