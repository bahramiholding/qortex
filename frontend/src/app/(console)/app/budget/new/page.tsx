'use client';
/* ویزارد ساخت بودجه — هفت گام بخش ۱۳ سند:
   ۱ نقطهٔ شروع · ۲ فرضیات سال · ۳ منابع · ۴ پرسنل و جاری · ۵ عمرانی · ۶ تراز و قواعد · ۷ بازبینی و تقدیم
   از گام ۲ به بعد بودجه روی سرور وجود دارد؛ نشانی ?b=<id>&s=<گام> برای ادامه دادن بعداً. */
import { useEntitlement } from '@/lib/api/use-entitlement';
import { LicenseGate } from '@/components/org/LicenseGate';
import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { Badge, Button, Card, Empty, Field, Icon, Input, Note, SectionTitle, Select, Skeleton } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { T } from '@/components/ui/T';
import { Opt } from '@/components/ui/T';
import { useI18n } from '@/lib/i18n';
import { budgetApi } from '@/lib/budget/service';
import { METHODS, SECTION_LABEL, faNum, methodsFor, pctOf, rl, sectionOf, toNum, budgetTitle } from '@/lib/budget/meta';
import type { Activity, BudgetLine, BudgetView, ChartNode, Validation } from '@/lib/budget/types';
import { MR, RulesPanel, useBudgetMe, useScrollToNow, useToast } from '@/components/budget/shared';
import { LineDrawer } from '@/components/budget/LineDrawer';

const STEPS = [
  { t: 'نقطهٔ شروع', icon: 'target' }, { t: 'فرضیات سال', icon: 'settings' }, { t: 'منابع', icon: 'arrowDown' },
  { t: 'پرسنل و جاری', icon: 'users' }, { t: 'پروژه‌های عمرانی', icon: 'building' }, { t: 'تراز و قواعد', icon: 'shield' },
  { t: 'بازبینی و تقدیم', icon: 'send' },
];

const ASSUMPTIONS: { key: string; label: string; hint?: string }[] = [
  { key: 'salary_increase', label: 'افزایش حقوق مصوب', hint: '۲۰٪ = 0.20' },
  { key: 'insurance', label: 'بیمهٔ سهم کارفرما', hint: 'پیش‌فرض 0.23' },
  { key: 'bonus_months', label: 'ماه‌های عیدی و پاداش', hint: 'پیش‌فرض ۲' },
  { key: 'inflation_goods', label: 'تورم کالا و خدمات' },
  { key: 'energy_tariff_growth', label: 'رشد تعرفهٔ انرژی' },
  { key: 'contract_adjustment', label: 'نرخ تعدیل قراردادها' },
  { key: 'contractor_inflation', label: 'تورم پیمانکاری' },
  { key: 'contingency', label: 'ضریب پیش‌بینی‌نشده (متره)', hint: 'پیش‌فرض 0.05' },
  { key: 'design_supervision', label: 'طراحی و نظارت', hint: 'پیش‌فرض 0.06' },
];

export default function WizardPage() {
  return <Suspense fallback={<Skeleton h={300} />}><Wizard /></Suspense>;
}

