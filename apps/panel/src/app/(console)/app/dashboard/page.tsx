'use client';
/* داشبورد — دو نمای کاملاً متفاوت:
   سوپرادمین دنبال سلامت کسب‌وکار پلتفرم است (لایسنس، درآمد، انقضا)،
   نقش‌های سازمانی دنبال وضعیت طرح‌های خودشان. یک داشبورد مشترک برای
   هر دو، به هیچ‌کدام جواب نمی‌داد. */
import { T } from '@/components/ui/T';
import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { Badge, Button, Card, Empty, Icon, SectionTitle, StatCard, Table } from '@/components/ui';
import { AreaTrend, ChartFrame, Donut, DonutLegend, Gauge, HBar, VBar } from '@/components/charts';
import { ChartControls, DEFAULT_CHART_VIEW, applyChartView } from '@/components/charts/ChartControls';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { BudgetDashboardCard } from '@/components/budget/DashboardCard';
import { directoryIsLive, getPlatformOverview, listOrgs, listProposals, type PlatformOverview } from '@/lib/api/directory-service';
import { fmt, fmtDec, toFaDigits, daysUntil, toJalali, fmtPct } from '@/lib/format';
import { ROLE_LABEL } from '@/lib/generated/features';
import { canEditProposals } from '@/lib/rbac';
import { computeDetailedKPIs } from '@/lib/engine/finance';
import { canAct, normalizeWorkflow } from '@/lib/proposals/review-flow';
import { syncIsLive } from '@/lib/api/workspace-sync';
import { api } from '@/lib/api/client';
import { CreateOrgCard } from '@/components/org/CreateOrgCard';
import { JoinInviteCard } from '@/components/org/JoinInviteCard';
import { LicenseStatusCard } from '@/components/org/LicenseStatusCard';
import { useEntitlement } from '@/lib/api/use-entitlement';
import { isLicenseActive, isTxnSuccessful, licenseSubjectName } from '@/lib/selectors';

const STATUS_TONE: Record<string, 'success' | 'warning' | 'danger' | 'default' | 'accent'> = {
  'تأییدشده': 'success', 'در حال بررسی': 'warning', 'پیش‌نویس': 'default', 'ردشده': 'danger', 'نیازمند اصلاح': 'accent',
};

export default function DashboardPage() {
  const db = useAppStore((s) => s.db);
  const session = useAppStore((s) => s.session)!;
  const isSuper = session.role === 'super_admin';

  /* کاربرِ بی‌سازمان (هر دو حالت): اول سازمان بسازد — وگرنه داشبورد خالی بود یا در حالت نمایشی دادهٔ سازمان دیگری را نشان می‌داد */
  // v8.4.1: کاربرِ بی‌سازمان یا سازمان می‌سازد یا با لینک دعوتی که گرفته عضو می‌شود
  if (!isSuper && !session.orgId) return <div className="grid gap-3"><CreateOrgCard /><JoinInviteCard /></div>;
  return isSuper ? <PlatformDashboard db={db} /> : <OrgDashboard db={db} session={session} />;
}

