'use client';
import { useT } from '@/lib/i18n';
/* گزارش‌گیری — بند ۱۶٫۱ ROADMAP.

   خواستهٔ مالک: سوپرادمین و مدیران سازمان، هرکدام در حد دسترسی خودشان،
   از کاربران، سازمان‌ها، طرح‌ها، خریدها، لایسنس‌ها و (فقط سوپرادمین)
   لاگ‌ها گزارش بگیرند — با جدول و نمودار، فیلتر، گروه‌بندی،
   مرتب‌سازی، زمان‌بندی، ساخت و دانلود مجدد، و خروجی PDF و Excel.

   ══ دو چیزی که این صفحه عمداً *نمی‌کند* ══

   ۱) جمع و گروه‌بندی را خودش حساب نمی‌کند. سرور این کار را می‌کند و
      نتیجه را می‌دهد. اگر اینجا هم حساب می‌شد، همان تلهٔ «موتور در سه
      جا» تکرار می‌شد که CLAUDE.md دربارهٔ موتور مالی هشدار داده.
      تنها استثنا حالت `mock` است — بدون سرور، روی دادهٔ اولیه.

   ۲) دامنهٔ داده را باز نمی‌کند. هیچ انتخابی در این صفحه نمی‌تواند مدیر
      سازمان را به دادهٔ سازمان دیگر برساند؛ سرور دامنه را از نقش
      می‌بندد و درخواستِ بازتر را رد می‌کند. آنچه اینجا هست فقط این است
      که چیزی پیشنهاد نشود که سرور ردش می‌کند. */

import { T } from '@/components/ui/T';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Badge, Button, Card, Empty, Field, Input, Note,
  Pagination, Select, SectionTitle, Skeleton, StatCard, Table,
} from '@/components/ui';
import { DatePicker } from '@/components/ui/DatePicker';
import { ChartFrame, HBar } from '@/components/charts';
import { ChartControls, DEFAULT_CHART_VIEW, applyChartView, type ChartView } from '@/components/charts/ChartControls';
import { useAppStore, useGrants, useLocalScope } from '@/lib/store/app-store';
import { EMPTY_TOGGLES } from '@/lib/platform-toggles';
import { canAccessPath } from '@/lib/rbac';
import { fmt, fmtDec, toFaDigits, toJalali } from '@/lib/format';
import {
  SCHEDULES, SCHEDULE_LABEL, cellText, defaultSpec, isBudgetSubject, normalizeSpec,
  scopeFor, subjectsFor, toCsv,
  type ReportResult, type ReportSpec, type ReportSubject, type Schedule,
} from '@/lib/reports';
import {
  createSaved, deleteSaved, downloadRun, runBudgetSaved, exportReport, getSubjects, listRuns, listSaved,
  printHtml, reportIsLive, runReport, saveBlob, updateSaved,
  type ReportRun, type SavedReport,
} from '@/lib/api/report-service';

