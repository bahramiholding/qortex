'use client';
/* بودجهٔ سالانه — فهرست بودجه‌ها بر حسب سال و وضعیت + داشبورد سال جاری (بخش ۱۱).
   داشبورد: چهار کارت (مصوب جاری کل، تحقق منابع تا امروز، جذب مصارف تا امروز،
   پیش‌بینی کسری یا مازاد)، نمودار ماهانهٔ انتظار در برابر عملکرد، پنج ردیف با
   بیشترین انحراف و هشدارها. */
import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Badge, Button, Card, Empty, Field, Note, SectionTitle, Select, Skeleton, StatCard, Table } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { T } from '@/components/ui/T';
import { Opt } from '@/components/ui/T';
import { useI18n } from '@/lib/i18n';
import { fmtDate } from '@/lib/format';
import { budgetApi } from '@/lib/budget/service';
import { JALALI_MONTHS, PROFILE_LABEL, faNum, monthShort, mr, pctOf, toNum, budgetTitle, unitLabel, toMillion } from '@/lib/budget/meta';
import type { Budget, BudgetAlert, BudgetProfile, Monitor, ProfileKind } from '@/lib/budget/types';
import { MR, MonthlyBars, StatusBadge, useBudgetMe, useToast } from '@/components/budget/shared';