/* ══════════ داشبورد سازمانی ══════════ */
function OrgDashboard({ db, session }: { db: any; session: any }) {
  const { ent } = useEntitlement();
  const budgetOn = !ent || ent.unlimited || (ent.active && ent.features.includes('budget'));
  const canCreate = canEditProposals(session.role) && (!ent || ent.unlimited || ent.active);
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور — app-store.ts › useLocalScope
  const proposals = useMemo(
    () => (db.proposals ?? []).filter((p: any) => p.orgId === scope.orgId),
    [db.proposals, scope.orgId],
  );

  const totalNpv = proposals.reduce((a: number, p: any) => a + (p.npv || 0), 0);
  // IRR تعریف‌نشده (null) در میانگین صفر حساب نمی‌شود — فقط طرح‌هایی که IRR دارند
  const withIrr = proposals.filter((p: any) => p.irr != null && isFinite(p.irr));
  const avgIrr = withIrr.length ? withIrr.reduce((a: number, p: any) => a + p.irr, 0) / withIrr.length : 0;
  const totalInvest = proposals.reduce((a: number, p: any) => a + (p.invest || 0), 0);
  const best = [...proposals].sort((a: any, b: any) => (b.npv || 0) - (a.npv || 0))[0];

  const byStatus = useMemo(() => {
    const m = new Map<string, number>();
    proposals.forEach((p: any) => m.set(p.status, (m.get(p.status) ?? 0) + 1));
    return [...m].map(([name, value]) => ({ name, value }));
  }, [proposals]);

  /* بند ۱۶٫۳ — نمودار دیگر بی‌کنترل بریده نمی‌شود. `at` را می‌دهیم تا
     «جدیدترین» هم معنا داشته باشد، و `kind` را تا فیلتر نوع کار کند. */
  const npvByPlan = proposals.map((p: any) => ({
    name: p.title, value: p.npv || 0, at: p.updated ?? '', kind: p.status,
  }));
  const [npvView, setNpvView] = useState(DEFAULT_CHART_VIEW);

  /* روند سالانهٔ بهترین طرح — از خودِ موتور مالی روی محتوای ویزارد همان طرح (نه ضریبِ ساختگی
     از NPV که پیش‌تر اینجا بود). طرحی که ویزارد ندارد نمودار روند هم ندارد. */
  const trend = useMemo(() => {
    if (!best?.wizard) return [];
    return computeDetailedKPIs(best.wizard).yearly.map((y) => ({
      name: toFaDigits(`سال ${y.year}`),
      درآمد: Math.round(y.revenue),
      هزینه: Math.round(y.variableCost + y.fixedCost),
      'سود خالص': Math.round(y.netAfterTax),
    }));
  }, [best]);

  const pipelines = (db.reviewPipelines ?? []).filter((p: any) => p.orgId === scope.orgId);
  const pendingForMe = Object.entries(db.workflowByProposal ?? {})
    .filter(([pid]) => proposals.some((p: any) => p.id === pid))
    .map(([, wf]) => normalizeWorkflow(wf))
    .filter((wf) => wf?.status === 'in_progress' && (syncIsLive ? wf.canAct : canAct(wf.steps.find((s) => s.status === 'pending'), scope.userId, session.role))).length;

  return (
    <div className="grid gap-3">
      <LicenseStatusCard />
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div>
          <h1 className="text-2xl font-extrabold"><T>داشبورد</T></h1>
          <p className="text-sm text-muted">{ROLE_LABEL[session.role as keyof typeof ROLE_LABEL]} · {(db.orgs ?? []).find((o: any) => o.id === scope.orgId)?.name}</p>
        </div>
        {canCreate && <Link href="/app/proposals/new"><Button variant="primary" icon="plus"><T>طرح توجیهی جدید</T></Button></Link>}
      </div>

      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))' }}>
        <StatCard icon="file" value={toFaDigits(fmt(proposals.length))} label="طرح‌های سازمان" />
        <StatCard icon="trend" value={toFaDigits(fmt(totalNpv))} label="مجموع NPV (میلیون ریال)" tone="success" />
        <StatCard icon="percent" value={`${toFaDigits(fmtDec(avgIrr, 1))}٪`} label="میانگین IRR" tone="success" />
        <StatCard icon="currency" value={toFaDigits(fmt(totalInvest))} label="کل سرمایه‌گذاری (میلیون ریال)" tone="warning" />
      </div>

      {/* کورتکس پلاس — خلاصهٔ بودجهٔ سالانه کنار طرح‌ها */}
      {budgetOn && <BudgetDashboardCard />}

      {/* وضعیت لایسنس در کارت بالای صفحه (LicenseStatusCard) — از همان منبعی که گارد می‌خواند */}

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(320px, 100%), 1fr))' }}>
        <ChartFrame title="روند مالی طرح شاخص" sub={best?.title ?? '—'} height={260}>
          {trend.length ? <AreaTrend data={trend} series={[
            { key: 'درآمد', label: 'درآمد', color: 'accent' },
            { key: 'هزینه', label: 'هزینه', color: 'danger' },
            { key: 'سود خالص', label: 'سود خالص', color: 'success' },
          ]} unit="میلیون ریال" /> : <Empty title={best ? 'این طرح جریان سالانه ندارد' : 'هنوز طرحی ثبت نشده'} hint={best ? 'طرح‌هایی که با ویزارد ثبت شوند روند سالانه دارند.' : 'با ثبت اولین طرح، نمودار روند اینجا ساخته می‌شود.'} />}
        </ChartFrame>

        <ChartFrame title="وضعیت طرح‌ها" sub="تفکیک بر اساس مرحلهٔ گردش‌کار" height={260}>
          {byStatus.length ? (
            <div className="grid gap-2" style={{ gridTemplateColumns: '1fr', alignContent: 'center', height: '100%' }}>
              <Donut data={byStatus} height={170} centerValue={toFaDigits(fmt(proposals.length))} centerLabel="طرح" />
              <DonutLegend data={byStatus} />
            </div>
          ) : <Empty title="داده‌ای نیست" />}
        </ChartFrame>
      </div>

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(320px, 100%), 1fr))' }}>
        <ChartFrame title="NPV هر طرح" sub="میلیون ریال — برچسب فارسی، میلهٔ افقی" height={230}
          action={<ChartControls data={npvByPlan} view={npvView} onChange={setNpvView} />}>
          {npvByPlan.length
            ? <HBar data={applyChartView(npvByPlan, npvView)} unit="میلیون ریال" height={210} />
            : <Empty title="داده‌ای نیست" />}
        </ChartFrame>

        <Card>
          <SectionTitle icon="gauge" title="نقطهٔ سربه‌سر بهترین طرح" sub="درصدی از ظرفیت که طرح به سود می‌رسد" />
          <div className="flex items-center gap-3 flex-wrap justify-center">
            <Gauge value={best ? best.bep : 0} size={150} sub="از ظرفیت کامل" />
            <div className="text-sm max-w-[220px]">
              <div className="font-semibold mb-1">{best?.title ?? '—'}</div>
              <p className="text-muted text-xs leading-relaxed">
                هرچه این عدد کمتر باشد طرح زودتر از فروش، هزینه‌های ثابتش را پوشش می‌دهد و در برابر نوسان بازار مقاوم‌تر است.
              </p>
              {best && <Link href={`/app/proposal/${best.id}`}><Button variant="soft" size="sm" icon="eye" className="mt-2"><T>جزئیات طرح</T></Button></Link>}
            </div>
          </div>
        </Card>
      </div>

      <Card>
        <SectionTitle icon="file" title="آخرین طرح‌ها"
          sub={pendingForMe ? `${toFaDigits(pendingForMe)} مورد در «گردش‌کار تأیید» منتظر تصمیم شماست` : undefined}
          action={<Link href="/app/proposals"><Button variant="ghost" size="sm" icon="chevronLeft"><T>همهٔ طرح‌ها</T></Button></Link>} />
        <Table nowrapHead head={['عنوان طرح', 'وضعیت', 'NPV (میلیون ریال)', 'IRR', 'بروزرسانی', '']}
          empty={<Empty title="هنوز طرحی ندارید" hint={canCreate ? 'اولین طرح توجیهی را با ویزارد ۲۱ مرحله‌ای بسازید.' : 'طرح‌هایی که همکارانتان می‌سازند اینجا دیده می‌شوند.'}
            action={canCreate ? <Link href="/app/proposals/new"><Button variant="primary" size="sm" icon="plus"><T>شروع ویزارد</T></Button></Link> : undefined} />}>
          {proposals.slice(0, 6).map((p: any) => (
            <tr key={p.id}>
              <td className="font-semibold">{p.title}</td>
              <td><Badge tone={STATUS_TONE[p.status] ?? 'default'} dot>{p.status}</Badge></td>
              <td className="num">{toFaDigits(fmt(p.npv))}</td>
              <td className="num" style={{ color: 'rgb(var(--success))' }}>{fmtPct(p.irr)}</td>
              <td className="num text-muted">{p.updated}</td>
              <td><Link href={`/app/proposal/${p.id}`}><Button variant="ghost" size="sm" icon="chevronLeft"><T>باز کردن</T></Button></Link></td>
            </tr>
          ))}
        </Table>
      </Card>

      {pipelines.length > 0 && (
        <Card>
          <SectionTitle icon="workflow" title="خطوط نظارت فعال" sub="مسیر تأیید طرح‌ها در این سازمان" />
          <div className="grid gap-2">
            {pipelines.slice(0, 3).map((pl: any) => (
              <div key={pl.id} className="glass-sm p-2 flex items-center gap-2 flex-wrap">
                <Icon name="workflow" size={16} className="text-accent" />
                <span className="font-semibold">{pl.name}</span>
                {pl.isDefault && <Badge tone="accent"><T>پیش‌فرض</T></Badge>}
                <div className="flex-1" />
                <span className="text-xs text-muted num">{toFaDigits((pl.stages ?? []).length)} مرحله</span>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}

/* ══════════ داشبورد پلتفرم (سوپرادمین) ══════════ */
function PlatformDashboard({ db }: { db: any }) {
  const licenses = db.licenses ?? [];
  const orgs = db.orgs ?? [];
  const users = db.users ?? [];
  const txns = db.billingTransactions ?? [];

  /* ⚠️ شمارش‌ها از **سرور** می‌آیند، نه از دادهٔ محلی.

     قبلاً `orgs.length` و `users.length` نشان داده می‌شد که هر دو از
     `lib/generated/seed.ts` می‌آمدند — یعنی داشبورد سوپرادمین هرچقدر
     هم کاربر و سازمان واقعی ساخته می‌شد، همان عدد ثابتِ دادهٔ اولیه را
     می‌گفت. گزارش مالک: «آمار داشبورد به‌روز نیست».

     در حالت mock مقدارها null می‌مانند و به شمارش محلی برمی‌گردیم، تا
     دمو و آزمون‌های بدون بک‌اند نشکنند. */
  const [ov, setOv] = useState<PlatformOverview | null>(null);
  const [liveOrgs, setLiveOrgs] = useState<number | null>(null);
  const [liveProposals, setLiveProposals] = useState<number | null>(null);

  useEffect(() => {
    if (!directoryIsLive) return;
    let alive = true;
    void Promise.all([getPlatformOverview(), listOrgs(), listProposals({ pageSize: 100 })])
      .then(([o, og, pr]) => {
        if (!alive) return;
        setOv(o); setLiveOrgs(og.items.length); setLiveProposals(pr.total || pr.items.length);
      })
      .catch(() => { /* سرور نبود — شمارش محلی می‌ماند */ });
    return () => { alive = false; };
  }, []);

  const orgCount = liveOrgs ?? orgs.length;
  const userCount = ov?.totalUsers ?? users.length;

  const revenue = txns.filter(isTxnSuccessful).reduce((a: number, t: any) => a + (t.amount ?? t.amountRial ?? 0), 0);
  /* لایسنس‌ها در حالت سرور: آمار و فهرست «نزدیک به انقضا» از /licensing/admin/* — پیش‌تر از دادهٔ
     اولیهٔ محلی (seed) خوانده می‌شد و لایسنس نمایشی «صنایع غذایی بهار» در داشبورد واقعی دیده می‌شد. */
  const [licStats, setLicStats] = useState<{ active: number; total: number; byPlan: { name: string; value: number }[]; revenueM: number } | null>(null);
  const [liveExpiring, setLiveExpiring] = useState<any[] | null>(null);
  const [liveTxns, setLiveTxns] = useState<any[] | null>(null);
  useEffect(() => {
    if (!directoryIsLive) return;
    let alive = true;
    const now = new Date();
    const until = new Date(now.getTime() + 30 * 86400000);
    void Promise.all([
      api.get<any>('/licensing/admin/licenses/stats'),
      api.get<any>(`/licensing/admin/licenses?status=active&expires_after=${encodeURIComponent(now.toISOString())}&expires_before=${encodeURIComponent(until.toISOString())}&page_size=50`),
      api.get<any[]>('/licensing/admin/payment-transactions?limit=200'),
    ]).then(([st, ex, tx]) => {
      if (!alive) return;
      setLicStats({
        active: Number(st.active_licenses ?? 0), total: Number(st.total_licenses ?? 0),
        byPlan: (st.by_plan ?? []).map((r: any) => ({ name: String(r.plan ?? '—'), value: Number(r.count ?? 0) })),
        revenueM: Number(st.total_revenue_rial ?? 0) / 1_000_000,
      });
      /* روند درآمد: فقط پرداخت‌های تأییدشدهٔ درگاه (میلیون ریال) */
      setLiveTxns((Array.isArray(tx) ? tx : []).filter((t: any) => t.status === 'verified' || t.status === 'success')
        .map((t: any) => ({ createdAtISO: t.createdAt, amount: Number(t.amountRial ?? 0) / 1_000_000 })));
      setLiveExpiring((ex.items ?? []).map((l: any) => ({
        id: l.id, licenseNumber: l.license_number, expiresAtISO: l.expires_at, subjectName: l.subject_name,
      })));
    }).catch(() => { /* سرور نبود — شمارش محلی می‌ماند */ });
    return () => { alive = false; };
  }, []);

  const activeLic = licStats?.active ?? licenses.filter(isLicenseActive).length;
  const expiring = liveExpiring ?? licenses.filter((l: any) => { const d = daysUntil(l.expiresAtISO ?? ''); return d >= 0 && d <= 30; });

  const byPlan = useMemo(() => {
    if (licStats) return licStats.byPlan;
    const m = new Map<string, number>();
    licenses.forEach((l: any) => {
      const plan = (db.licensePlans ?? []).find((p: any) => p.id === l.planId);
      const name = plan?.name ?? l.planId ?? '—';
      m.set(name, (m.get(name) ?? 0) + 1);
    });
    return [...m].map(([name, value]) => ({ name, value }));
  }, [licenses, db.licensePlans, licStats]);

  const byRole = useMemo(() => {
    // اگر سرور توزیع نقش داده، همان مرجع است — نه شمارش دادهٔ محلی
    if (ov?.usersByRole.length) {
      return ov.usersByRole.map((r) => ({
        name: ROLE_LABEL[r.name as keyof typeof ROLE_LABEL] ?? r.name, value: r.value,
      }));
    }
    const m = new Map<string, number>();
    users.forEach((u: any) => m.set(ROLE_LABEL[u.role as keyof typeof ROLE_LABEL] ?? u.role, (m.get(ROLE_LABEL[u.role as keyof typeof ROLE_LABEL] ?? u.role) ?? 0) + 1));
    return [...m].map(([name, value]) => ({ name, value }));
  }, [users, ov]);

  /* توزیع کاربر بر سازمان از سرور می‌آید؛ اگر نبود، شمارش طرح محلی. */
  const orgProposals = ov?.usersByOrg.length
    ? ov.usersByOrg
    : orgs.map((o: any) => ({
      name: o.name,
      value: (db.proposals ?? []).filter((p: any) => p.orgId === o.id).length,
    }));

  const [orgView, setOrgView] = useState(DEFAULT_CHART_VIEW);
  const [roleView, setRoleView] = useState(DEFAULT_CHART_VIEW);

  const revenueTrend = useMemo(() => {
    const m = new Map<string, number>();
    (liveTxns ?? txns).forEach((t: any) => {
      const key = toJalali(t.createdAtISO ?? new Date(), { year: 'numeric', month: 'short' });
      m.set(key, (m.get(key) ?? 0) + (t.amount || 0));
    });
    return [...m].map(([name, درآمد]) => ({ name, درآمد }));
  }, [txns, liveTxns]);

  return (
    <div className="grid gap-3">
      <div>
        <h1 className="text-2xl font-extrabold"><T>داشبورد لایسنس</T></h1>
        <p className="text-sm text-muted"><T>نمای کلی سلامت پلتفرم</T></p>
      </div>

      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))' }}>
        <StatCard icon="key" value={toFaDigits(fmt(activeLic))} label="لایسنس فعال" />
        <StatCard icon="building" value={toFaDigits(fmt(orgCount))} label="سازمان" tone="success" />
        <StatCard icon="users" value={toFaDigits(fmt(userCount))} label="کاربر"
          sub={ov ? `${toFaDigits(fmt(ov.activeUsers))} فعال` : undefined} />
        <StatCard icon="file" value={toFaDigits(fmt(liveProposals ?? (db.proposals ?? []).length))}
          label="طرح روی پلتفرم" />
        <StatCard icon="currency" value={toFaDigits(fmt(Math.round(licStats ? licStats.revenueM : revenue)))} label="درآمد ثبت‌شده (میلیون ریال)" tone="warning" />
      </div>

      {expiring.length > 0 && (
        <Card className="animate-in" >
          <SectionTitle icon="alert" title="لایسنس‌های نزدیک به انقضا" sub="کمتر از ۳۰ روز باقی مانده"
            action={<Link href="/app/licenses"><Button variant="soft" size="sm"><T>مدیریت لایسنس‌ها</T></Button></Link>} />
          <div className="grid gap-1">
            {expiring.map((l: any) => {
              const subject = l.subjectName ?? licenseSubjectName(l, orgs, users);
              const d = daysUntil(l.expiresAtISO);
              return (
                <div key={l.id} className="glass-sm p-2 flex items-center gap-2 flex-wrap">
                  <Icon name="clock" size={15} style={{ color: 'rgb(var(--danger))' }} />
                  <span className="font-semibold">{subject}</span>
                  <span className="num text-xs text-muted">{l.licenseNumber}</span>
                  <div className="flex-1" />
                  <Badge tone={d <= 7 ? 'danger' : 'warning'}>{toFaDigits(fmt(d))} روز</Badge>
                </div>
              );
            })}
          </div>
        </Card>
      )}

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(320px, 100%), 1fr))' }}>
        <ChartFrame title="روند درآمد" sub="مجموع تراکنش‌های موفق" height={250}>
          {revenueTrend.length ? <AreaTrend data={revenueTrend} series={[{ key: 'درآمد', label: 'درآمد', color: 'accent' }]} unit="میلیون ریال" /> : <Empty title="تراکنشی ثبت نشده" />}
        </ChartFrame>
        <ChartFrame title="توزیع پلن لایسنس" height={250}>
          <div className="grid gap-2" style={{ alignContent: 'center', height: '100%' }}>
            <Donut data={byPlan} height={160} centerValue={toFaDigits(fmt(licStats?.total ?? licenses.length))} centerLabel="لایسنس" />
            <DonutLegend data={byPlan} />
          </div>
        </ChartFrame>
      </div>

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(320px, 100%), 1fr))' }}>
        <ChartFrame title="طرح‌ها به تفکیک سازمان" height={240}
          action={<ChartControls data={orgProposals} view={orgView} onChange={setOrgView} />}>
          <HBar data={applyChartView(orgProposals, orgView)} unit="طرح" height={220} />
        </ChartFrame>
        <ChartFrame title="توزیع نقش کاربران" height={240}
          action={<ChartControls data={byRole} view={roleView} onChange={setRoleView} />}>
          <VBar data={applyChartView(byRole, roleView)} series={[{ key: 'value', label: 'کاربر' }]} height={220} />
        </ChartFrame>
      </div>
    </div>
  );
}
