'use client';
/* مقایسه با سال‌های قبل — بخش ۱۱ سند («مقایسهٔ چندساله» و «مقایسه با مصوب و عملکرد سال قبل» در لایحه).
   سطح ۱ و ۲ کدینگ: مصوب جاری و عملکرد هر سال کنار مبلغ همین بودجه (پیش از تصویب «پیشنهادی»، پس از آن «مصوب جاری»).
   پایهٔ «تغییر» سال درست قبل است؛ رشد نسبت به *عملکرد* معنادارتر از رشد نسبت به مصوب است
   (همان منطق محرک رشد — بخش ۵: «پایهٔ عملکرد، نه مصوب، تا بودجهٔ غیرواقعی تکرار نشود»). */
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Badge, Button, Card, Empty, Note, SectionTitle, StatCard, Table } from '@/components/ui';
import { T } from '@/components/ui/T';
import { useI18n } from '@/lib/i18n';
import { budgetApi } from '@/lib/budget/service';
import { STATUS_LABEL, faNum, mr, pctOf, toNum, unitLabel } from '@/lib/budget/meta';
import type { Budget, CompareData, CompareRow } from '@/lib/budget/types';
import { BudgetFrame, MR, errText, useBudget, useToast } from '@/components/budget/shared';
import { TimelineCompare } from '@/components/budget/TimelineCompare';
import { useMoneyDisplay } from '@/lib/money-display';

const growth = (now: number, base: number) => (base > 0 ? now / base - 1 : null);

