'use client';
/* کورتکس پلاس — مقایسهٔ زمانی بودجه‌ها با بازهٔ تاریخ شمسی.

   خواستهٔ مالک: «نمودارهای مقایسهٔ بودجه‌ها، قابلیت انتخاب و مقایسه با تعیین تاریخ؛ محورهای افقی و
   عمودی نام‌گذاری؛ فیلتر، به‌خصوص فیلتر تاریخ از … تا … شمسی» — همان الگوی «از تاریخ / تا تاریخ»
   سازندهٔ گزارش کورتکس (DatePicker شمسی).

   داده از GET /reports/timeline: برای هر بودجه، ۱۲ ماه سال مالی با برنامه (مبلغ مؤثر × الگوی فصلی)
   و عملکرد ثبت‌شده. همهٔ مبالغ به ارز/واحد نمایش کاربر (money-display). */
import { useEffect, useMemo, useState } from 'react';
import { Badge, Button, Card, Field, Note, SectionTitle, Table } from '@/components/ui';
import { T } from '@/components/ui/T';
import { DatePicker } from '@/components/ui/DatePicker';
import { AreaTrend, ChartFrame, VBar } from '@/components/charts';
import { useI18n } from '@/lib/i18n';
import { toJalaliParts } from '@/lib/format';
import { budgetApi } from '@/lib/budget/service';
import { STATUS_LABEL, budgetTitle, faNum, mr, toMillion, unitLabel } from '@/lib/budget/meta';
import type { Budget, TimelineItem } from '@/lib/budget/types';
import { useMoneyDisplay } from '@/lib/money-display';
import { errText } from './shared';
import { isCancelled, latestOnly } from '@/lib/async';

type SeriesKey = 'plan_source' | 'actual_source' | 'plan_use' | 'actual_use';
const SERIES: { key: SeriesKey; label: string; color: 'accent' | 'success' | 'primary' | 'danger' }[] = [
  { key: 'plan_source', label: 'برنامهٔ منابع', color: 'accent' },
  { key: 'actual_source', label: 'عملکرد منابع', color: 'success' },
  { key: 'plan_use', label: 'برنامهٔ مصارف', color: 'primary' },
  { key: 'actual_use', label: 'عملکرد مصارف', color: 'danger' },
];
const isoToPeriod = (iso: string) => {
  if (!iso) return '';
  const d = new Date(`${iso}T12:00:00`);
  if (Number.isNaN(d.getTime())) return '';
  const p = toJalaliParts(d);
  return `${p.jy}-${String(p.jm).padStart(2, '0')}`;
};
const periodLabel = (per: string, lang: 'fa' | 'en') => faNum(per.replace('-', '/'), lang);
/* درصد با ممیز فارسی «٫» (پیش‌تر «۶۳.۶٪» با نقطهٔ لاتین) */
const pct = (a: number, b: number, lang: 'fa' | 'en') => {
  const s = ((a / b) * 100).toFixed(1);
  return `${lang === 'fa' ? faNum(s, lang).replace('.', '٫') : s}٪`;
};