function Wizard() {
  const sp = useSearchParams();
  const router = useRouter();
  const { can } = useBudgetMe();
  const { lang } = useI18n();
  const notify = useToast();
  const [budget, setBudget] = useState<BudgetView | null>(null);
  const step = Math.min(7, Math.max(1, Number(sp?.get('s') ?? 1)));
  const bid = sp?.get('b') ?? '';
  /* بودجهٔ تازه فقط با لایسنس فعالی که ماژول بودجه را دارد؛ سقف «تعداد بودجه» را سرویس بودجه می‌سنجد */
  const { ent } = useEntitlement();
  const budgetLocked = !bid && !!ent && !ent.unlimited && (!ent.active || !ent.features.includes('budget'));

  const reload = useCallback(async () => {
    if (!bid) { setBudget(null); return; }
    try { setBudget(await budgetApi.budget(bid)); } catch (e) { notify(e); }
  }, [bid, notify]);
  useEffect(() => { void reload(); }, [reload]);

  const stepsRef = useScrollToNow<HTMLOListElement>(step);
  const go = (s: number, b = bid) => router.push(`/app/budget/new?${b ? `b=${b}&` : ''}s=${s}`);
  if (budgetLocked) {
    return <LicenseGate title="ساخت بودجه بسته است" reason={!ent?.active
      ? 'ساخت بودجه پس از فعال‌شدن لایسنس سازمان ممکن است.'
      : '«بودجهٔ سالانه» در لایسنس فعلی سازمان نیست؛ می‌توانید آن را به لایسنس اضافه کنید.'} />;
  }
  if (!can('budget.edit_draft')) return <Note tone="warning">ساخت بودجه با کارشناس بودجه یا مدیر مالی است.</Note>;
  if (budget && !['draft', 'returned'].includes(budget.status)) {
    return <Note tone="info"><T>این بودجه دیگر پیش‌نویس نیست.</T>{' '}<Link className="text-accent" href={`/app/budget/${budget.id}`}><T>جدول بودجه</T></Link></Note>;
  }

  return (
    <div className="grid gap-4 min-w-0">
      <PageHeader icon="wallet" title="ساخت بودجه" sub={budget ? `${budgetTitle(budget.title, lang)} · نسخهٔ ${faNum(budget.version_no, lang)}` : 'هفت گام — از نقطهٔ شروع تا تقدیم'}
        action={budget ? <Link href={`/app/budget/${budget.id}`}><Button variant="ghost" icon="grid">جدول بودجه</Button></Link> : undefined} />
      <ol ref={stepsRef} className="budget-steps" aria-label="گام‌ها">
        {STEPS.map((s, i) => {
          const n = i + 1;
          const reach = n === 1 || !!budget;
          return (
            <li key={s.t} data-state={n < step ? 'done' : n === step ? 'now' : 'next'}>
              <button type="button" disabled={!reach} onClick={() => go(n)}>
                <span className="dot">{n < step ? <Icon name="check" size={12} /> : faNum(n, lang)}</span>
                <span className="lbl"><T>{s.t}</T></span>
              </button>
            </li>
          );
        })}
      </ol>

      {step === 1 && <StepStart budget={budget} onCreated={(id) => go(2, id)} />}
      {step === 2 && budget && <StepAssumptions budget={budget} onNext={async () => { await reload(); go(3); }} />}
      {step === 3 && budget && <StepLines budget={budget} sections={['1', '2', '3']} title="منابع" hint="برای هر ردیف منبع روش محرک را انتخاب کنید؛ فرم هر محرک فقط ورودی‌های همان روش را می‌خواهد." reload={reload} />}
      {step === 4 && budget && <StepLines budget={budget} sections={['4']} title="پرسنل و هزینه‌های جاری" hint="جدول گروه‌های شغلی در محرک «حقوق و دستمزد»؛ انرژی، قراردادها و نگهداری هر کدام محرک خودشان را دارند." reload={reload} />}
      {step === 5 && budget && <StepCapex budget={budget} reload={reload} />}
      {step === 6 && budget && <StepRules budget={budget} reload={reload} />}
      {step === 7 && budget && <StepReview budget={budget} onSubmitted={() => router.push(`/app/budget/${budget.id}`)} />}

      {step > 1 && budget && (
        <div className="flex gap-2 justify-between flex-wrap">
          <Button variant="ghost" icon={lang === 'fa' ? 'chevronRight' : 'chevronLeft'} onClick={() => go(step - 1)}>گام قبل</Button>
          {step < 7 && step !== 2 && <Button variant="primary" onClick={() => go(step + 1)}><T>گام بعد</T><Icon name={lang === 'fa' ? 'chevronLeft' : 'chevronRight'} size={16} /></Button>}
        </div>
      )}
    </div>
  );
}