export default function ComparePage() {
  const { budget } = useBudget();
  const { lang } = useI18n();
  useMoneyDisplay();   // ارز/واحد نمایش
  const notify = useToast();
  const [all, setAll] = useState<Budget[]>([]);
  const [years, setYears] = useState<number[] | null>(null);
  const [data, setData] = useState<CompareData | null>(null);
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => { budgetApi.budgets().then(setAll).catch(() => {}); }, []);

  /* سال‌هایی که بودجهٔ مصوب‌شده دارند (حداکثر چهار سال پیش از این بودجه) */
  const candidates = useMemo(() => {
    if (!budget) return [];
    const ok = new Set(['approved', 'in_execution', 'closing', 'closed']);
    return [...new Set(all.filter((b) => ok.has(b.status) && b.fiscal_year < budget.fiscal_year).map((b) => b.fiscal_year))]
      .sort((a, b) => b - a).slice(0, 4).sort((a, b) => a - b);
  }, [all, budget]);

  const load = useCallback(async () => {
    if (!budget) return;
    setBusy(true);
    try { setData(await budgetApi.compare(budget.id, years ?? undefined)); setErr(''); }
    catch (e) { setErr(errText(e)); } finally { setBusy(false); }
  }, [budget, years]);
  useEffect(() => { void load(); }, [load]);

  if (!budget) return <BudgetFrame>{null}</BudgetFrame>;

  const yrs = (data?.years ?? []).filter((y) => y.budget_id);
  const prev = yrs.length ? yrs[yrs.length - 1] : null;
  const pk = prev ? String(prev.year) : '';
  const basisLabel = ['draft', 'returned', 'submitted', 'under_review'].includes(budget.status) ? 'پیشنهادی' : 'مصوب جاری';
  const rows = data?.rows ?? [];
  const sec = (kind: 'source' | 'use') => rows.filter((r) => r.level === 1 && r.kind === kind);
  const sum = (rs: CompareRow[], f: (r: CompareRow) => string | null | undefined) => rs.reduce((a, r) => a + toNum(f(r)), 0);
  const totals = (kind: 'source' | 'use') => {
    const rs = sec(kind);
    return {
      now: sum(rs, (r) => r.current),
      approved: sum(rs, (r) => r.values[pk]?.approved),
      actual: sum(rs, (r) => r.values[pk]?.actual),
    };
  };
  const toggle = (y: number) => {
    const cur = years ?? yrs.map((x) => x.year);
    const next = cur.includes(y) ? cur.filter((x) => x !== y) : [...cur, y].sort((a, b) => a - b);
    setYears(next.length ? next : cur);
  };
  const shown = years ?? yrs.map((x) => x.year);

  return (
    <BudgetFrame actions={
      <Button variant="soft" icon="download" onClick={() => budgetApi.downloadCompare(budget.id, years ?? undefined).catch(notify)}>اکسل مقایسه</Button>
    }>
      {/* کورتکس پلاس — مقایسهٔ زمانی با انتخاب بودجه و بازهٔ تاریخ شمسی */}
      <TimelineCompare current={budget} />

      {candidates.length > 0 && (
        <div className="flex items-center gap-2 flex-wrap text-sm">
          <span className="text-muted"><T>سال‌های مقایسه:</T></span>
          {candidates.map((y) => (
            <button key={y} type="button" className={`btn btn-sm ${shown.includes(y) ? 'btn-primary' : 'btn-ghost'}`} aria-pressed={shown.includes(y)} onClick={() => toggle(y)}>
              <span className="num">{faNum(y, lang)}</span>
            </button>
          ))}
        </div>
      )}
      {err && <Note tone="danger">{err}</Note>}
      {!data && !err && <Card><div className="text-sm text-muted"><T>در حال بارگذاری…</T></div></Card>}
      {data && !prev && (
        <Empty icon="layers" title="بودجهٔ مصوبی از سال‌های قبل نیست"
          hint={`برای مقایسه، بودجهٔ سال ${faNum(budget.fiscal_year - 1, lang)} باید تصویب شده باشد. بودجهٔ سال قبل را بسازید و از گردش تصویب بگذرانید، یا عملکردش را از حسابداری وارد کنید.`} />
      )}
      {data && prev && (
        <>
          {!prev.has_actual && <Note tone="info"><T>برای سال</T> <span className="num">{faNum(prev.year, lang)}</span> <T>هنوز عملکردی ثبت نشده؛ ستون عملکرد صفر است.</T></Note>}
          {prev.status === 'in_execution' && prev.has_actual && <Note tone="info"><T>سال</T> <span className="num">{faNum(prev.year, lang)}</span> <T>هنوز در اجراست؛ عملکرد آن تا آخرین ماه ثبت‌شده است، نه کل سال.</T></Note>}

          <div className="grid gap-3 grid-cols-1 sm:grid-cols-2 xl:grid-cols-4">
            {(['source', 'use'] as const).map((k) => {
              const t = totals(k);
              const gA = growth(t.now, t.approved);
              const gR = growth(t.now, t.actual);
              return [
                <StatCard key={`${k}n`} icon={k === 'source' ? 'arrowDown' : 'arrowUp'}
                  label={`${k === 'source' ? 'منابع' : 'مصارف'} ${faNum(budget.fiscal_year, lang)} — ${basisLabel}`} value={mr(t.now, lang)} sub={unitLabel(lang)} />,
                <StatCard key={`${k}g`} icon="trend"
                  label={`تغییر ${k === 'source' ? 'منابع' : 'مصارف'} نسبت به ${faNum(prev.year, lang)}`}
                  value={gA === null ? '—' : pctOf(gA, lang)}
                  sub={gR === null ? undefined : `${lang === 'fa' ? 'نسبت به عملکرد:' : 'vs actual:'} ${pctOf(gR, lang)}`}
                  tone={gA !== null && Math.abs(gA) > 0.5 ? 'warning' : undefined} />,
              ];
            })}
          </div>

          <Card>
            <SectionTitle icon="layers" title="بخش‌های کدینگ" sub={`مصوب و عملکرد ${faNum(prev.year, lang)} در برابر ${basisLabel} ${faNum(budget.fiscal_year, lang)}`} />
            <SectionBars rows={rows.filter((r) => r.level === 1)} pk={pk} prevYear={prev.year} year={budget.fiscal_year} basis={basisLabel} />
          </Card>

          <Card pad={false}>
            <div className="p-3"><SectionTitle icon="grid" title="ردیف‌ها — سطح ۱ و ۲" sub={`مبالغ به ${unitLabel(lang)}`} /></div>
            <div className="hidden md:block">
              <Table head={['کد', 'عنوان', ...yrs.flatMap((y) => [`مصوب ${faNum(y.year, lang)}`, `عملکرد ${faNum(y.year, lang)}`]), `${basisLabel} ${faNum(budget.fiscal_year, lang)}`, 'تغییر / مصوب', 'تغییر / عملکرد']}>
                {rows.map((r) => {
                  const now = toNum(r.current);
                  const gA = growth(now, toNum(r.values[pk]?.approved));
                  const gR = growth(now, toNum(r.values[pk]?.actual));
                  return (
                    <tr key={r.code} className={r.level === 1 ? 'font-bold' : undefined} style={r.level === 1 ? { background: 'rgb(var(--accent) / .06)' } : undefined}>
                      <td className="num">{faNum(r.code, lang)}</td>
                      <td style={r.level > 1 ? { paddingInlineStart: 18 } : undefined}><T>{r.title}</T></td>
                      {yrs.flatMap((y) => [
                        <td key={`${y.year}a`}><MR v={r.values[String(y.year)]?.approved ?? 0} /></td>,
                        <td key={`${y.year}r`}><MR v={r.values[String(y.year)]?.actual ?? 0} /></td>,
                      ])}
                      <td><MR v={r.current} strong /></td>
                      <td><Delta g={gA} /></td>
                      <td><Delta g={gR} /></td>
                    </tr>
                  );
                })}
              </Table>
            </div>
            <div className="md:hidden grid gap-2 p-2">
              {rows.map((r) => {
                const now = toNum(r.current);
                const gA = growth(now, toNum(r.values[pk]?.approved));
                const gR = growth(now, toNum(r.values[pk]?.actual));
                return (
                  <div key={r.code} className="line-card" style={r.level === 1 ? { borderColor: 'rgb(var(--accent) / .45)' } : undefined}>
                    <div className="flex items-center gap-2">
                      <span className="num text-xs text-muted">{faNum(r.code, lang)}</span>
                      <span className={`flex-1 min-w-0 truncate ${r.level === 1 ? 'font-extrabold' : 'font-semibold'}`}><T>{r.title}</T></span>
                    </div>
                    <div className="grid grid-cols-3 gap-1 text-xs mt-2">
                      <div><div className="text-muted"><T>مصوب</T> <span className="num">{faNum(prev.year, lang)}</span></div><MR v={r.values[pk]?.approved ?? 0} /></div>
                      <div><div className="text-muted"><T>عملکرد</T> <span className="num">{faNum(prev.year, lang)}</span></div><MR v={r.values[pk]?.actual ?? 0} /></div>
                      <div><div className="text-muted"><T>{basisLabel}</T> <span className="num">{faNum(budget.fiscal_year, lang)}</span></div><MR v={r.current} strong /></div>
                    </div>
                    <div className="flex gap-3 text-xs mt-1">
                      <span className="text-muted"><T>تغییر / مصوب</T> <Delta g={gA} /></span>
                      <span className="text-muted"><T>تغییر / عملکرد</T> <Delta g={gR} /></span>
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>
          {busy && <div className="text-xs text-muted"><T>به‌روزرسانی…</T></div>}
          <p className="text-xs text-muted">
            <T>وضعیت سال‌ها:</T>{' '}
            {yrs.map((y, i) => <span key={y.year}>{i ? '، ' : ''}<span className="num">{faNum(y.year, lang)}</span> {STATUS_LABEL[y.status as keyof typeof STATUS_LABEL] ?? y.status}</span>)}
          </p>
        </>
      )}
    </BudgetFrame>
  );
}

function Delta({ g }: { g: number | null }) {
  const { lang } = useI18n();
  if (g === null) return <span className="text-muted">—</span>;
  const tone = Math.abs(g) > 0.5 ? 'warning' : g >= 0 ? 'success' : 'danger';
  return <Badge tone={tone}><span className="num" dir="ltr">{g > 0 ? '+' : ''}{pctOf(g, lang)}</span></Badge>;
}

/* میلهٔ افقی سه‌تایی برای هر بخش سطح ۱ — بدون کتابخانه؛ رنگ از متغیرهای تم در style */
function SectionBars({ rows, pk, prevYear, year, basis }: { rows: CompareRow[]; pk: string; prevYear: number; year: number; basis: string }) {
  const { lang } = useI18n();
  const max = Math.max(1, ...rows.flatMap((r) => [toNum(r.values[pk]?.approved), toNum(r.values[pk]?.actual), toNum(r.current)]));
  const bars = [
    { k: 'a', label: `مصوب ${faNum(prevYear, lang)}`, color: 'rgb(var(--text-2) / .45)', v: (r: CompareRow) => toNum(r.values[pk]?.approved) },
    { k: 'r', label: `عملکرد ${faNum(prevYear, lang)}`, color: 'rgb(var(--success) / .7)', v: (r: CompareRow) => toNum(r.values[pk]?.actual) },
    { k: 'c', label: `${basis} ${faNum(year, lang)}`, color: 'rgb(var(--accent))', v: (r: CompareRow) => toNum(r.current) },
  ];
  return (
    <div className="grid gap-3">
      <div className="flex gap-3 flex-wrap text-xs text-muted">
        {bars.map((b) => <span key={b.k} className="flex items-center gap-1"><span style={{ width: 12, height: 8, borderRadius: 2, background: b.color, display: 'inline-block' }} />{b.label}</span>)}
      </div>
      {rows.map((r) => (
        <div key={r.code} className="grid gap-1">
          <div className="text-sm font-semibold"><span className="num text-muted">{faNum(r.code, lang)}</span> · {r.title}</div>
          {bars.map((b) => (
            <div key={b.k} className="flex items-center gap-2">
              <div className="flex-1 min-w-0" style={{ background: 'rgb(var(--line) / .5)', borderRadius: 4, height: 10 }}>
                <div style={{ width: `${(b.v(r) / max) * 100}%`, background: b.color, height: '100%', borderRadius: 4 }} />
              </div>
              <span className="text-xs num shrink-0" style={{ minWidth: 92, textAlign: 'end' }}>{mr(b.v(r), lang)}</span>
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
