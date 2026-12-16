'use client';
/* کورتکس پلاس — پل «طرح تجاری ← بودجهٔ سالانه».
   سرمایهٔ ثابت طرح (موتور مالی کورتکس، همان عددی که در برگهٔ مالی طرح دیده می‌شود) به‌صورت یک کارت
   پروژهٔ عمرانی روی ردیف عمرانیِ یک بودجهٔ پیش‌نویس می‌نشیند. ضریب پیش‌بینی‌نشده و طراحی‌ونظارت صفر
   فرستاده می‌شود چون سرمایهٔ ثابت طرح خودش «پیش‌بینی‌نشده» دارد (computeInvestment) — دوبار حساب نشود.
   تقسیم چندساله و تعدیل تورم پیمانکاری را سرویس بودجه با همان موتور متره انجام می‌دهد. */
import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { Button, Field, Input, Modal, Note, Select } from '@/components/ui';
import { T } from '@/components/ui/T';
import { Opt } from '@/components/ui/T';
import { useI18n } from '@/lib/i18n';
import { useAppStore, useGrants, useLocalScope } from '@/lib/store/app-store';
import { EMPTY_TOGGLES } from '@/lib/platform-toggles';
import { canAccessPath } from '@/lib/rbac';
import { budgetApi, budgetIsLive } from '@/lib/budget/service';
import { JALALI_MONTHS, faNum, methodsFor, budgetTitle, mr, unitLabel } from '@/lib/budget/meta';
import type { Budget, BudgetMe, BudgetView, ChartNode } from '@/lib/budget/types';
import { errText } from './shared';

export function ProposalToBudgetButton({ title, fixedCapitalMillion, location }: { title: string; fixedCapitalMillion: number; location?: string }) {
  const session = useAppStore((s) => s.session);
  const toggles = useAppStore((s) => s.db.platformToggles) ?? EMPTY_TOGGLES;
  const grants = useGrants();
  const scope = useLocalScope();
  // سوپرادمین سازمان ندارد؛ بودجه را فقط از «حالت پشتیبانی» صفحهٔ بودجه می‌بیند (v1.4.2)
  const allowed = !!session && session.role !== 'super_admin' && canAccessPath('/app/budget', session.role, scope.userId, grants, toggles);
  const [me, setMe] = useState<BudgetMe | null>(null);
  const [open, setOpen] = useState(false);
  useEffect(() => { if (allowed) budgetApi.me().then(setMe).catch(() => setMe(null)); }, [allowed]);
  if (!allowed || !me?.capabilities?.['budget.edit_draft'] || me.capabilities['budget.edit_draft'] === 'unit') return null;
  return (
    <>
      <Button size="sm" variant="soft" icon="wallet" onClick={() => setOpen(true)} disabled={!(fixedCapitalMillion > 0)}
        title={fixedCapitalMillion > 0 ? undefined : 'سرمایهٔ ثابت طرح هنوز وارد نشده'}>
        <T>انتقال به بودجه</T>
      </Button>
      {open && <ToBudgetModal title={title} k0Million={fixedCapitalMillion} location={location} onClose={() => setOpen(false)} />}
    </>
  );
}