/* ── گام ۱ ─────────────────────────────────────────────── */
function StepStart({ budget, onCreated }: { budget: BudgetView | null; onCreated: (id: string) => void }) {
  const notify = useToast();
  const { lang } = useI18n();
  const [fy, setFy] = useState('1405');
  const [origin, setOrigin] = useState<'empty' | 'copy_approved' | 'copy_actual' | 'excel'>('copy_approved');
  const [title, setTitle] = useState('');
  const [busy, setBusy] = useState(false);
  const [diff, setDiff] = useState<any[] | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  /* پیش‌فرض‌ها از بودجه‌های موجود: سال بعد از آخرین سال، و «کپی از مصوب» فقط وقتی
     بودجهٔ مصوبی هست — وگرنه «خالی» (کپی بی‌مبنا ۴۰۹ می‌دهد). */
  const [hasApproved, setHasApproved] = useState<Set<number>>(new Set());
  useEffect(() => {
    if (budget) return;
    budgetApi.budgets().then((bs) => {
      const ok = new Set(bs.filter((b) => ['approved', 'in_execution', 'closing', 'closed'].includes(b.status)).map((b) => b.fiscal_year));
      setHasApproved(ok);
      if (bs.length) setFy(String(Math.max(...bs.map((b) => b.fiscal_year)) + 1));
      if (!ok.size) setOrigin('empty');
    }).catch(() => {});
  }, [budget]);
  const prevMissing = (origin === 'copy_approved' || origin === 'copy_actual') && fy.length === 4 && !hasApproved.has(Number(fy) - 1);
  if (budget) return <Note tone="success">بودجه ساخته شده است؛ از گام‌های بعد ادامه دهید.</Note>;

  const create = async () => {
    setBusy(true);
    try {
      if (origin === 'excel') {
        if (!file) return;
        if (!diff) { const r = await budgetApi.importTemplate(file, { apply: false }); setDiff(r.diff); return; }
        const r = await budgetApi.importTemplate(file, { apply: true });
        notify(null, 'بودجه از قالب اکسل ساخته شد'); onCreated(String(r.budget_id));
      } else {
        const b = await budgetApi.createBudget({ fiscal_year: Number(fy), origin, title: title || undefined });
        notify(null, 'بودجه ساخته شد'); onCreated(b.id);
      }
    } catch (e) { notify(e); } finally { setBusy(false); }
  };

  const options = [
    { k: 'copy_approved', t: 'کپی از مصوب سال قبل', d: 'ردیف‌ها، محرک‌ها و پروژه‌های ادامه‌دار؛ تعهدات باز به‌صورت carry_over' },
    { k: 'copy_actual', t: 'کپی از عملکرد سال قبل', d: 'مبلغ هر ردیف = وصول یا پرداخت واقعی سال قبل' },
    { k: 'excel', t: 'از قالب اکسل', d: 'قالب بدون فرمول کورتکس؛ پیش از ذخیره فهرست تغییرات را می‌بینید' },
    { k: 'empty', t: 'خالی', d: 'فقط کدینگ پروفایل؛ ردیف‌ها را خودتان می‌سازید' },
  ] as const;

  return (
    <Card>
      <SectionTitle icon="target" title="نقطهٔ شروع" />
      <div className="grid gap-2 sm:grid-cols-2">
        {options.map((o) => (
          <button key={o.k} type="button" className="choice-card" data-on={origin === o.k} onClick={() => { setOrigin(o.k); setDiff(null); }}>
            <span className="font-bold"><T>{o.t}</T></span>
            <span className="text-xs text-muted"><T>{o.d}</T></span>
          </button>
        ))}
      </div>
      <div className="grid gap-2 mt-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
        {origin !== 'excel' && <Field label="سال مالی (شمسی)"><Input ltr value={fy} onChange={(e) => setFy(e.target.value.replace(/\D/g, ''))} /></Field>}
        {origin !== 'excel' && <Field label="عنوان (اختیاری)"><Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder={`بودجهٔ سال ${fy}`} /></Field>}
        {origin === 'excel' && (
          <Field label="فایل قالب" hint="سال مالی از برگهٔ «فرضیات» خوانده می‌شود">
            <input ref={fileRef} type="file" accept=".xlsx" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setDiff(null); }} />
          </Field>
        )}
      </div>
      {prevMissing && <div className="mt-3"><Note tone="warning"><T>بودجهٔ مصوبی برای سال</T>{' '}{faNum(Number(fy) - 1, lang)} <T>نیست؛ برای کپی، اول آن را تصویب کنید یا «خالی» را انتخاب کنید.</T></Note></div>}
      {diff && (
        <div className="mt-3">
          <Note tone="info">{faNum(diff.filter((d) => d.op === 'add').length, lang)} <T>ردیف تازه و</T>{' '}{faNum(diff.filter((d) => d.op === 'payroll').length, lang)} <T>جدول حقوق خوانده شد. برای ساخت، دوباره «ادامه» را بزنید.</T></Note>
        </div>
      )}
      <div className="flex justify-end mt-3">
        <Button variant="primary" loading={busy} disabled={origin === 'excel' ? !file : fy.length !== 4 || prevMissing} onClick={create}>
          {origin === 'excel' && !diff ? 'بررسی فایل' : 'ساخت و ادامه'}
        </Button>
      </div>
    </Card>
  );
}

