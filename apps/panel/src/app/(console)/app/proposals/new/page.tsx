'use client';
/* ویزارد ۲۱ مرحله‌ای — بزرگ‌ترین بخش سامانه.
   طراحی: مراحل از اسکیما می‌آیند، پیش‌نویس هر ۸۰۰ms خودکار ذخیره
   می‌شود (کاربر ۲۰ مرحله پر می‌کند؛ از دست رفتنش فاجعه است)، و مرحلهٔ
   آخر خروجی موتور مالی را با نمودار نشان می‌دهد. */
import { proposalBlock, useEntitlement } from '@/lib/api/use-entitlement';
import { LicenseGate } from '@/components/org/LicenseGate';
import { T } from '@/components/ui/T';
import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Badge, Button, Card, Icon, Modal, Note, SectionTitle, StatCard, Table } from '@/components/ui';
import { CashFlowChart, ChartFrame, Donut, DonutLegend, Gauge, ProgressBar, Tornado, VBar } from '@/components/charts';
import { StepRenderer } from '@/components/wizard/StepRenderer';
import { COST_STEPS, CostBreakdownPanel } from '@/components/wizard/CostBreakdownPanel';
import { WizardTour, useFirstVisitTour } from '@/components/wizard/WizardTour';
import { WIZ_STEPS } from '@/lib/generated/wizard-schema';
import { emptyDraft, overallProgress, stepProgress, type Draft } from '@/lib/wizard/draft';
import { runValidation, summarize, type ValidationRule } from '@/lib/wizard/validation';
import { computeDetailedKPIs, sensitivity } from '@/lib/engine/finance';
import { useAppStore, useAppearance, useLocalScope, useSession } from '@/lib/store/app-store';
import { canEditProposals } from '@/lib/rbac';
import Link from 'next/link';
import { fmt, fmtDec, toFaDigits, toJalali, fmtPct } from '@/lib/format';
import { draftToWorkbookRows, parseWorkbookRows } from '@/lib/excel/mapping';
import { effectiveRule, licenseOrgId } from '@/lib/selectors';
import { newProposalId } from '@/lib/proposals/actions';
import { API_BASE, DATA_MODE, api, ensureAccessToken } from '@/lib/api/client';
import { saveBlob } from '@/lib/api/report-service';
import { formatLang } from '@/lib/format';

const DRAFT_KEY = 'qortex_wizard_draft_v1';

/** ناظر حق ساخت طرح ندارد (همان قاعدهٔ بک‌اند — rbac.ts › canEditProposals).
    مسیر قابل تایپ است، پس فقط پنهان‌کردن دکمه کافی نیست: بدون این گارد،
    ناظر ۲۱ مرحله را پر می‌کرد و تازه در ذخیره با ۴۰۳ روبه‌رو می‌شد.
    گارد در یک کامپوننت بیرونی است تا قاعدهٔ ترتیب هوک‌ها در ویزارد نشکند. */
export default function WizardPage() {
  const session = useSession();
  if (session && !canEditProposals(session.role)) {
    return (
      <div className="grid gap-3" style={{ maxWidth: 640 }}>
        <Note tone="info"><T>نقش ناظر فقط اجازهٔ مشاهدهٔ طرح‌ها را دارد. برای ساخت طرح جدید با مدیر سازمان تماس بگیرید.</T></Note>
        <div><Link href="/app/proposals"><Button variant="soft" icon="file"><T>بازگشت به طرح‌ها</T></Button></Link></div>
      </div>
    );
  }
  return <Suspense fallback={<Card><div className="skeleton" style={{ height: 320 }} /></Card>}><WizardEditor /></Suspense>;
}