function ToBudgetModal({ title, k0Million, location, onClose }: { title: string; k0Million: number; location?: string; onClose: () => void }) {
  const { lang } = useI18n();
  const toast = useAppStore((s) => s.toast);
  const [budgets, setBudgets] = useState<Budget[] | null>(null);
  const [chart, setChart] = useState<ChartNode[]>([]);
  const [bid, setBid] = useState('');
  const [b, setB] = useState<BudgetView | null>(null);
  const [code, setCode] = useState('');
  const [f, setF] = useState({ title, start_month: '1', duration_months: '12', curve: 'linear' });
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const [err, setErr] = useState('');

  useEffect(() => {
    budgetApi.budgets().then((bs) => {
      const drafts = bs.filter((x) => x.status === 'draft' || x.status === 'returned').sort((x, y) => y.fiscal_year - x.fiscal_year);
      setBudgets(drafts);
      if (drafts[0]) setBid(drafts[0].id);
    }).catch((e) => setErr(errText(e)));
    budgetApi.chart().then(setChart).catch(() => {});
  }, []);
  useEffect(() => { if (bid) budgetApi.budget(bid).then(setB).catch((e) => setErr(errText(e))); }, [bid]);

  const parents = useMemo(() => new Set(chart.map((c) => c.parent_code)), [chart]);
  const capexLeaves = chart.filter((c) => c.class === 'capex' && !parents.has(c.code) && c.level >= 2 && methodsFor(c.kind, c.class).includes('projects'));
  useEffect(() => { if (!code && capexLeaves.length) setCode(capexLeaves.find((c) => c.code.startsWith('5.05'))?.code ?? capexLeaves[0].code); }, [capexLeaves, code]);

  const go = async () => {
    if (!b || !code) return;
    setBusy(true); setErr('');
    try {
      let line = b.lines.find((l) => l.chart_code === code && !l.is_carry_over);
      if (!line) line = await budgetApi.addLine(b.id, { chart_code: code, driver: { method: 'projects', params: {} } });
      await budgetApi.saveProject(b.id, {
        line_id: line.id, title: f.title.trim(), location: location ? { text: location } : null, pattern: 'custom',
        inputs: { items: [{ title: `سرمایهٔ ثابت طرح «${title}»`, qty: '1', unit: 'مجموعه', price: String(Math.round(k0Million * 1_000_000)) }] },
        start_year: b.fiscal_year, base_year: b.fiscal_year, start_month: Number(f.start_month), duration_months: Number(f.duration_months),
        curve: f.curve, contingency: '0', design: '0',
      });
      setDone(b.id);
      toast('پروژهٔ عمرانی در بودجه ساخته شد', 'success');
    } catch (e) { setErr(errText(e)); } finally { setBusy(false); }
  };

  return (
    <Modal open wide onClose={onClose} title="انتقال طرح به بودجهٔ سالانه"
      footer={done
        ? <Link href={`/app/budget/${done}/projects`}><Button variant="primary" icon="wallet"><T>دیدن پروژه در بودجه</T></Button></Link>
        : <Button variant="primary" icon="check" loading={busy} disabled={!budgetIsLive || !b || !code || !f.title.trim() || !(Number(f.duration_months) > 0)} onClick={go}>ساخت پروژهٔ عمرانی</Button>}>
      {budgets && budgets.length === 0 ? (
        <Note tone="info"><T>بودجهٔ پیش‌نویسی نیست. اول از</T>{' '}<Link className="text-accent font-semibold" href="/app/budget/new"><T>«ساخت بودجهٔ تازه»</T></Link> <T>یک بودجه بسازید.</T></Note>
      ) : (
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
          <Field label="بودجهٔ مقصد (پیش‌نویس)">
            <Select value={bid} onChange={(e) => setBid(e.target.value)}>
              {(budgets ?? []).map((x) => <Opt key={x.id} value={x.id}>{budgetTitle(x.title, lang)}</Opt>)}
            </Select>
          </Field>
          <Field label="ردیف عمرانی">
            <Select value={code} onChange={(e) => setCode(e.target.value)}>
              {capexLeaves.map((c) => <Opt key={c.code} value={c.code}>{faNum(c.code, lang)} — {c.title}</Opt>)}
            </Select>
          </Field>
          <Field label="عنوان پروژه"><Input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
          <Field label="ماه شروع">
            <Select value={f.start_month} onChange={(e) => setF({ ...f, start_month: e.target.value })}>
              {JALALI_MONTHS.map((m, i) => <Opt key={m} value={i + 1}>{m}</Opt>)}
            </Select>
          </Field>
          <Field label="مدت اجرا (ماه)"><Input ltr value={f.duration_months} onChange={(e) => setF({ ...f, duration_months: e.target.value.replace(/\D/g, '') })} /></Field>
          <Field label="منحنی پیشرفت">
            <Select value={f.curve} onChange={(e) => setF({ ...f, curve: e.target.value })}>
              <Opt value="linear">خطی</Opt><Opt value="s">منحنی S</Opt>
            </Select>
          </Field>
        </div>
      )}
      <Note tone="info">
        <T>هزینهٔ مبنا (K₀) = سرمایهٔ ثابت طرح:</T> <b className="num">{mr(k0Million * 1_000_000, lang)}</b> {unitLabel(lang)}.{' '}
        <T>پیش‌بینی‌نشده و طراحی‌ونظارت دوباره افزوده نمی‌شود؛ سهم هر سال و تعدیل تورم پیمانکاری را موتور بودجه حساب می‌کند.</T>
      </Note>
      {!budgetIsLive && <Note tone="warning">نسخهٔ آفلاین: متره و تقسیم چندساله در سرویس بودجه حساب می‌شود؛ ساخت پروژه پس از اتصال به سرور ممکن است.</Note>}
      {err && <Note tone="danger">{err}</Note>}
    </Modal>
  );
}