export default function ReportsPage() {
  const t = useT();
  const db = useAppStore((s) => s.db);
  const session = useAppStore((s) => s.session)!;
  const local = useLocalScope();

  /* دامنه از نقش. در حالت `api` سرور همین را دوباره و *معتبر* می‌گوید.

     ⚠️ شناسهٔ سازمان از `useLocalScope` می‌آید، نه از `session.orgId`
     (تلهٔ ۲۶): نشستِ بک‌اند UUID دارد ولی دادهٔ محلی «o1» را می‌شناسد،
     و مقایسهٔ مستقیم در حالت mock بی‌صدا صفر ردیف می‌داد. */
  const scope = useMemo(
    () => scopeFor(session.role, local.orgId),
    [session.role, local.orgId],
  );

  /* کورتکس پلاس v1.4.0 — موضوع‌های بودجه فقط وقتی پیشنهاد می‌شوند که مسیر بودجه برای این کاربر باز است
     (پلتفرم ← نقش ← اعطا)؛ سرویس بودجه خودش هم نقش بودجه‌ای را دوباره می‌سنجد. */
  const toggles = useAppStore((s) => s.db.platformToggles) ?? EMPTY_TOGGLES;
  const grants = useGrants();
  const budgetAllowed = scope.level === 'org' && canAccessPath('/app/budget', session.role, local.userId, grants, toggles);
  const [subjects, setSubjects] = useState<ReportSubject[]>(() => subjectsFor(scope));
  const [pdfOnServer, setPdfOnServer] = useState(false);
  const [spec, setSpec] = useState<ReportSpec>(() => defaultSpec(subjectsFor(scope)[0]));
  const [result, setResult] = useState<ReportResult | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState('');
  const [chartView, setChartView] = useState<ChartView>(DEFAULT_CHART_VIEW);

  const [saved, setSaved] = useState<SavedReport[]>([]);
  const [runs, setRuns] = useState<ReportRun[]>([]);
  const [saveName, setSaveName] = useState('');
  const [saveSchedule, setSaveSchedule] = useState<Schedule>('off');
  const [saveFmt, setSaveFmt] = useState<'xlsx' | 'pdf'>('xlsx');
  const [exporting, setExporting] = useState('');

  const subject = useMemo(
    () => subjects.find((s) => s.key === spec.subject) ?? subjects[0],
    [subjects, spec.subject],
  );

  /* موضوع‌های مجاز از سرور می‌آیند — همان فهرستی که خودش هم به آن پایبند
     است. اگر سرور نبود، فراداده محلی می‌ماند. */
  useEffect(() => {
    let alive = true;
    void getSubjects(scope, { budget: budgetAllowed })
      .then((info) => {
        if (!alive) return;
        setSubjects(info.subjects);
        setPdfOnServer(info.pdfOnServer);
      })
      .catch(() => { /* سرور نبود — فراداده محلی می‌ماند */ });
    return () => { alive = false; };
  }, [scope, budgetAllowed]);

  const load = useCallback(async () => {
    if (!subject) return;
    setBusy(true);
    setError('');
    try {
      setResult(await runReport(normalizeSpec(spec, subject), scope, db));
    } catch (e) {
      setResult(null);
      setError(e instanceof Error ? e.message : 'اجرای گزارش ناموفق بود.');
    } finally {
      setBusy(false);
    }
  }, [spec, subject, scope, db]);

  useEffect(() => { void load(); }, [load]);

  const refreshSidecars = useCallback(() => {
    if (!reportIsLive) return;
    void listSaved({ budget: budgetAllowed }).then(setSaved).catch(() => undefined);
    void listRuns({ budget: budgetAllowed }).then(setRuns).catch(() => undefined);
  }, [budgetAllowed]);
  useEffect(() => { refreshSidecars(); }, [refreshSidecars]);

  if (!subject) return null;
  const budgetSubject = isBudgetSubject(subject.key);
  /* خروجی PDF موضوع بودجه همیشه روی سرویس بودجه ساخته می‌شود */
  const serverPdf = budgetSubject ? reportIsLive : pdfOnServer;

  const set = (patch: Partial<ReportSpec>) => setSpec((s) => ({ ...s, ...patch, page: patch.page ?? 1 }));
  const pickSubject = (s: ReportSubject) => { setSpec(defaultSpec(s)); setChartView(DEFAULT_CHART_VIEW); };

  const groupPoints = (result?.groups ?? []).map((g) => ({ name: g.label, value: g.count }));
  const shownGroups = applyChartView(groupPoints, chartView);
  const groupLabel = result?.columns.find((c) => c.key === result.groupBy)?.label ?? '';

  /* ── خروجی ─────────────────────────────────────── */
  const doExport = async (fmtKind: 'xlsx' | 'pdf') => {
    setExporting(fmtKind);
    setError('');
    try {
      const title = saveName.trim() || subject.label;
      const out = await exportReport(normalizeSpec(spec, subject), fmtKind, title);
      saveBlob(out.blob, out.fileName);
      refreshSidecars();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'ساخت خروجی ناموفق بود.');
    } finally {
      setExporting('');
    }
  };

  /* چاپ مرورگر — وقتی WeasyPrint روی سرور نیست، این همان PDF را
     می‌دهد و از همان HTMLِ سرور ساخته می‌شود، پس ظاهرش یکی است. */
  const doPrint = async () => {
    setExporting('print');
    setError('');
    try {
      const html = reportIsLive
        ? await printHtml(normalizeSpec(spec, subject), saveName.trim() || subject.label)
        : localPrintHtml(result, saveName.trim() || subject.label);
      const w = window.open('', '_blank');
      if (!w) { setError('مرورگر پنجرهٔ چاپ را بست. اجازهٔ باز شدن پنجره را بدهید.'); return; }
      w.document.write(html);
      w.document.close();
      w.focus();
      setTimeout(() => w.print(), 300);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'آماده‌سازی چاپ ناموفق بود.');
    } finally {
      setExporting('');
    }
  };

  const doCsv = () => {
    if (!result) return;
    const blob = new Blob([toCsv(result)], { type: 'text/csv;charset=utf-8' });
    saveBlob(blob, `${saveName.trim() || subject.label}.csv`);
  };

  /* ── گزارش ذخیره‌شده ───────────────────────────── */
  const doSave = async () => {
    setError('');
    try {
      await createSaved(saveName.trim() || subject.label, normalizeSpec(spec, subject), saveSchedule, saveFmt);
      setSaveName('');
      refreshSidecars();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'ذخیرهٔ گزارش ناموفق بود.');
    }
  };

  const applySaved = (r: SavedReport) => {
    const s = subjects.find((x) => x.key === r.subject) ?? subject;
    const raw = r.spec as Partial<ReportSpec>;
    setSpec(normalizeSpec({ ...defaultSpec(s), ...raw, subject: s.key }, s));
    setSaveName(r.name);
    setSaveSchedule(r.schedule);
  };

  return (
    <div className="grid gap-3">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div>
          <h1 className="text-2xl font-extrabold"><T>گزارش‌گیری</T></h1>
          <p className="text-sm text-muted">
            <T>گزارش از کاربران، طرح‌ها، خریدها، لایسنس‌ها و بودجه — با جدول، نمودار و خروجی</T>
          </p>
        </div>
        <Badge tone={scope.level === 'platform' ? 'accent' : 'default'} dot>
          {scope.level === 'platform' ? 'دامنه: کل پلتفرم' : 'دامنه: سازمان شما'}
        </Badge>
      </div>

      <Note tone="info">
        <T>دامنهٔ داده از روی نقش شما بسته می‌شود. هیچ انتخابی در این صفحه آن را بازتر نمی‌کند.</T>
      </Note>

      {!reportIsLive && (
        <Note tone="warning">
          <T>بک‌اند وصل نیست؛ این گزارش روی دادهٔ نمونه ساخته شده و خروجی اکسل سرور در دسترس نیست.</T>
        </Note>
      )}
      {error && <Note tone="danger">{error}</Note>}

      {/* ── انتخاب موضوع ── */}
      <Card>
        <SectionTitle icon="report" title="موضوع گزارش" sub="فقط موضوع‌هایی که در سطح دسترسی شما هستند" />
        <div className="flex gap-2 flex-wrap">
          {subjects.map((s) => (
            <Button key={s.key} icon={s.icon} size="sm"
              variant={s.key === subject.key ? 'primary' : 'ghost'}
              onClick={() => pickSubject(s)}>
              {s.label}
            </Button>
          ))}
        </div>
      </Card>

      {/* ── سازندهٔ گزارش ── */}
      <Card>
        <SectionTitle icon="filter" title="سازندهٔ گزارش" sub="بازهٔ تاریخ، گروه‌بندی و مرتب‌سازی" />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
          <Field label="از تاریخ">
            <DatePicker value={spec.dateFrom} onChange={(iso) => set({ dateFrom: iso })} ariaLabel="از تاریخ" />
          </Field>
          <Field label="تا تاریخ">
            <DatePicker value={spec.dateTo} onChange={(iso) => set({ dateTo: iso })} ariaLabel="تا تاریخ" />
          </Field>
          <Field label="گروه‌بندی">
            <Select value={spec.groupBy} onChange={(e) => set({ groupBy: e.target.value })}>
              <option value=""><T>بدون گروه‌بندی</T></option>
              {subject.columns.filter((c) => c.groupable).map((c) => (
                <option key={c.key} value={c.key}>{c.label}</option>
              ))}
            </Select>
          </Field>
          <Field label="مرتب‌سازی">
            <Select value={spec.sort} onChange={(e) => set({ sort: e.target.value })}>
              {subject.columns.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
            </Select>
          </Field>
          <Field label="ترتیب">
            <Select value={spec.sortDir} onChange={(e) => set({ sortDir: e.target.value as 'asc' | 'desc' })}>
              <option value="desc"><T>نزولی</T></option>
              <option value="asc"><T>صعودی</T></option>
            </Select>
          </Field>
          <Field label="ردیف در هر صفحه">
            <Select value={spec.pageSize} onChange={(e) => set({ pageSize: Number(e.target.value) })}>
              {[10, 20, 50, 100].map((n) => <option key={n} value={n}>{toFaDigits(n)}</option>)}
            </Select>
          </Field>
        </div>

        {/* فیلتر متنی روی ستون‌های دسته‌ای — هر کدام جدا، نه یک جستجوی مبهم */}
        <div className="grid gap-2 mt-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
          {subject.columns.filter((c) => c.groupable).slice(0, 4).map((c) => (
            <Field key={c.key} label={`${t('فیلتر')} ${t(c.label)}`}>
              <Input value={spec.filters[c.key] ?? ''} placeholder="بخشی از مقدار"
                onChange={(e) => set({ filters: { ...spec.filters, [c.key]: e.target.value } })} />
            </Field>
          ))}
        </div>

        <div className="flex gap-2 flex-wrap mt-3">
          <Button variant="soft" icon="refresh" onClick={() => void load()} disabled={busy}>
            <T>اجرای دوباره</T>
          </Button>
          <Button variant="ghost" icon="x"
            onClick={() => { setSpec(defaultSpec(subject)); setChartView(DEFAULT_CHART_VIEW); }}>
            <T>پاک‌کردن فیلترها</T>
          </Button>
          <div className="flex-1" />
          <Button variant="soft" icon="download" onClick={doCsv} disabled={!result?.rows.length}>
            <T>خروجی CSV</T>
          </Button>
          <Button variant="soft" icon="save" onClick={() => void doExport('xlsx')}
            disabled={!reportIsLive || exporting !== ''}>
            {exporting === 'xlsx' ? <T>در حال ساخت…</T> : <T>خروجی اکسل</T>}
          </Button>
          {serverPdf ? (
            <Button variant="primary" icon="file" onClick={() => void doExport('pdf')} disabled={exporting !== ''}>
              {exporting === 'pdf' ? <T>در حال ساخت…</T> : <T>خروجی PDF</T>}
            </Button>
          ) : (
            <Button variant="primary" icon="print" onClick={() => void doPrint()} disabled={exporting !== ''}>
              <T>چاپ / ذخیره به PDF</T>
            </Button>
          )}
        </div>
      </Card>

      {/* ── خلاصه ── */}
      {busy && !result ? (
        <Card><Skeleton h={90} /></Card>
      ) : result && (
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))' }}>
          <StatCard icon="list" value={toFaDigits(fmt(result.total))} label="تعداد ردیف" />
          {result.columns.filter((c) => c.measure).map((c) => (
            <StatCard key={c.key} icon="trend" tone="success"
              value={toFaDigits(fmt(result.summary[c.key]?.sum ?? 0))}
              label={`مجموع ${c.label}`}
              sub={`میانگین ${toFaDigits(fmtDec(result.summary[c.key]?.avg ?? 0, 1))}`} />
          ))}
        </div>
      )}

      {/* ── نمودار گروه‌ها ── */}
      {result && result.groupBy && (
        <ChartFrame
          title={`تفکیک بر اساس ${groupLabel}`}
          sub="تعداد ردیف در هر گروه"
          height={Math.max(180, 34 * Math.max(1, shownGroups.length) + 26)}
          action={<ChartControls data={groupPoints} view={chartView} onChange={setChartView} />}
        >
          {shownGroups.length
            ? <HBar data={shownGroups} unit="ردیف" height={Math.max(160, 34 * shownGroups.length + 12)} />
            : <Empty title="گروهی برای نمایش نیست" />}
        </ChartFrame>
      )}

      {/* ── جدول ── */}
      <Card>
        <SectionTitle icon="file" title={subject.label}
          sub={result ? `${toFaDigits(fmt(result.total))} ردیف` : undefined} />
        {busy && !result ? <Skeleton h={140} /> : result && (
          <>
            <Table wide nowrapHead head={result.columns.map((c) => c.label)}
              empty={<Empty title="داده‌ای با این شرایط پیدا نشد"
                hint="بازهٔ تاریخ یا فیلترها را بازتر کنید." />}>
              {result.rows.map((row, i) => (
                <tr key={i}>
                  {result.columns.map((c) => (
                    <td key={c.key} className={c.kind === 'text' ? '' : 'num'}>
                      {renderCell(row[c.key], c.kind, budgetSubject)}
                    </td>
                  ))}
                </tr>
              ))}
            </Table>
            <Pagination page={result.page} pageSize={result.pageSize} total={result.total}
              onPage={(p) => setSpec((s) => ({ ...s, page: p }))} />
          </>
        )}
      </Card>

      {/* ── ذخیره و زمان‌بندی ── */}
      <Card>
        <SectionTitle icon="save" title="ذخیره و زمان‌بندی"
          sub="تنظیمات فعلی را نگه دارید تا بعداً با یک کلیک دوباره بگیرید" />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
          <Field label="نام گزارش">
            <Input value={saveName} placeholder={subject.label} onChange={(e) => setSaveName(e.target.value)} />
          </Field>
          <Field label="زمان‌بندی">
            <Select value={saveSchedule} onChange={(e) => setSaveSchedule(e.target.value as Schedule)}>
              {SCHEDULES.map((s) => <option key={s} value={s}>{SCHEDULE_LABEL[s]}</option>)}
            </Select>
          </Field>
          {budgetSubject && (
            <Field label="قالب فایل زمان‌بندی‌شده">
              <Select value={saveFmt} onChange={(e) => setSaveFmt(e.target.value as 'xlsx' | 'pdf')}>
                <option value="xlsx">Excel</option><option value="pdf">PDF</option>
              </Select>
            </Field>
          )}
          <Field label="&nbsp;">
            <Button variant="primary" icon="check" onClick={() => void doSave()} disabled={!reportIsLive}>
              <T>ذخیرهٔ گزارش</T>
            </Button>
          </Field>
        </div>

        {budgetSubject && (
          <Note tone="info"><T>گزارش بودجهٔ زمان‌بندی‌شده در موعد خودش از طرف شما ساخته می‌شود (یک واحد «خروجی» از سهمیه) و در «خروجی‌های ساخته‌شده» می‌ماند.</T></Note>
        )}
        <Table nowrapHead head={['نام', 'موضوع', 'زمان‌بندی', 'آخرین اجرا', '']}
          empty={<Empty title="هنوز گزارشی ذخیره نکرده‌اید"
            hint="با «ذخیرهٔ گزارش» تنظیمات فعلی نگه داشته می‌شود." />}>
          {saved.map((r) => (
            <tr key={r.id}>
              <td className="font-semibold">{r.name}</td>
              <td>{subjects.find((s) => s.key === r.subject)?.label ?? r.subject}</td>
              <td>
                <Select value={r.schedule} aria-label="زمان‌بندی"
                  onChange={(e) => void updateSaved(r.id, { schedule: e.target.value as Schedule }, !!r.budget)
                    .then(refreshSidecars).catch((e) => setError(e instanceof Error ? e.message : 'انجام نشد.'))}>
                  {SCHEDULES.map((s) => <option key={s} value={s}>{SCHEDULE_LABEL[s]}</option>)}
                </Select>
              </td>
              <td className="num text-muted">{r.lastRunAt ? toJalali(r.lastRunAt) : '—'}
                {r.lastError && <div className="text-xs" style={{ color: 'rgb(var(--danger))' }}>{r.lastError}</div>}</td>
              <td>
                <div className="flex gap-1">
                  <Button size="sm" variant="soft" icon="refresh" onClick={() => applySaved(r)}>
                    <T>اجرای دوباره</T>
                  </Button>
                  {r.budget && (
                    <Button size="sm" variant="soft" icon="download" onClick={() => void runBudgetSaved(r.id)
                      .then(refreshSidecars).catch((e) => setError(e instanceof Error ? e.message : 'ساخت خروجی ناموفق بود.'))}>
                      <T>ساخت خروجی</T>
                    </Button>
                  )}
                  <Button size="sm" variant="ghost" icon="trash" aria-label="حذف"
                    onClick={() => void deleteSaved(r.id, !!r.budget).then(refreshSidecars).catch((e) => setError(e instanceof Error ? e.message : 'حذف انجام نشد.'))} />
                </div>
              </td>
            </tr>
          ))}
        </Table>
      </Card>

      {/* ── تاریخچهٔ خروجی‌ها ── */}
      {runs.length > 0 && (
        <Card>
          <SectionTitle icon="archive" title="خروجی‌های ساخته‌شده"
            sub="همان فایلی که آن لحظه ساخته شد — بدون اجرای دوباره" />
          <Table nowrapHead head={['نام', 'فرمت', 'ردیف', 'تاریخ', '']}>
            {runs.map((r) => (
              <tr key={r.id}>
                <td className="font-semibold">{r.name}</td>
                <td><Badge tone={r.fmt === 'pdf' ? 'danger' : 'success'}>{r.fmt.toUpperCase()}</Badge></td>
                <td className="num">{toFaDigits(fmt(r.rowCount))}</td>
                <td className="num text-muted">{r.createdAt ? toJalali(r.createdAt) : '—'}</td>
                <td>
                  <Button size="sm" variant="ghost" icon="download"
                    onClick={() => void downloadRun(r.id, r.fileName, !!r.budget)
                      .then((out) => saveBlob(out.blob, out.fileName))
                      .catch((e) => setError(e instanceof Error ? e.message : 'دانلود ناموفق بود.'))}>
                    <T>دانلود مجدد</T>
                  </Button>
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
    </div>
  );
}

/* ── نمایش سلول ────────────────────────────────────────
   عدد خام در UI ممنوع است (CLAUDE.md): هر عدد از `fmt` و `toFaDigits`
   رد می‌شود و تاریخ از `toJalali`. */
function renderCell(value: unknown, kind: string, faText = false) {
  if (value === null || value === undefined || value === '') return '—';
  if (kind === 'bool') return value ? <Badge tone="success">بله</Badge> : <Badge>خیر</Badge>;
  if (kind === 'date') return toJalali(String(value).slice(0, 10));
  if (kind === 'percent') return `${toFaDigits(fmtDec(Number(value), 1))}٪`;
  if (kind === 'number' || kind === 'money') return toFaDigits(fmt(Number(value)));
  /* موضوع‌های بودجه متن ایمیل ندارند؛ سال و عنوان «سال 1407» با رقم فارسی نمایش داده می‌شود */
  return faText ? toFaDigits(cellText(value, 'text')) : cellText(value, 'text');
}

/* HTML چاپ برای حالت بدون سرور. در حالت `api` همین ساختار از سرور
   می‌آید (`/reporting/print`) تا خروجی دو مسیر یکی بماند. */
function localPrintHtml(result: ReportResult | null, title: string): string {
  if (!result) return '<html><body>—</body></html>';
  const esc = (s: unknown) => String(s ?? '—')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const head = result.columns.map((c) => `<th>${esc(c.label)}</th>`).join('');
  const body = result.rows
    .map((r) => `<tr>${result.columns.map((c) => `<td>${esc(cellText(r[c.key], c.kind))}</td>`).join('')}</tr>`)
    .join('');
  return `<!DOCTYPE html><html dir="rtl" lang="fa"><head><meta charset="UTF-8"><title>${esc(title)}</title>
<style>body{font-family:Tahoma,sans-serif;direction:rtl;font-size:11px}
h1{font-size:16px}table{width:100%;border-collapse:collapse}
th{background:#0b1a33;color:#fff;padding:6px;text-align:right}
td{border-bottom:1px solid #d6dee8;padding:5px;text-align:right}</style></head>
<body><h1>${esc(title)}</h1><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></body></html>`;
}