export function TimelineCompare({ current, initialIds }: { current?: Budget; initialIds?: string[] }) {
  const { lang } = useI18n();
  useMoneyDisplay();
  const [all, setAll] = useState<Budget[]>([]);
  const [picked, setPicked] = useState<string[]>(initialIds?.length ? initialIds.slice(0, 6) : current ? [current.id] : []);
  const [items, setItems] = useState<TimelineItem[]>([]);
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [on, setOn] = useState<Record<SeriesKey, boolean>>({ plan_source: true, actual_source: true, plan_use: true, actual_use: true });
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    budgetApi.budgets().then((bs) => {
      const sorted = [...bs].sort((a, b) => a.fiscal_year - b.fiscal_year);
      setAll(sorted);
      if (initialIds?.length) {   // از «مقایسه کن» فهرست بودجه‌ها — فقط شناسه‌های همین سازمان
        const ok = initialIds.filter((id) => sorted.some((b) => b.id === id)).slice(0, 6);
        if (ok.length) setPicked(ok);
        return;
      }
      if (!current) { setPicked(sorted.slice(-3).map((b) => b.id)); return; }
      /* پیش‌فرض: همین بودجه و تا دو سال پیش از آن */
      const prev = sorted.filter((b) => b.fiscal_year < current.fiscal_year).slice(-2).map((b) => b.id);
      setPicked([...prev, current.id]);
    }).catch(() => {});
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [current?.id, current?.fiscal_year, (initialIds ?? []).join(',')]);

  /* switchMap + distinctUntilChanged: تغییر انتخاب، درخواست قبلی را لغو می‌کند (AbortController) و
     همان مجموعهٔ بودجه دوباره خوانده نمی‌شود — lib/async.ts */
  const fetchTimeline = useMemo(() => latestOnly((signal: AbortSignal, ids: string[]) => budgetApi.timeline(ids, signal)), []);
  const pickedKey = [...picked].sort().join(',');
  useEffect(() => {
    if (!picked.length) { setItems([]); return; }
    setBusy(true);
    fetchTimeline(picked).then((x) => {
      if (isCancelled(x)) return;
      setItems(x); setErr(''); setBusy(false);
    }).catch((e) => { setErr(errText(e)); setBusy(false); });
    return () => fetchTimeline.cancel();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pickedKey]);

  const pFrom = isoToPeriod(from);
  const pTo = isoToPeriod(to);
  const inRange = (per: string) => (!pFrom || per >= pFrom) && (!pTo || per <= pTo);
  const points = useMemo(() => items.flatMap((it) => it.series.map((s) => ({ ...s, year: it.fiscal_year })))
    .filter((s) => inRange(s.period)).sort((a, b) => (a.period < b.period ? -1 : 1)),
  // eslint-disable-next-line react-hooks/exhaustive-deps
  [items, pFrom, pTo]);
  const chartData = points.map((s) => ({
    name: periodLabel(s.period, lang),
    plan_source: toMillion(s.plan_source), actual_source: toMillion(s.actual_source),
    plan_use: toMillion(s.plan_use), actual_use: toMillion(s.actual_use),
  }));
  const series = SERIES.filter((s) => on[s.key]).map((s) => ({ ...s, label: s.label }));
  const perBudget = items.map((it) => {
    const rows = it.series.filter((s) => inRange(s.period));
    const sum = (k: SeriesKey) => rows.reduce((a, r) => a + Number(r[k] || 0), 0);
    return { it, months: rows.length, plan_source: sum('plan_source'), actual_source: sum('actual_source'), plan_use: sum('plan_use'), actual_use: sum('actual_use') };
  });
  const barData = perBudget.map((x) => ({
    name: faNum(x.it.fiscal_year, lang),
    plan_source: toMillion(x.plan_source), actual_source: toMillion(x.actual_source),
    plan_use: toMillion(x.plan_use), actual_use: toMillion(x.actual_use),
  }));
  const unit = unitLabel(lang);

  /* بازه‌های آماده — شمسی */
  const setYear = (y: number) => {
    const it = items.find((x) => x.fiscal_year === y);
    if (!it) return;
    const first = it.series[0]?.period; const last = it.series[it.series.length - 1]?.period;
    setFrom(periodToIso(first, 1)); setTo(periodToIso(last, 29));
  };
  const lastMonths = (n: number) => {
    const today = new Date();
    const back = new Date(today); back.setMonth(back.getMonth() - n + 1); back.setDate(1);
    setFrom(back.toISOString().slice(0, 10)); setTo(today.toISOString().slice(0, 10));
  };

  return (
    <Card>
      <SectionTitle icon="trend" title="مقایسهٔ زمانی بودجه‌ها"
        sub="بودجه‌ها را انتخاب کنید و بازهٔ تاریخ شمسی را تعیین کنید؛ برنامه (با الگوی فصلی) در برابر عملکرد ثبت‌شده" />

      <div className="grid gap-2 mb-2">
        <div className="flex items-center gap-1 flex-wrap text-sm">
          <span className="text-muted"><T>بودجه‌ها:</T></span>
          {all.map((b) => {
            const sel = picked.includes(b.id);
            return (
              <button key={b.id} type="button" aria-pressed={sel}
                className={`btn btn-sm ${sel ? 'btn-primary' : 'btn-ghost'}`}
                onClick={() => setPicked((s) => (sel ? (s.length > 1 ? s.filter((x) => x !== b.id) : s) : s.length >= 6 ? s : [...s, b.id]))}>
                <span>{budgetTitle(b.title, lang)}</span>
                <Badge tone="default">{STATUS_LABEL[b.status]}</Badge>
              </button>
            );
          })}
        </div>
        <div className="grid gap-2 items-end" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))' }}>
          <Field label="از تاریخ"><DatePicker value={from} onChange={setFrom} ariaLabel="از تاریخ" /></Field>
          <Field label="تا تاریخ"><DatePicker value={to} onChange={setTo} ariaLabel="تا تاریخ" /></Field>
          <div className="flex gap-1 flex-wrap">
            {items.map((x) => <Button key={x.budget_id} size="sm" variant="ghost" onClick={() => setYear(x.fiscal_year)}><T>سال</T> {faNum(x.fiscal_year, lang)}</Button>)}
            <Button size="sm" variant="ghost" onClick={() => lastMonths(6)}><T>۶ ماه اخیر</T></Button>
            <Button size="sm" variant="ghost" onClick={() => { setFrom(''); setTo(''); }}><T>همهٔ بازه</T></Button>
          </div>
        </div>
        <div className="flex gap-1 flex-wrap text-sm items-center">
          <span className="text-muted"><T>سری‌ها:</T></span>
          {SERIES.map((s) => (
            <label key={s.key} className="flex items-center gap-1 btn btn-sm btn-ghost" style={{ cursor: 'pointer' }}>
              <input type="checkbox" checked={on[s.key]} onChange={() => setOn((o) => ({ ...o, [s.key]: !o[s.key] }))} />
              <T>{s.label}</T>
            </label>
          ))}
        </div>
      </div>

      {err && <Note tone="danger">{err}</Note>}
      {!err && !chartData.length && !busy && <Note tone="info"><T>در این بازه داده‌ای نیست؛ بازهٔ تاریخ یا بودجه‌ها را تغییر دهید.</T></Note>}

      {chartData.length > 0 && series.length > 0 && (
        <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(320px, 100%), 1fr))' }}>
          <ChartFrame title="روند ماهانه" sub={`${pFrom ? periodLabel(pFrom, lang) : '…'} تا ${pTo ? periodLabel(pTo, lang) : '…'} — ${unit}`} height={300}>
            <AreaTrend data={chartData} series={series} height={280} unit={unit} xLabel="ماه (سال/ماه شمسی)" yLabel={`مبلغ (${unit})`} />
          </ChartFrame>
          <ChartFrame title="جمع بازه به تفکیک بودجه" sub={unit} height={300}>
            <VBar data={barData} series={series.map((s) => ({ key: s.key, label: s.label }))} height={280}
              unit={unit} xLabel="سال مالی بودجه" yLabel={`مبلغ (${unit})`} />
          </ChartFrame>
        </div>
      )}

      {perBudget.length > 0 && (
        <Table nowrapHead head={['بودجه', 'ماه‌های در بازه', 'برنامهٔ منابع', 'عملکرد منابع', 'تحقق منابع', 'برنامهٔ مصارف', 'عملکرد مصارف', 'جذب مصارف']}>
          {perBudget.map((x) => (
            <tr key={x.it.budget_id}>
              <td className="font-semibold">{budgetTitle(x.it.title, lang)}</td>
              <td className="num">{faNum(x.months, lang)}</td>
              <td className="num">{mr(x.plan_source, lang)}</td>
              <td className="num">{x.it.has_actual ? mr(x.actual_source, lang) : '—'}</td>
              <td className="num">{x.it.has_actual && x.plan_source ? pct(x.actual_source, x.plan_source, lang) : '—'}</td>
              <td className="num">{mr(x.plan_use, lang)}</td>
              <td className="num">{x.it.has_actual ? mr(x.actual_use, lang) : '—'}</td>
              <td className="num">{x.it.has_actual && x.plan_use ? pct(x.actual_use, x.plan_use, lang) : '—'}</td>
            </tr>
          ))}
        </Table>
      )}
      {busy && <div className="text-xs text-muted mt-1"><T>به‌روزرسانی…</T></div>}
    </Card>
  );
}

/** «۱۴۰۵-۰۱» + روز ← ISO میلادی برای DatePicker */
function periodToIso(per: string | undefined, day: number): string {
  if (!per) return '';
  const [jy, jm] = per.split('-').map(Number);
  /* تبدیل شمسی ← میلادی با جست‌وجوی روز (بدون جدول): از تخمین میلادی جلو/عقب می‌رویم تا همان روز شمسی */
  const guess = new Date(Date.UTC(jy + 621 + (jm >= 11 ? 1 : 0), (jm + 1) % 12, 15));
  for (let i = -70; i <= 70; i++) {
    const d = new Date(guess.getTime() + i * 86400000);
    const p = toJalaliParts(d);
    if (p.jy === jy && p.jm === jm && p.jd === Math.min(day, 29)) return d.toISOString().slice(0, 10);
  }
  return '';
}