/* ── گام ۲ ─────────────────────────────────────────────── */
function StepAssumptions({ budget, onNext }: { budget: BudgetView; onNext: () => Promise<void> }) {
  const notify = useToast();
  const [a, setA] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const out: Record<string, string> = {};
    for (const x of ASSUMPTIONS) out[x.key] = budget.assumptions?.[x.key] ?? '';
    setA(out);
  }, [budget]);
  const save = async () => {
    setBusy(true);
    try { await budgetApi.patchBudget(budget.id, { assumptions: a }); notify(null, 'فرضیات ذخیره شد'); await onNext(); }
    catch (e) { notify(e); } finally { setBusy(false); }
  };
  return (
    <Card>
      <SectionTitle icon="settings" title="فرضیات سال" sub="کسر اعشاری — ۲۰٪ را 0.20 بنویسید. خالی یعنی پیش‌فرض پروفایل یا ورود در هر ردیف." />
      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
        {ASSUMPTIONS.map((x) => (
          <Field key={x.key} label={x.label} hint={x.hint}>
            <Input ltr value={a[x.key] ?? ''} onChange={(e) => setA({ ...a, [x.key]: e.target.value.replace(/[^\d.]/g, '') })} />
          </Field>
        ))}
      </div>
      <Note tone="info">نرخ وصول در همین گام عدد پیش‌فرض نمی‌گیرد: برای هر ردیف منبع در گام بعد وارد می‌شود یا از میانگین سه سال عملکرد ساخته می‌شود.</Note>
      <div className="flex justify-end mt-3"><Button variant="primary" loading={busy} onClick={save}>ذخیره و ادامه</Button></div>
    </Card>
  );
}