export default function BudgetHome() {
  const { me, can, unitOnly } = useBudgetMe();
  const { lang } = useI18n();
  const notify = useToast();
  const router = useRouter();
  const [budgets, setBudgets] = useState<Budget[] | null>(null);
  const [profile, setProfile] = useState<BudgetProfile | null | undefined>(undefined);
  const [mon, setMon] = useState<Monitor | null>(null);
  const [alerts, setAlerts] = useState<BudgetAlert[]>([]);
  const [kind, setKind] = useState<ProfileKind>('estate_service');
  const [busy, setBusy] = useState(false);
  /* انتخاب برای مقایسه (۲ تا ۶ بودجه) */
  const [pick, setPick] = useState<string[]>([]);
  const togglePick = (id: string) => setPick((s) => (s.includes(id) ? s.filter((x) => x !== id) : s.length >= 6 ? s : [...s, id]));
  const compare = () => router.push(`/app/budget/compare?ids=${pick.join(',')}`);

  useEffect(() => {
    if (!me) return;
    Promise.all([budgetApi.budgets(), budgetApi.profile()])
      .then(([b, p]) => { setBudgets(b); setProfile(p); })
      .catch((e) => { notify(e); setBudgets([]); setProfile(null); });
  }, [me, notify]);

  const current = useMemo(() => (budgets ?? []).find((b) => ['in_execution', 'approved', 'closing'].includes(b.status)) ?? null, [budgets]);
  useEffect(() => {
    if (!current) { setMon(null); return; }
    budgetApi.monitor(current.id).then(setMon).catch(() => setMon(null));
    budgetApi.alerts(current.id).then((a) => {
      // هر هشدار ماهانه تکرار می‌شود؛ در داشبورد فقط تازه‌ترینِ هر (کد، ردیف)
      const seen = new Set<string>();
      setAlerts(a.filter((x) => { const k = `${x.code}:${x.line_id ?? x.message}`; if (seen.has(k)) return false; seen.add(k); return true; }));
    }).catch(() => setAlerts([]));
  }, [current]);

  const createProfile = async () => {
    setBusy(true);
    try { setProfile(await budgetApi.saveProfile({ kind })); notify(null, 'پروفایل بودجه ساخته شد'); }
    catch (e) { notify(e); } finally { setBusy(false); }
  };

  if (!me || budgets === null || profile === undefined) {
    return <div className="grid gap-3"><Skeleton h={56} /><div className="grid gap-3 md:grid-cols-4">{[1, 2, 3, 4].map((i) => <Skeleton key={i} h={86} />)}</div><Skeleton h={260} /></div>;
  }

  const monthLabels = monthShort(lang);

  return (
    <div className="grid gap-4 min-w-0">
      <PageHeader icon="wallet" title="بودجهٔ سالانه"
        sub={profile ? `${PROFILE_LABEL[profile.kind]} · ${me.org_name}` : 'منابع و مصارف، تصویب، پایش و تفریغ'}
        action={
          <div className="flex gap-2 flex-wrap">
            {/* کورتکس پلاس — قالب بارگذاری بدون فرمول و پشتیبان کامل بودجهٔ همین سازمان */}
            {profile && <Button variant="ghost" icon="download" onClick={() => budgetApi.downloadTemplate().catch(notify)}><T>قالب اکسل بارگذاری</T></Button>}
            {can('budget.manage') && <Button variant="ghost" icon="archive" onClick={() => budgetApi.downloadBackup().then(() => notify(null, 'پشتیبان کامل بودجهٔ سازمان دریافت شد.')).catch(notify)}><T>پشتیبان‌گیری</T></Button>}
            {can('budget.manage') && <Link href="/app/budget/settings"><Button variant="soft" icon="settings">تنظیمات بودجه</Button></Link>}
            {profile && can('budget.edit_draft') && !unitOnly('budget.edit_draft') && (
              <Link href="/app/budget/new"><Button variant="primary" icon="plus">بودجهٔ تازه</Button></Link>
            )}
          </div>
        } />

      {!profile && (
        can('budget.manage') ? (
          <Card className="animate-in">
            <SectionTitle icon="sparkles" title="راه‌اندازی پروفایل بودجه" sub="هر پروفایل کدینگ، قواعد کنترلی و تقویم قانونی خودش را دارد" />
            <div className="flex gap-2 items-end flex-wrap">
              <Field label="نوع سازمان" className="flex-1 min-w-[220px]">
                <Select value={kind} onChange={(e) => setKind(e.target.value as ProfileKind)}>
                  {Object.entries(PROFILE_LABEL).map(([k, v]) => <Opt key={k} value={k}>{v}</Opt>)}
                </Select>
              </Field>
              <Button variant="primary" icon="check" loading={busy} onClick={createProfile}>ساخت پروفایل</Button>
            </div>
            <p className="text-xs text-muted mt-2"><T>نوع پروفایل پس از ساخت عوض نمی‌شود. مهلت‌ها و آستانه‌ها پیش‌فرض قابل‌ویرایش‌اند و پیش از عرضه باید با مشاور حقوقی تأیید شوند.</T></p>
          </Card>
        ) : <Note tone="warning">پروفایل بودجهٔ سازمان هنوز ساخته نشده؛ مدیر مالی یا مدیر سازمان باید آن را راه‌اندازی کند.</Note>
      )}

      {current && mon && (
        <>
          <div className="flex items-center gap-2 flex-wrap">
            <h2 className="text-md font-bold"><T>داشبورد</T> {faNum(current.title, lang)}</h2>
            <StatusBadge status={current.status} />
            {mon.month > 0 && <span className="text-xs text-muted"><T>تا پایان</T> {JALALI_MONTHS[mon.month - 1]}</span>}
          </div>
          <div className="grid gap-3 grid-cols-1 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard icon="wallet" label={`مصوب جاری کل (${unitLabel(lang)})`} value={mr(mon.cards.approved_current_uses, lang)} />
            <StatCard icon="trend" label="تحقق منابع تا امروز" value={pctOf(mon.cards.sources_realization, lang)}
              tone={toNum(mon.cards.sources_realization) < 0.85 ? 'warning' : 'success'} sub="نسبت به انتظارِ فصلی" />
            <StatCard icon="gauge" label="جذب مصارف تا امروز" value={pctOf(mon.cards.uses_absorption, lang)} tone="accent" sub="نسبت به کل سال" />
            <StatCard icon={toNum(mon.cards.forecast_balance) >= 0 ? 'arrowUp' : 'arrowDown'}
              label={toNum(mon.cards.forecast_balance) >= 0 ? 'پیش‌بینی مازاد پایان سال' : 'پیش‌بینی کسری پایان سال'}
              value={mr(Math.abs(toNum(mon.cards.forecast_balance)), lang)} tone={toNum(mon.cards.forecast_balance) >= 0 ? 'success' : 'danger'} />
          </div>
          <div className="grid gap-3 lg:grid-cols-[1.4fr_1fr]">
            <Card>
              <SectionTitle icon="report" title="منابع: انتظار در برابر عملکرد" sub="میله = عملکرد ماه · خط‌چین = انتظار طبق الگوی فصلی" />
              <MonthlyBars months={monthLabels}
                expected={mon.series.map((r) => toMillion(r.expected_source))}
                actual={mon.series.map((r) => (r.actual_source === null ? 0 : toMillion(r.actual_source)))} />
              <div className="text-xs text-muted mt-1"><T>مبالغ به</T> {unitLabel(lang)}</div>
            </Card>
            <Card>
              <SectionTitle icon="alert" title="هشدارها" action={<Link href={`/app/budget/${current.id}/monitor`} className="text-xs text-accent"><T>پایش کامل</T></Link>} />
              {alerts.length === 0 ? <Empty icon="check" title="هشداری نیست" /> : (
                <ul className="grid gap-2">
                  {alerts.slice(0, 6).map((a, i) => (
                    <li key={i} className="glass-sm p-2 text-sm flex gap-2 items-start">
                      <Badge tone={a.severity === 'critical' ? 'danger' : 'warning'}>{a.code}</Badge>
                      <span className="min-w-0">{faNum(a.message, lang)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
          <Card>
            <SectionTitle icon="target" title="پنج ردیف با بیشترین انحراف" />
            <Table head={['کد', 'عنوان', 'انتظار تا امروز', 'عملکرد', 'تحقق']}>
              {mon.top_deviations.map((l) => (
                <tr key={l.line_id}>
                  <td className="num">{faNum(l.chart_code, lang)}</td>
                  <td><T>{l.title}</T></td>
                  <td><MR v={l.expected_to_date} /></td>
                  <td><MR v={l.actual_to_date} /></td>
                  <td className="num">{pctOf(l.realization, lang)}</td>
                </tr>
              ))}
            </Table>
          </Card>
        </>
      )}

      <Card>
        <SectionTitle icon="list" title="بودجه‌ها" sub="بر حسب سال و وضعیت — برای مقایسه، تیک بزنید"
          action={budgets && budgets.length > 1 ? (
            <Button size="sm" variant="primary" icon="trend" disabled={pick.length < 2} onClick={compare}
              title={pick.length < 2 ? 'دست‌کم دو بودجه را تیک بزنید' : ''}>
              <T>مقایسه کن</T>{pick.length ? <span className="num">({faNum(pick.length, lang)})</span> : null}
            </Button>
          ) : undefined} />
        {budgets.length === 0 ? (
          <Empty icon="wallet" title="هنوز بودجه‌ای نیست" hint="با «بودجهٔ تازه» از خالی، از مصوب یا عملکرد سال قبل، یا از قالب اکسل شروع کنید." />
        ) : (
          <>
            <div className="hidden md:block">
              <Table head={['مقایسه', 'سال مالی', 'عنوان', 'نسخه', 'وضعیت', 'ساخته‌شده', '']}>
                {budgets.map((b) => (
                  <tr key={b.id} className="cursor-pointer" onClick={() => router.push(`/app/budget/${b.id}`)}>
                    <td onClick={(e) => e.stopPropagation()}>
                      <input type="checkbox" className="cmp-check" checked={pick.includes(b.id)} onChange={() => togglePick(b.id)}
                        aria-label={`انتخاب ${budgetTitle(b.title, lang)} برای مقایسه`} />
                    </td>
                    <td className="num font-bold">{faNum(b.fiscal_year, lang)}</td>
                    <td>{budgetTitle(b.title, lang)}</td>
                    <td className="num">{faNum(b.version_no, lang)}</td>
                    <td>
                      <StatusBadge status={b.status} />
                      {/* v1.4.0 — مرحلهٔ جاری خط نظارت، اگر لایحه در خط است */}
                      {b.review_flow?.state === 'in_progress' && (() => {
                        const i = b.review_flow.steps.findIndex((x) => x.status === 'pending');
                        return i >= 0 ? <div className="text-xs text-muted mt-1">{b.review_flow.steps[i].name} ({faNum(i + 1, lang)}/{faNum(b.review_flow.steps.length, lang)})</div> : null;
                      })()}
                    </td>
                    <td className="text-xs text-muted">{b.created_at ? fmtDate(b.created_at, lang) : '—'}</td>
                    <td><Link href={`/app/budget/${b.id}`} className="btn btn-ghost btn-sm" onClick={(e) => e.stopPropagation()}><T>باز کردن</T></Link></td>
                  </tr>
                ))}
              </Table>
            </div>
            <div className="md:hidden grid gap-2">
              {budgets.map((b) => (
                <div key={b.id} className="glass-sm p-3 flex items-center gap-3">
                  <input type="checkbox" className="cmp-check shrink-0" checked={pick.includes(b.id)} onChange={() => togglePick(b.id)}
                    aria-label={`انتخاب ${budgetTitle(b.title, lang)} برای مقایسه`} />
                  <Link href={`/app/budget/${b.id}`} className="flex items-center gap-3 flex-1 min-w-0">
                  <span className="num text-lg font-extrabold shrink-0 whitespace-nowrap">{faNum(b.fiscal_year, lang)}</span>
                  <span className="flex-1 min-w-0">
                    <span className="block font-semibold truncate">{budgetTitle(b.title, lang)}</span>
                    <span className="text-xs text-muted"><T>نسخهٔ</T> {faNum(b.version_no, lang)}</span>
                  </span>
                  <StatusBadge status={b.status} />
                  </Link>
                </div>
              ))}
              {budgets.length > 1 && (
                <Button variant="primary" icon="trend" disabled={pick.length < 2} onClick={compare} className="w-full">
                  <T>مقایسه کن</T>{pick.length ? <span className="num">({faNum(pick.length, lang)})</span> : null}
                </Button>
              )}
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
