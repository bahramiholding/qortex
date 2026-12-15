'use client';
/* پروژه‌های عمرانی — کارت هر پروژه با متره، K₀، تقسیم سالانه و در اجرا SPI/CPI (بخش ۷ و ۱۰).
   ساخت پروژه پیچیده است و در دسکتاپ انجام می‌شود؛ روی گوشی مشاهده و ثبت پیشرفت کامل است. */
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Badge, Button, Card, Empty, Field, Input, Modal, Note, Select } from '@/components/ui';
import { T } from '@/components/ui/T';
import { Opt } from '@/components/ui/T';
import { useI18n } from '@/lib/i18n';
import { fmtDec } from '@/lib/format';
import { budgetApi } from '@/lib/budget/service';
import { BOQ_PATTERNS, JALALI_MONTHS, faNum, moneyIn, moneyOut, pctOf, toNum, unitLabel } from '@/lib/budget/meta';
import type { Monitor, Project } from '@/lib/budget/types';
import { BudgetFrame, MR, RatioBar, useBudget, useBudgetMe, useToast } from '@/components/budget/shared';

export default function ProjectsPage() {
  const { budget, reload } = useBudget();
  const { can } = useBudgetMe();
  const { lang } = useI18n();
  const notify = useToast();
  const [items, setItems] = useState<Project[] | null>(null);
  const [mon, setMon] = useState<Monitor | null>(null);
  const [edit, setEdit] = useState<Project | 'new' | null>(null);
  const [progress, setProgress] = useState<Project | null>(null);

  const load = useCallback(async () => {
    if (!budget) return;
    try { setItems(await budgetApi.projects(budget.id)); } catch (e) { notify(e); setItems([]); }
    if (['in_execution', 'closing', 'closed', 'approved'].includes(budget.status)) budgetApi.monitor(budget.id).then(setMon).catch(() => {});
  }, [budget, notify]);
  useEffect(() => { void load(); }, [load]);
  const evm = useMemo(() => new Map((mon?.projects ?? []).map((p) => [p.id, p])), [mon]);

  if (!budget) return <BudgetFrame>{null}</BudgetFrame>;
  const draft = budget.status === 'draft' || budget.status === 'returned';
  const fy = String(budget.fiscal_year);
  const total = (items ?? []).reduce((a, p) => a + toNum(p.cost_by_year[fy]), 0);

  return (
    <BudgetFrame actions={draft && can('budget.edit_draft') ? <Button variant="primary" icon="plus" onClick={() => setEdit('new')}>پروژهٔ تازه</Button> : undefined}>
      <div className="flex items-center gap-2 flex-wrap text-sm">
        <span className="text-muted"><T>جمع عمرانی امسال:</T></span><MR v={total} strong />
        <span className="text-muted">·</span>
        <span className="text-muted"><T>تعداد:</T></span><span className="num">{faNum((items ?? []).length, lang)}</span>
      </div>
      {items === null ? null : items.length === 0 ? (
        <Card><Empty icon="building" title="پروژه‌ای ثبت نشده" hint="هر ردیف عمرانی باید پروژه با محل، مدت و تقسیم سالانه داشته باشد (قاعدهٔ B10)." /></Card>
      ) : (
        <div className="grid gap-3 md:grid-cols-2 2xl:grid-cols-3">
          {items.map((p) => {
            const e = evm.get(p.id);
            const spi = e?.spi ? Number(e.spi) : null; const cpi = e?.cpi ? Number(e.cpi) : null;
            const late = (spi !== null && spi < 0.8) || (cpi !== null && cpi < 0.9);
            return (
              <Card key={p.id} className="project-card" data-late={late || undefined}>
                <div className="flex items-start gap-2">
                  <div className="min-w-0 flex-1">
                    <div className="font-bold truncate"><T>{p.title}</T></div>
                    <div className="text-xs text-muted truncate">{p.location?.text ?? '—'} · {BOQ_PATTERNS[p.pattern]?.label ?? p.pattern}</div>
                  </div>
                  {p.is_continuing ? <Badge tone="warning">ادامه‌دار</Badge> : <Badge tone="accent">جدید</Badge>}
                </div>
                <div className="grid grid-cols-2 gap-2 mt-3 text-sm">
                  <div><div className="text-xs text-muted">K₀ <T>(قیمت مبنا)</T></div><MR v={p.k0} /></div>
                  <div><div className="text-xs text-muted"><T>سهم امسال</T> (K<sub>y</sub>)</div><MR v={p.cost_by_year[fy]} strong /></div>
                  <div><div className="text-xs text-muted"><T>شروع</T></div><span className="num">{JALALI_MONTHS[p.start_month - 1]} {faNum(p.start_year, lang)}</span></div>
                  <div><div className="text-xs text-muted"><T>مدت</T></div><span className="num">{faNum(p.duration_months, lang)}</span> <T>ماه</T> · {p.curve === 's' ? <T>منحنی S</T> : <T>خطی</T>}</div>
                </div>
                <div className="split-bar mt-3" aria-label="تقسیم سالانه">
                  {Object.entries(p.cost_by_year).sort().map(([y, v]) => (
                    <span key={y} style={{ flex: Math.max(1, toNum(v)) }} data-now={y === fy || undefined} title={`${y}`}>
                      <b className="num">{faNum(y, lang)}</b>
                    </span>
                  ))}
                </div>
                <div className="flex items-center gap-2 mt-3">
                  <span className="text-xs text-muted"><T>پیشرفت</T></span>
                  <RatioBar value={Number(p.progress_pct)} />
                  <span className="num text-xs">{pctOf(p.progress_pct, lang)}</span>
                </div>
                {e && (
                  <div className="flex gap-2 flex-wrap mt-2 text-xs">
                    <Badge tone={spi !== null && spi < 0.8 ? 'danger' : 'success'}>SPI {spi === null ? '—' : fmtDec(spi, 2, lang)}</Badge>
                    <Badge tone={cpi !== null && cpi < 0.9 ? 'danger' : 'success'}>CPI {cpi === null ? '—' : fmtDec(cpi, 2, lang)}</Badge>
                    <span className="text-muted">EAC <MR v={e.eac} /></span>
                  </div>
                )}
                <div className="flex gap-2 mt-3 flex-wrap">
                  {draft && can('budget.edit_draft') && <Button size="sm" variant="soft" icon="edit" onClick={() => setEdit(p)}>ویرایش</Button>}
                  {!draft && can('budget.record_actual') && budget.status !== 'closed' && <Button size="sm" variant="soft" icon="trend" onClick={() => setProgress(p)}>ثبت پیشرفت</Button>}
                </div>
              </Card>
            );
          })}
        </div>
      )}
      <ProjectModal value={edit} onClose={() => setEdit(null)} onSaved={async () => { setEdit(null); await reload(); await load(); }} />
      <ProgressModal value={progress} onClose={() => setProgress(null)} onSaved={async () => { setProgress(null); await reload(); await load(); }} />
    </BudgetFrame>
  );
}