function WizardEditor() {
  const router = useRouter();
  const db = useAppStore((s) => s.db);
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور — app-store.ts › useLocalScope
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const appearance = useAppearance();
  /* کورتکس پلاس — ‎?edit=<id>‎ همان ویزارد را روی طرح ثبت‌شده باز می‌کند (ویرایش = نسخهٔ تازه).
     پیش‌نویس ویرایش کلید جدای خودش را دارد تا با «طرح تازه»ی نیمه‌کاره قاطی نشود. */
  const session = useSession();
  const editId = useSearchParams()?.get('edit') ?? null;
  const editing = editId ? (db.proposals ?? []).find((x: any) => x.id === editId && x.orgId === scope.orgId) : null;
  const draftKey = editId ? `${DRAFT_KEY}:${editId}` : DRAFT_KEY;
  /* طرح تازه فقط با لایسنس فعال و سهمیهٔ باقی‌مانده — پیش‌تر کاربر ۲۱ گام را پر می‌کرد و آخرش ۴۰۲ می‌گرفت */
  const { ent } = useEntitlement();
  const blocked = editId ? null : proposalBlock(ent);

  const [draft, setDraft] = useState<Draft>(emptyDraft);
  const [idx, setIdx] = useState(0);
  const [saved, setSaved] = useState<Date | null>(null);
  const [showJump, setShowJump] = useState(false);
  const [ready, setReady] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);
  /* تور فقط اولین بار خودکار باز می‌شود؛ بعد از آن با دکمهٔ «راهنما» */
  const [tourOpen, setTourOpen] = useFirstVisitTour(ready);

  /* بازیابی پیش‌نویس */
  useEffect(() => {
    if (ready) return;
    if (editId && !editing) return;   // تا رسیدن طرح از سرور صبر کن
    try {
      const raw = localStorage.getItem(draftKey);
      if (!raw && editing?.wizard) {
        setDraft({ ...emptyDraft(), ...structuredClone(editing.wizard) });
      } else if (raw) {
        const parsed = JSON.parse(raw);
        setDraft({ ...emptyDraft(), ...parsed.draft });
        setIdx(Math.min(parsed.step ?? 0, WIZ_STEPS.length - 1));
        setSaved(parsed.savedAt ? new Date(parsed.savedAt) : null);
      }
    } catch { /* پیش‌نویس خراب = شروع تازه */ }
    setReady(true);
  }, [ready, editId, editing, draftKey]);

  /* ذخیرهٔ خودکار با تأخیر — با هر کلید ذخیره نکن، ولی هرگز بیش از یک
     ثانیه دادهٔ ذخیره‌نشده نگه ندار */
  useEffect(() => {
    if (!ready) return;
    const id = setTimeout(() => {
      const at = new Date();
      try {
        localStorage.setItem(draftKey, JSON.stringify({ draft, step: idx, savedAt: at.toISOString() }));
        setSaved(at);
      } catch { toast('ذخیرهٔ خودکار ناموفق بود — احتمالاً حافظهٔ مرورگر پر است.', 'error'); }
    }, 800);
    return () => clearTimeout(id);
  }, [draft, idx, ready, toast, draftKey]);

  const step = WIZ_STEPS[idx];
  const isReview = step.key === 'review';
  /* در راست‌به‌چپ «بعد» یعنی چپ، در چپ‌به‌راست یعنی راست */
  const rtl = appearance.lang !== 'en';
  const back = rtl ? 'chevronRight' : 'chevronLeft';
  const forward = rtl ? 'chevronLeft' : 'chevronRight';

  const rules: ValidationRule[] = useMemo(() => {
    /* همان تفسیرِ صفحهٔ «اعتبارسنجی» (selectors.effectiveRule — کلید = کد قانون، {severity, disabled}).
       پیش‌تر اینجا با شناسهٔ قانون و فیلد isActive خوانده می‌شد که صفحهٔ تنظیمات هرگز نمی‌نوشت؛
       یعنی خاموش‌کردن یا تغییر شدتِ قانون برای سازمان روی ویزارد هیچ اثری نداشت. */
    return (db.validationRules ?? []).map((r: ValidationRule) => {
      const e = effectiveRule(r as any, db.orgValidationOverrides, scope.orgId);
      return { ...r, severity: e.severity as ValidationRule['severity'], isActive: e.isActive !== false };
    });
  }, [db.validationRules, db.orgValidationOverrides, scope.orgId]);

  const kpis = useMemo(() => computeDetailedKPIs(draft as any), [draft]);
  const findings = useMemo(
    () => runValidation(draft, rules, { npv: kpis.npv, irr: kpis.irr, bep: kpis.bep }),
    [draft, rules, kpis],
  );
  const sum = summarize(findings);
  const errorByField = useMemo(
    () => Object.fromEntries(findings.filter((f) => f.severity === 'error').map((f) => [f.field, f.label])),
    [findings],
  );
  const progress = overallProgress(draft);

  const go = useCallback((n: number) => {
    setIdx(Math.max(0, Math.min(WIZ_STEPS.length - 1, n)));
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, []);

  /* ── اکسل ──
     حالت سرور (v1.5): همان قالب رسمیِ xlsx سرور (template.xlsx) با سلول‌های پرشده و شیت «خروجی» موتور سرور
     (POST /exports/draft.xlsx) و ورود با /exports/proposals/import (بازرسی ماکرو/فرمول/پیوند بیرونی).
     حالت نمایشی: CSV همان نگاشت دوطرفه (lib/excel/mapping). */
  const exportExcel = async () => {
    if (DATA_MODE === 'api') {
      try {
        const at = await ensureAccessToken();
        const res = await fetch(`${API_BASE}/exports/draft.xlsx`, { method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-Lang': formatLang(), ...(at ? { Authorization: `Bearer ${at}` } : {}) },
          body: JSON.stringify({ draft }) });
        if (!res.ok) throw new Error('ساخت فایل اکسل ناموفق بود.');
        saveBlob(await res.blob(), `${(draft.general?.title || 'Qortex').toString().slice(0, 60)}.xlsx`);
        toast('فایل اکسل ساخته شد.', 'success');
      } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
      return;
    }
    const rows = draftToWorkbookRows(draft);
    const csv = rows.map((r) => r.map((c) => `"${String(c ?? '').replace(/"/g, '""')}"`).join(',')).join('\r\n');
    const blob = new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `qortex-draft-${Date.now()}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
    toast('خروجی CSV گرفته شد (حالت نمایشی).', 'info');
  };

  const importFile = async (f: File) => {
    if (DATA_MODE === 'api' && f.name.toLowerCase().endsWith('.xlsx')) {
      try {
        const form = new FormData(); form.append('file', f);
        const r = await api.upload<{ draft: Draft; value_count: number; invalid_cells?: { cell: string; value: string }[] }>('/exports/proposals/import', form);
        setDraft({ ...draft, ...r.draft } as Draft);
        toast(`داده‌های فایل روی پیش‌نویس اعمال شد (${toFaDigits(r.value_count)} مقدار) — پیش از ثبت بازبینی کنید.`, 'success');
        if (r.invalid_cells?.length) {
          const list = r.invalid_cells.slice(0, 5).map((c) => `${c.cell} «${c.value}»`).join('، ');
          toast(`${toFaDigits(r.invalid_cells.length)} خانهٔ عددی خوانده نشد و خالی ماند: ${list}`, 'error');
        }
      } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
      return;
    }
    const text = await f.text();
    const rows = text.split(/\r?\n/).map((line) => line.split(',').map((c) => c.replace(/^"|"$/g, '').replace(/""/g, '"')));
    const next = parseWorkbookRows(rows, draft);
    setDraft(next);
    toast('داده‌های فایل روی پیش‌نویس اعمال شد.', 'success');
  };

  const submit = () => {
    if (!sum.canSubmit) { toast('اول خطاهای الزامی را رفع کنید.', 'error'); return; }
    const title = draft.general?.title || 'طرح بدون عنوان';
    /* فیلدهای ویزارد و قالب اکسل «growthRatePercent» و «targetSharePercent» و جدول رقبا است؛ قبلاً
       growthRate/share/competitorMaxShare خوانده می‌شد که در ویزارد وجود ندارد → ماتریس BCG همیشه صفر. */
    const mk = (draft.market ?? {}) as Record<string, unknown>;
    const num = (v: unknown) => { const x = Number(String(v ?? '').replace(/[,٬]/g, '')); return Number.isFinite(x) ? x : 0; };
    const compShares = Array.isArray(mk.competitors) ? (mk.competitors as Record<string, unknown>[]).map((c) => num(c?.share)) : [];
    const market = {
      growthRate: num(mk.growthRatePercent ?? mk.growthRate),
      marketShare: num(mk.targetSharePercent ?? mk.share),
      competitorMaxShare: compShares.length ? Math.max(...compShares) : num(mk.competitorMaxShare),
    };
    if (editing) {
      /* ویرایش: همان رکورد؛ نسخهٔ تازه را سرور می‌سازد (حالت api) یا همین‌جا ثبت می‌شود (mock) */
      const id = editing.id;
      commit((d) => {
        const p = (d.proposals ?? []).find((x: any) => x.id === id);
        if (!p) return;
        const prevVersion = (d.proposalVersions?.[id] ?? [])[0]?.version ?? 1;
        Object.assign(p, { title, npv: kpis.npv, irr: kpis.irr, bep: kpis.bep, invest: kpis.invest, updated: toJalali(new Date()),
          projectType: draft.general?.projectType ?? p.projectType, ...market, wizard: draft, changeNote: 'ویرایش محتوای طرح در ویزارد' });
        d.proposalVersions = { ...(d.proposalVersions ?? {}), [id]: [
          { version: prevVersion + 1, editedBy: session?.name ?? '—', date: toJalali(new Date()), summary: 'ویرایش محتوای طرح در ویزارد', npv: kpis.npv, irr: kpis.irr },
          ...(d.proposalVersions?.[id] ?? []),
        ] };
      });
      localStorage.removeItem(draftKey);
      toast(`تغییرات «${title}» ثبت شد — NPV ${toFaDigits(fmt(kpis.npv))} میلیون ریال`, 'success');
      router.push(`/app/proposal/${id}`);
      return;
    }
    const id = newProposalId();
    commit((d) => {
      d.proposals = [{
        id, title, orgId: scope.orgId ?? 'o1',
        status: 'پیش‌نویس', npv: kpis.npv, irr: kpis.irr, bep: kpis.bep, invest: kpis.invest,
        updated: toJalali(new Date()), ...market, projectType: draft.general?.projectType ?? null,
        createdBy: scope.userId, wizard: draft,
      }, ...(d.proposals ?? [])];
      d.proposalVersions = { ...(d.proposalVersions ?? {}), [id]: [
        { version: 1, editedBy: session?.name ?? '—', date: toJalali(new Date()), summary: 'ایجاد اولیه', npv: kpis.npv, irr: kpis.irr },
      ] };
      const lic = (d.licenses ?? []).find((l: any) => licenseOrgId(l) === scope.orgId);
      if (lic) lic.proposalsUsed = (lic.proposalsUsed ?? 0) + 1;
    });
    localStorage.removeItem(draftKey);
    toast(`طرح «${title}» ثبت شد — NPV ${toFaDigits(fmt(kpis.npv))} میلیون ریال`, 'success');
    router.push(`/app/proposal/${id}`);
  };

  /* ذخیرهٔ دستی — همان مسیر ذخیرهٔ خودکار، ولی فوری و با تأیید دیداری.
     عمداً همان کلید و همان شکل داده را می‌نویسد تا دو مسیر ذخیره از هم
     واگرا نشوند. */
  const saveDraftNow = () => {
    try {
      const at = new Date();
      localStorage.setItem(draftKey, JSON.stringify({ draft, step: idx, savedAt: at.toISOString() }));
      setSaved(at);
      toast('پیش‌نویس ذخیره شد.', 'success');
    } catch {
      toast('ذخیره ناموفق بود — احتمالاً حافظهٔ مرورگر پر است.', 'error');
    }
  };

  if (blocked) return <LicenseGate title="ثبت طرح تازه بسته است" reason={blocked} />;
  if (!ready) return <Card><div className="skeleton" style={{ height: 320 }} /></Card>;

  return (
    <div className="grid gap-3">
      {/* سربرگ چسبان */}
      <Card pad={false} className="p-2 sticky top-[calc(var(--topbar-h))] z-10">
        <div className="flex items-center gap-2 flex-wrap">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              {editing && <span className="badge badge-warning truncate max-w-[180px]"><T>ویرایش:</T> {editing.title}</span>}
              <span className="badge badge-accent num">مرحله {toFaDigits(idx + 1)} از {toFaDigits(WIZ_STEPS.length)}</span>
              <h1 className="font-extrabold text-md truncate">{step.title}</h1>
            </div>
            {step.desc && <p className="text-xs text-muted truncate">{step.desc}</p>}
          </div>
          <div className="flex items-center gap-1 flex-wrap">
            {/* ذخیرهٔ خودکار هست، ولی کاربر باید بتواند *عمداً* ذخیره کند
                و بازخورد ببیند — «نمی‌دانم ذخیره شد یا نه» خودش یک
                نگرانی واقعی است. */}
            <Button size="sm" variant="soft" icon="save" onClick={saveDraftNow}><T>ذخیرهٔ موقت</T></Button>
            {/* راهنما کنار بقیهٔ ابزارها می‌نشیند تا وقتی کاربر گیر
                می‌کند، همان‌جا که نگاه می‌کند پیدایش کند. */}
            <Button size="sm" variant="ghost" icon="info" onClick={() => setTourOpen(true)}><T>راهنما</T></Button>
            <Button size="sm" variant="ghost" icon="list" onClick={() => setShowJump(true)}><T>مراحل</T></Button>
            <Button size="sm" variant="ghost" icon="upload" onClick={() => fileRef.current?.click()}><T>ورود از فایل</T></Button>
            <Button size="sm" variant="ghost" icon="download" onClick={exportExcel}><T>خروجی</T></Button>
            <input ref={fileRef} type="file" accept=".csv,.xlsx" hidden
              onChange={(e) => { const f = e.target.files?.[0]; if (f) importFile(f); e.target.value = ''; }} />
          </div>
        </div>
        <div className="mt-2"><ProgressBar value={progress} label={`تکمیل کلی${saved ? ` · ذخیرهٔ خودکار ${toJalali(saved, { hour: '2-digit', minute: '2-digit' })}` : ''}`} /></div>
      </Card>

      {/* نوار مراحل — اسکرول افقیِ دیدنی.
          قبلاً scrollbar-none بود: ۲۱ مرحله بیرون از قاب می‌ماند و هیچ
          نشانه‌ای نبود که ادامه دارد، پس کاربر فکر می‌کرد مرحله‌ها همان
          چند تای اول‌اند. */}
      <div className="wizard-steps">
        {WIZ_STEPS.map((s, i) => {
          const p = stepProgress(draft, s.key);
          const done = p.total > 0 && p.pct === 100;
          const active = i === idx;
          return (
            <button key={s.key} onClick={() => go(i)}
              className="btn btn-sm shrink-0"
              style={active
                ? { background: 'rgb(var(--accent))', color: '#101010', borderColor: 'transparent' }
                : done ? { borderColor: 'rgb(var(--success) / .4)', color: 'rgb(var(--success))' } : undefined}
              title={s.title}>
              <Icon name={done && !active ? 'check' : s.icon} size={14} />
              <span className="hidden sm:inline">{s.label}</span>
              <span className="sm:hidden num">{toFaDigits(i + 1)}</span>
            </button>
          );
        })}
      </div>

      <Card>
        {isReview
          ? <ReviewStep draft={draft} kpis={kpis} findings={findings} onJump={(stepNo) => go(Math.max(0, stepNo - 1))} />
          : <StepRenderer step={step} draft={draft} onChange={setDraft} errors={errorByField} />}
        {/* تفکیک هزینه فقط در مرحله‌هایی که خودشان روی این اعداد اثر
            دارند — وگرنه کارتی که در بیست مرحله ثابت است، نویز می‌شود. */}
        {!isReview && COST_STEPS.has(step.key) && <CostBreakdownPanel draft={draft} />}
      </Card>

      {/* جهت فلش با جهت خواندن عوض می‌شود. در انگلیسی «قبل» به چپ اشاره می‌کند؛ با آیکون ثابت،
          هر دو فلش رو به داخل می‌شدند. روی گوشی «مرحلهٔ بعد» به سطر دوم می‌رفت ⇒ نشان‌ها جدا،
          دو دکمه همیشه در یک سطر. */}
      {(sum.errors.length > 0 || sum.warnings.length > 0) && (
        <div className="flex items-center gap-2 flex-wrap justify-end">
          {sum.errors.length > 0 && <Badge tone="danger" dot>{toFaDigits(sum.errors.length)} خطا</Badge>}
          {sum.warnings.length > 0 && <Badge tone="warning" dot>{toFaDigits(sum.warnings.length)} هشدار</Badge>}
        </div>
      )}
      <div className="wizard-nav">
        <Button icon={back} onClick={() => go(idx - 1)} disabled={idx === 0}><T>مرحلهٔ قبل</T></Button>
        {isReview
          ? <Button variant="primary" icon="check" onClick={submit} disabled={!sum.canSubmit}><T>{editing ? 'ثبت تغییرات طرح' : 'ثبت نهایی طرح'}</T></Button>
          : <Button variant="primary" icon={forward} onClick={() => go(idx + 1)}><T>مرحلهٔ بعد</T></Button>}
      </div>

      <WizardTour open={tourOpen} onClose={() => setTourOpen(false)} />

      <Modal open={showJump} onClose={() => setShowJump(false)} title="پرش به مرحله" wide>
        <div className="grid gap-1" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
          {WIZ_STEPS.map((s, i) => {
            const p = stepProgress(draft, s.key);
            return (
              <button key={s.key} className="glass-sm p-2 text-start flex items-center gap-2"
                onClick={() => { go(i); setShowJump(false); }}>
                <span className="badge num">{toFaDigits(i + 1)}</span>
                <span className="flex-1 min-w-0">
                  <span className="block font-semibold truncate">{s.label}</span>
                  {p.total > 0 && <span className="block text-xs text-muted num">{toFaDigits(p.filled)} از {toFaDigits(p.total)} پر شده</span>}
                </span>
                {p.total > 0 && p.pct === 100 && <Icon name="check" size={16} className="text-[rgb(var(--success))]" />}
              </button>
            );
          })}
        </div>
      </Modal>
    </div>
  );
}

/* ══════════ مرحلهٔ ۲۱ — بازبینی نهایی ══════════ */
function ReviewStep({ draft, kpis, findings, onJump }: {
  draft: Draft; kpis: ReturnType<typeof computeDetailedKPIs>; findings: ReturnType<typeof runValidation>; onJump: (step: number) => void;
}) {
  const sum = summarize(findings);
  const costData = [
    { name: 'پرسنل', value: Math.round(kpis.breakdown.personnel) },
    { name: 'مواد/خدمت مستقیم', value: Math.round(kpis.breakdown.direct) },
    { name: 'انرژی', value: Math.round(kpis.breakdown.energy) },
    { name: 'اجاره', value: Math.round(kpis.breakdown.rent) },
    { name: 'نگهداری', value: Math.round(kpis.breakdown.maintenance) },
    { name: 'استهلاک', value: Math.round(kpis.breakdown.depreciation) },
    { name: 'سربار', value: Math.round(kpis.breakdown.overhead) },
  ].filter((d) => d.value > 0);

  const tornado = (['price', 'variableCost', 'invest', 'utilization'] as const).map((v) => {
    const s = sensitivity(draft as any, v);
    const base = s.points.find((p) => p.delta === 0)?.npv ?? 0;
    const low = (s.points.find((p) => p.delta === -0.2)?.npv ?? base) - base;
    const high = (s.points.find((p) => p.delta === 0.2)?.npv ?? base) - base;
    return { name: s.label, low, high };
  });

  const yearly = kpis.yearly.map((y) => ({
    name: toFaDigits(`سال ${y.year}`),
    درآمد: Math.round(y.revenue), هزینه: Math.round(y.variableCost + y.fixedCost), 'سود خالص': Math.round(y.netAfterTax),
  }));

  return (
    <div className="grid gap-3">
      <SectionTitle icon="check" title="بازبینی نهایی" sub="خروجی موتور محاسباتی بر اساس داده‌هایی که وارد کرده‌اید" />

      {sum.errors.length > 0 && (
        <Note tone="danger">
          <div className="font-bold mb-1">{toFaDigits(sum.errors.length)} خطای الزامی — تا رفع نشوند طرح ثبت نمی‌شود</div>
          <ul className="grid gap-1">
            {sum.errors.map((f) => (
              <li key={f.ruleId} className="flex items-center gap-2 flex-wrap">
                <span>{f.label}</span>
                {f.step && <button className="btn btn-sm btn-soft" onClick={() => onJump(f.step!)}>رفتن به مرحله {toFaDigits(f.step)}</button>}
              </li>
            ))}
          </ul>
        </Note>
      )}
      {sum.warnings.length > 0 && (
        <Note tone="warning">
          <div className="font-bold mb-1">{toFaDigits(sum.warnings.length)} هشدار — ثبت ممکن است، ولی کیفیت طرح پایین می‌آید</div>
          <ul className="grid gap-1">
            {sum.warnings.map((f) => (
              <li key={f.ruleId} className="flex items-center gap-2 flex-wrap">
                <span>{f.label}</span>
                {f.step && <button className="btn btn-sm btn-ghost" onClick={() => onJump(f.step!)}><T>اصلاح</T></button>}
              </li>
            ))}
          </ul>
        </Note>
      )}
      {!findings.length && <Note tone="success"><T>همهٔ قوانین اعتبارسنجی سبز است.</T></Note>}

      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
        <StatCard icon="trend" value={toFaDigits(fmt(kpis.npv))} label="NPV (میلیون ریال)" tone={kpis.npv >= 0 ? 'success' : 'danger'} />
        <StatCard icon="percent" value={fmtPct(kpis.irr)} label="IRR" tone={(kpis.irr ?? 0) > 0 ? 'success' : 'danger'} />
        <StatCard icon="gauge" value={fmtPct(kpis.bep)} label="نقطهٔ سربه‌سر" tone="warning" />
        <StatCard icon="currency" value={toFaDigits(fmt(kpis.invest))} label="کل سرمایه‌گذاری (میلیون ریال)" />
        <StatCard icon="clock" value={kpis.pbp != null ? `${toFaDigits(fmtDec(kpis.pbp, 1))} ماه` : '—'} label="دورهٔ برگشت سرمایه" />
        <StatCard icon="users" value={toFaDigits(fmt(kpis.headcount))} label="اشتغال مستقیم (نفر)" />
      </div>

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(320px, 100%), 1fr))' }}>
        <ChartFrame title="جریان نقدی و بازگشت سرمایه" sub="ستون: جریان سال · خط: تجمعی تنزیل‌شده" height={280}>
          <CashFlowChart yearly={kpis.yearly} />
        </ChartFrame>
        <ChartFrame title="درآمد، هزینه و سود" sub="میلیون ریال — به قیمت جاری هر سال" height={280}>
          <VBar data={yearly} series={[
            { key: 'درآمد', label: 'درآمد' }, { key: 'هزینه', label: 'هزینه' }, { key: 'سود خالص', label: 'سود خالص' },
          ]} height={260} unit="میلیون ریال" />
        </ChartFrame>
      </div>

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(300px, 100%), 1fr))' }}>
        <ChartFrame title="ترکیب هزینه‌های سالانه" sub="در ظرفیت ۱۰۰٪" height={270}>
          <div className="grid gap-2" style={{ alignContent: 'center', height: '100%' }}>
            <Donut data={costData} height={165} centerValue={toFaDigits(fmt(costData.reduce((a, d) => a + d.value, 0)))} centerLabel="میلیون ریال" />
            <DonutLegend data={costData} />
          </div>
        </ChartFrame>
        <ChartFrame title="حساسیت NPV" sub="اثر تغییر ۲۰٪± هر متغیر بر NPV" height={270}>
          <Tornado rows={tornado} height={250} />
        </ChartFrame>
        <Card>
          <SectionTitle icon="gauge" title="نقطهٔ سربه‌سر" />
          <div className="grid place-items-center gap-2">
            <Gauge value={kpis.bep} size={160} sub="از ظرفیت کامل" />
            <p className="text-xs text-muted text-center max-w-[240px]">
              طرح از این درصدِ ظرفیت به بعد سودده می‌شود. زیر ۵۰٪ یعنی حاشیهٔ امن خوبی در برابر افت فروش دارید.
            </p>
          </div>
        </Card>
      </div>

      <Card>
        <SectionTitle icon="file" title="صورت مالی پیش‌بینی‌شده" sub="همهٔ ارقام به میلیون ریال" />
        <Table nowrapHead head={['سال', 'بهره‌برداری', 'درآمد', 'هزینهٔ متغیر', 'هزینهٔ ثابت', 'سود قبل مالیات', 'مالیات', 'سود خالص', 'جریان نقدی', 'تجمعی تنزیل‌شده']}>
          {kpis.yearly.map((y) => (
            <tr key={y.year}>
              <td className="num">{toFaDigits(y.year)}</td>
              <td className="num">{toFaDigits(fmtDec(y.utilization * 100, 0))}٪</td>
              <td className="num">{toFaDigits(fmt(y.revenue))}</td>
              <td className="num">{toFaDigits(fmt(y.variableCost))}</td>
              <td className="num">{toFaDigits(fmt(y.fixedCost))}</td>
              <td className="num">{toFaDigits(fmt(y.net))}</td>
              <td className="num">{toFaDigits(fmt(y.tax))}</td>
              <td className="num" style={{ color: y.netAfterTax >= 0 ? 'rgb(var(--success))' : 'rgb(var(--danger))' }}>{toFaDigits(fmt(y.netAfterTax))}</td>
              <td className="num">{toFaDigits(fmt(y.cashFlow))}</td>
              <td className="num" style={{ color: y.cumulativeDiscounted >= 0 ? 'rgb(var(--success))' : 'rgb(var(--text-2))' }}>{toFaDigits(fmt(y.cumulativeDiscounted))}</td>
            </tr>
          ))}
        </Table>
      </Card>

      <Card>
        <SectionTitle icon="briefcase" title="ساختار سرمایه‌گذاری" />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
          <StatCard icon="building" value={toFaDigits(fmt(kpis.investment.fixedCapital))} label="سرمایهٔ ثابت (میلیون ریال)" />
          <StatCard icon="refresh" value={toFaDigits(fmt(kpis.investment.workingCapital))} label="سرمایه در گردش (میلیون ریال)" tone="warning" />
          <StatCard icon="percent" value={`${toFaDigits(fmtDec(kpis.ror, 1))}٪`} label="نرخ بازدهی سرمایه" tone="success" />
          <StatCard icon="target" value={kpis.employmentRatio != null ? toFaDigits(fmt(kpis.employmentRatio)) : '—'} label="سرمایه به ازای هر شغل (میلیون ریال)" />
        </div>
      </Card>
    </div>
  );
}