/* ── گام‌های ۳ و ۴ — ردیف‌ها و محرک‌ها ─────────────────────── */
function StepLines({ budget, sections, title, hint, reload }: { budget: BudgetView; sections: string[]; title: string; hint: string; reload: () => Promise<void> }) {
  const { lang } = useI18n();
  const notify = useToast();
  const [chart, setChart] = useState<ChartNode[]>([]);
  const [activities, setActivities] = useState<Activity[]>([]);
  const [open, setOpen] = useState<BudgetLine | null>(null);
  const [code, setCode] = useState('');
  const [method, setMethod] = useState('manual');
  const [busy, setBusy] = useState(false);
  useEffect(() => { budgetApi.chart().then(setChart).catch(() => {}); budgetApi.activities().then(setActivities).catch(() => {}); }, []);

  const lines = budget.lines.filter((l) => sections.includes(sectionOf(l.chart_code)));
  const parents = new Set(chart.map((c) => c.parent_code));
  const leaves = chart.filter((c) => sections.includes(sectionOf(c.code)) && !parents.has(c.code) && c.level >= 2);
  const node = chart.find((c) => c.code === code);
  const total = lines.reduce((a, l) => a + toNum(l.amount_proposed), 0);

  const add = async () => {
    if (!node) return;
    setBusy(true);
    try {
      const l = await budgetApi.addLine(budget.id, { chart_code: code, driver: method === 'manual' ? undefined : { method, params: {} } });
      await reload();
      setCode('');
      setOpen(l);
    } catch (e) { notify(e); } finally { setBusy(false); }
  };

  return (
    <Card>
      <SectionTitle icon="list" title={title} sub={hint} action={<span className="text-sm"><T>جمع:</T> <MR v={total} strong /></span>} />
      {lines.length === 0 ? <Empty icon="inbox" title="هنوز ردیفی نیست" /> : (
        <ul className="grid gap-2">
          {lines.map((l) => (
            <li key={l.id}>
              <button type="button" className="line-card w-full" onClick={() => setOpen(l)}>
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="num text-xs text-muted">{faNum(l.chart_code, lang)}</span>
                  <span className="font-semibold flex-1 min-w-0 truncate text-start"><T>{l.title}</T></span>
                  <Badge>{l.driver ? METHODS[l.driver.method]?.label ?? l.driver.method : 'دستی'}</Badge>
                  {l.driver && !l.driver.result && l.driver.method !== 'manual' && <Badge tone="warning">محاسبه نشده</Badge>}
                  <MR v={l.amount_proposed} strong />
                </div>
                {l.driver?.result?.extra?.proposed_rate && (
                  <div className="text-xs mt-1" style={{ color: 'rgb(var(--accent-2))' }}>
                    <T>نرخ پیشنهادی شارژ:</T> <b className="num">{rl(l.driver.result.extra.proposed_rate, lang)}</b> <T>ریال/متر وزنی/ماه</T>
                  </div>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="grid gap-2 mt-3 items-end" style={{ gridTemplateColumns: 'minmax(0, 2fr) minmax(0, 1.4fr) auto' }}>
        <Field label="ردیف تازه">
          <Select value={code} onChange={(e) => { setCode(e.target.value); setMethod('manual'); }}>
            <Opt value="">— کد کدینگ —</Opt>
            {leaves.map((c) => <Opt key={c.id} value={c.code}>{faNum(c.code, lang)} — {c.title}</Opt>)}
          </Select>
        </Field>
        <Field label="روش محرک">
          <Select value={method} disabled={!node} onChange={(e) => setMethod(e.target.value)}>
            {node && methodsFor(node.kind, node.class).map((m) => <Opt key={m} value={m}>{METHODS[m].label}</Opt>)}
          </Select>
        </Field>
        <Button variant="soft" icon="plus" loading={busy} disabled={!node} onClick={add}>افزودن</Button>
      </div>
      <LineDrawer budget={budget} line={open ? budget.lines.find((x) => x.id === open.id) ?? open : null} activities={activities}
        onClose={() => setOpen(null)} onSaved={reload} />
    </Card>
  );
}

/* ── گام ۵ ─────────────────────────────────────────────── */
function StepCapex({ budget, reload }: { budget: BudgetView; reload: () => Promise<void> }) {
  const [count, setCount] = useState<number | null>(null);
  useEffect(() => { budgetApi.projects(budget.id).then((p) => setCount(p.length)).catch(() => setCount(0)); }, [budget]);
  const capex = budget.lines.filter((l) => l.class === 'capex');
  return (
    <div className="grid gap-3">
      <Card>
        <SectionTitle icon="building" title="پروژه‌های عمرانی" sub="هر ردیف عمرانی از کارت پروژه‌هایش ساخته می‌شود: متره × فهرست‌بها، تقسیم چندساله و تعدیل" />
        <div className="flex items-center gap-3 flex-wrap">
          <span className="text-sm"><T>کارت پروژه:</T> <b className="num">{count === null ? '…' : count}</b></span>
          <span className="text-sm"><T>جمع عمرانی امسال:</T> <MR v={capex.reduce((a, l) => a + toNum(l.amount_proposed), 0)} strong /></span>
          <span className="flex-1" />
          <Link href={`/app/budget/${budget.id}/projects`}><Button variant="primary" icon="building">مدیریت کارت پروژه‌ها</Button></Link>
        </div>
      </Card>
      <StepLines budget={budget} sections={['5', '6']} title="ردیف‌های عمرانی و مالی" hint="ردیف عمرانی را بسازید و سپس پروژه‌اش را تعریف کنید؛ بازپرداخت اصل وام در کد ۶." reload={reload} />
    </div>
  );
}

/* ── گام ۶ ─────────────────────────────────────────────── */
function StepRules({ budget, reload }: { budget: BudgetView; reload: () => Promise<void> }) {
  const notify = useToast();
  const { lang } = useI18n();
  const [v, setV] = useState<Validation | null>(null);
  const [busy, setBusy] = useState(false);
  const charge = useMemo(() => budget.lines.find((l) => l.driver?.method === 'cost_recovery'), [budget]);
  const run = useCallback(async (recompute: boolean) => {
    setBusy(true);
    try {
      if (recompute) {
        const r = await budgetApi.computeAll(budget.id);
        if (r.errors?.length) notify(new Error(`${r.errors.length} ردیف حساب نشد: ${r.errors.map((e) => e.chart_code).join('، ')}`));
        await reload();
      }
      setV(await budgetApi.validate(budget.id));
    } catch (e) { notify(e); } finally { setBusy(false); }
  }, [budget.id, notify, reload]);
  useEffect(() => { void run(false); }, [run]);
  return (
    <div className="grid gap-3 lg:grid-cols-[1.3fr_1fr]">
      <Card>
        <SectionTitle icon="shield" title="تراز و قواعد" sub="قاعدهٔ «خطا» تقدیم را می‌بندد؛ «هشدار» فقط در لایحه چاپ می‌شود"
          action={<Button variant="soft" icon="refresh" loading={busy} onClick={() => run(true)}>محاسبهٔ دوباره و بررسی</Button>} />
        <RulesPanel v={v} />
      </Card>
      {charge && (
        <Card>
          <SectionTitle icon="percent" title="نرخ پیشنهادی حق شارژ" sub="نرخی که بودجهٔ خدمات مشترک را تراز می‌کند" />
          <div className="text-2xl font-extrabold num">{rl(charge.driver?.result?.extra?.proposed_rate, lang)}</div>
          <div className="text-sm text-muted"><T>ریال برای هر متر وزنی در ماه</T></div>
          {charge.driver?.result?.extra?.current_rate && (
            <div className="text-sm mt-2"><T>نسبت به نرخ فعلی</T> <b className="num">{rl(charge.driver.result.extra.current_rate, lang)}</b>: <b className="num">{pctOf(charge.driver.result.extra.rate_change_pct, lang)}</b></div>
          )}
          <p className="text-xs text-muted mt-2"><T>تصویب نرخ با مجمع عمومی است؛ اگر نرخ کمتری تصویب شود، نرخ مصوب جای r* می‌نشیند و سامانه کسری و پروژه‌های کم‌اولویت را نشان می‌دهد (B09).</T></p>
          <Button variant="ghost" icon="print" className="mt-2" onClick={() => budgetApi.download('report.pdf', budget.id, { kind: 'charge_rate' }).catch(notify)}>PDF نرخ پیشنهادی</Button>
        </Card>
      )}
    </div>
  );
}

/* ── گام ۷ ─────────────────────────────────────────────── */
function StepReview({ budget, onSubmitted }: { budget: BudgetView; onSubmitted: () => void }) {
  const { can } = useBudgetMe();
  const { lang } = useI18n();
  const notify = useToast();
  const [v, setV] = useState<Validation | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { budgetApi.validate(budget.id).then(setV).catch(() => {}); }, [budget.id]);
  const bySection = new Map<string, number>();
  for (const l of budget.lines) bySection.set(sectionOf(l.chart_code), (bySection.get(sectionOf(l.chart_code)) ?? 0) + toNum(l.amount_proposed));
  const submit = async () => {
    setBusy(true);
    try { await budgetApi.transition(budget.id, 'submit'); notify(null, 'لایحه تقدیم شد'); onSubmitted(); }
    catch (e) { notify(e); } finally { setBusy(false); }
  };
  return (
    <Card>
      <SectionTitle icon="send" title="بازبینی و تقدیم" />
      <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
        {[...bySection.entries()].sort().map(([s, v2]) => (
          <div key={s} className="glass-sm p-3">
            <div className="text-xs text-muted">{faNum(s, lang)} · {SECTION_LABEL[s]}</div>
            <MR v={v2} strong />
          </div>
        ))}
      </div>
      {v && (v.can_submit
        ? <Note tone="success"><T>همهٔ قواعد «خطا» قبول‌اند؛ لایحه قابل تقدیم است.</T>{v.results.some((r) => r.status === 'fail') ? ' هشدارها در لایحه چاپ می‌شوند.' : ''}</Note>
        : <Note tone="danger"><T>قواعد «خطا» رد شده‌اند:</T>{' '}{v.blocking.join('، ')} <T>— به گام «تراز و قواعد» برگردید.</T></Note>)}
      <div className="flex gap-2 justify-end flex-wrap mt-3">
        <Button variant="ghost" icon="print" onClick={() => budgetApi.download('report.pdf', budget.id, { kind: 'draft' }).catch(notify)}>پیش‌نمایش لایحه (PDF)</Button>
        {can('budget.submit')
          ? <Button variant="primary" icon="send" loading={busy} disabled={!v?.can_submit} onClick={submit}>ارسال به گردش تصویب</Button>
          : <Note tone="info">تقدیم با مدیر مالی است؛ لایحه آماده است.</Note>}
      </div>
    </Card>
  );
}