function ProjectModal({ value, onClose, onSaved }: { value: Project | 'new' | null; onClose: () => void; onSaved: () => Promise<void> }) {
  const { lang } = useI18n();
  const { budget } = useBudget();
  const notify = useToast();
  const [f, setF] = useState<Record<string, any>>({});
  const [inputs, setInputs] = useState<Record<string, any>>({});
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!value || !budget) return;
    const p = value === 'new' ? null : value;
    setF({
      line_id: p?.line_id ?? '', title: p?.title ?? '', location: p?.location?.text ?? '', pattern: p?.pattern ?? 'overlay',
      start_year: p?.start_year ?? budget.fiscal_year, start_month: p?.start_month ?? 1, duration_months: p?.duration_months ?? 12,
      curve: p?.curve ?? 'linear', is_continuing: p?.is_continuing ?? false,
    });
    const spec = BOQ_PATTERNS[p?.pattern ?? 'overlay'];
    const inp: Record<string, any> = { ...(p?.inputs ?? {}) };
    for (const fl of spec?.fields ?? []) if (fl.kind === 'money' && inp[fl.key] !== undefined) inp[fl.key] = moneyOut(inp[fl.key]);
    setInputs(inp);
  }, [value, budget]);
  if (!value || !budget) return null;
  const capex = budget.lines.filter((l) => l.class === 'capex' && !l.is_carry_over);
  const spec = BOQ_PATTERNS[f.pattern] ?? BOQ_PATTERNS.custom;

  const save = async () => {
    setBusy(true);
    try {
      const inp: Record<string, any> = {};
      for (const fl of spec.fields) {
        const v = inputs[fl.key];
        if (v === undefined || v === '') continue;
        inp[fl.key] = fl.kind === 'money' ? moneyIn(v) : String(v);
      }
      for (const k of ['layers', 'segments', 'items']) if (inputs[k]) inp[k] = inputs[k];
      const body = { ...f, inputs: inp, location: f.location ? { text: f.location } : null,
        start_year: Number(f.start_year), start_month: Number(f.start_month), duration_months: Number(f.duration_months),
        base_year: Number(f.start_year) };
      await budgetApi.saveProject(budget.id, body, value === 'new' ? undefined : value.id);
      notify(null, 'پروژه ذخیره و متره حساب شد');
      await onSaved();
    } catch (e) { notify(e); } finally { setBusy(false); }
  };

  return (
    <Modal open wide onClose={onClose} title={value === 'new' ? 'پروژهٔ تازه' : `ویرایش ${value.title}`}
      footer={<Button variant="primary" icon="check" loading={busy} disabled={!f.title || !f.line_id} onClick={save}>ذخیره و محاسبهٔ متره</Button>}>
      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
        <Field label="ردیف عمرانی">
          <Select value={f.line_id} disabled={value !== 'new'} onChange={(e) => setF({ ...f, line_id: e.target.value })}>
            <Opt value="">—</Opt>
            {capex.map((l) => <Opt key={l.id} value={l.id}>{faNum(l.chart_code, lang)} — {l.title}</Opt>)}
          </Select>
        </Field>
        <Field label="عنوان پروژه"><Input value={f.title ?? ''} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
        <Field label="محل"><Input value={f.location ?? ''} onChange={(e) => setF({ ...f, location: e.target.value })} /></Field>
        <Field label="الگوی متره">
          <Select value={f.pattern} onChange={(e) => { setF({ ...f, pattern: e.target.value }); setInputs({}); }}>
            {Object.entries(BOQ_PATTERNS).map(([k, v]) => <Opt key={k} value={k}>{v.label}</Opt>)}
          </Select>
        </Field>
        <Field label="سال شروع"><Input ltr value={f.start_year ?? ''} onChange={(e) => setF({ ...f, start_year: e.target.value })} /></Field>
        <Field label="ماه شروع">
          <Select value={f.start_month} onChange={(e) => setF({ ...f, start_month: e.target.value })}>
            {JALALI_MONTHS.map((m, i) => <Opt key={m} value={i + 1}>{m}</Opt>)}
          </Select>
        </Field>
        <Field label="مدت (ماه)"><Input ltr value={f.duration_months ?? ''} onChange={(e) => setF({ ...f, duration_months: e.target.value })} /></Field>
        <Field label="منحنی پیشرفت">
          <Select value={f.curve} onChange={(e) => setF({ ...f, curve: e.target.value })}>
            <Opt value="linear">خطی</Opt><Opt value="s">منحنی S (کند در شروع و پایان)</Opt>
          </Select>
        </Field>
      </div>
      <h4 className="font-bold mt-4 mb-2"><T>متره</T> — {spec.label}</h4>
      {spec.fields.length === 0 ? (
        <Note tone="info">این الگو فهرست اقلام می‌گیرد؛ در نسخهٔ فعلی از قالب اکسل (ستون «ورودی‌های متره») وارد کنید.</Note>
      ) : (
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))' }}>
          {spec.fields.map((fl) => (
            <Field key={fl.key} label={fl.label} hint={fl.kind === 'money' ? unitLabel() : undefined}>
              {fl.kind === 'select'
                ? <Select value={inputs[fl.key] ?? ''} onChange={(e) => setInputs({ ...inputs, [fl.key]: e.target.value })}>
                    <Opt value="">—</Opt>{fl.options?.map((o) => <Opt key={o.value} value={o.value}>{o.label}</Opt>)}
                  </Select>
                : <Input ltr={fl.kind !== 'text'} value={inputs[fl.key] ?? ''} onChange={(e) => setInputs({ ...inputs, [fl.key]: e.target.value })} />}
            </Field>
          ))}
        </div>
      )}
      {f.pattern === 'asphalt_new' && <Note tone="info">لایه‌های آسفالت جدید (ضخامت و بهای هر تن) را از قالب اکسل وارد کنید یا الگوی «روکش» را برای یک لایه به کار ببرید.</Note>}
      <p className="text-xs text-muted mt-2"><T>به جمع متره ضریب پیش‌بینی‌نشده (۵٪) و طراحی و نظارت (۶٪) افزوده و سهم هر سال با تورم پیمانکاری تعدیل می‌شود.</T></p>
    </Modal>
  );
}

function ProgressModal({ value, onClose, onSaved }: { value: Project | null; onClose: () => void; onSaved: () => Promise<void> }) {
  const { budget } = useBudget();
  const notify = useToast();
  const [v, setV] = useState('');
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (value) setV(String(Math.round(Number(value.progress_pct) * 100))); }, [value]);
  if (!value || !budget) return null;
  return (
    <Modal open onClose={onClose} title={`پیشرفت فیزیکی — ${value.title}`}
      footer={<Button variant="primary" icon="check" loading={busy} onClick={async () => {
        setBusy(true);
        try { await budgetApi.setProgress(budget.id, value.id, Math.min(100, Math.max(0, Number(v))) / 100); notify(null, 'پیشرفت ثبت شد'); await onSaved(); }
        catch (e) { notify(e); } finally { setBusy(false); }
      }}>ثبت</Button>}>
      <Field label="درصد پیشرفت کار امسال" hint="ارزش کسب‌شده (EV) = پیشرفت × سهم امسال">
        <Input ltr type="number" min={0} max={100} value={v} onChange={(e) => setV(e.target.value)} />
      </Field>
    </Modal>
  );
}
