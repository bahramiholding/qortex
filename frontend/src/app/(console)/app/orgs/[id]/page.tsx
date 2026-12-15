'use client';
/* جزئیات یک سازمان — بند ۳ ROADMAP.md.

   خواستهٔ مالک: «وقتی روی سازمان کلیک می‌کنم باید فهرست کاربران،
   نمودار طرح‌ها، لایسنس، تعداد کاربر و طرح و طرحِ باقی‌مانده، خریدها و
   جزئیات هر خرید، مبالغ کل و تخفیف‌ها را ببینم.»

   منابع داده — همه از سرور، هیچ‌کدام محلی:
     · `GET /admin/orgs`                        → خودِ سازمان و لایسنسش
     · `GET /user-mgmt/analytics/orgs/{id}`     → شمار اعضا و توزیع نقش
     · `GET /users?org_id=`                     → فهرست کاربران سازمان
     · `GET /proposals/?org_id=`                → طرح‌های سازمان
     · `GET /admin/org/{id}/activity`           → رویدادهای حسابرسی

   ⚠️ «خریدها و تخفیف‌ها» هنوز اینجا نیست: پنل لایسنس روی دادهٔ محلی کار
   می‌کند و تراکنش‌های واقعی در `/licensing/*` هستند که هیچ رابطی
   ندارند. تا وقتی آن بند (۴ ROADMAP) انجام نشود، عددِ ساختگی نشان
   نمی‌دهیم — صفر نشان‌دادنِ چیزی که واقعاً وجود دارد، بدتر از
   نگفتنش است. */
import { T } from '@/components/ui/T';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import {
  Avatar, Badge, Button, Card, Empty, Note, Pagination, SectionTitle,
  Skeleton, StatCard, Table, Tabs, rowNumber,
} from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { ChartFrame, Donut, DonutLegend, HBar } from '@/components/charts';
import { useSession } from '@/lib/store/app-store';
import { ROLE_LABEL, type Role } from '@/lib/generated/features';
import { fmt, fmtDec, toFaDigits, toJalali } from '@/lib/format';
import {
  directoryIsLive, getOrg, getOrgStats, listOrgActivity, listProposals, listUsers,
  type DirectoryOrg, type DirectoryProposal, type DirectoryUser,
  type OrgAnalytics, type OrgEvent,
} from '@/lib/api/directory-service';

const PAGE_SIZE = 20;

const LICENSE_LABEL: Record<string, string> = {
  trial: 'آزمایشی', basic: 'پایه', standard: 'استاندارد',
  professional: 'حرفه‌ای', enterprise: 'سازمانی',
};

/* وضعیت طرح روی سرور انگلیسی است — ترجمه همان‌جایی که نشان داده می‌شود */
const STATUS_FA: Record<string, string> = {
  draft: 'پیش‌نویس', in_progress: 'در حال تکمیل', under_review: 'در حال بررسی',
  approved: 'تأییدشده', rejected: 'ردشده', archived: 'بایگانی',
};
const STATUS_TONE: Record<string, any> = {
  approved: 'success', under_review: 'warning', rejected: 'danger', draft: 'default',
};

export default function OrgDetailPage() {
  const params = useParams<{ id: string }>();
  const orgId = String(params?.id ?? '');
  const session = useSession();
  const canQuery = directoryIsLive && session?.role === 'super_admin';

  const [tab, setTab] = useState('overview');
  const [org, setOrg] = useState<DirectoryOrg | null>(null);
  const [stats, setStats] = useState<OrgAnalytics | null>(null);
  const [users, setUsers] = useState<DirectoryUser[]>([]);
  const [proposals, setProposals] = useState<DirectoryProposal[]>([]);
  const [events, setEvents] = useState<OrgEvent[]>([]);
  const [loading, setLoading] = useState(canQuery);
  const [error, setError] = useState('');

  const [userPage, setUserPage] = useState(1);
  const [propPage, setPropPage] = useState(1);

  useEffect(() => {
    if (!canQuery || !orgId) return;
    let alive = true;
    setLoading(true);
    Promise.all([
      getOrg(orgId),
      getOrgStats(orgId),
      listUsers({ orgId, pageSize: 100 }),
      listProposals({ orgId, pageSize: 100 }),
      listOrgActivity(orgId),
    ])
      .then(([o, s, u, p, e]) => {
        if (!alive) return;
        setOrg(o); setStats(s); setUsers(u.items); setProposals(p.items); setEvents(e);
        setError(o ? '' : 'این سازمان پیدا نشد.');
      })
      .catch((e) => { if (alive) setError(e?.message || 'اطلاعات سازمان از سرور نیامد.'); })
      .finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, [canQuery, orgId]);

  if (!canQuery) {
    return (
      <div className="grid gap-3">
        <PageHeader icon="building" title="جزئیات سازمان" />
        <Card><Note tone="warning"><T>این نما فقط برای سوپرادمین و در حالت اتصال به سرور در دسترس است.</T></Note></Card>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="grid gap-3">
        <PageHeader icon="building" title="جزئیات سازمان" />
        <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
          {Array.from({ length: 4 }, (_, i) => <Skeleton key={i} h={72} />)}
        </div>
        <Card><div className="grid gap-2">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} h={34} />)}</div></Card>
      </div>
    );
  }

  if (error || !org) {
    return (
      <div className="grid gap-3">
        <PageHeader icon="building" title="جزئیات سازمان" />
        <Card>
          <Note tone="danger">{error || 'سازمان پیدا نشد.'}</Note>
          <div className="mt-3"><Link href="/app/orgs"><Button variant="primary" icon="list"><T>بازگشت به فهرست سازمان‌ها</T></Button></Link></div>
        </Card>
      </div>
    );
  }

  const roleChart = stats?.roleDistribution.map((r) => ({
    name: ROLE_LABEL[r.name as Role] ?? r.name, value: r.value,
  })) ?? [];
  const statusChart = Object.entries(
    proposals.reduce<Record<string, number>>((acc, p) => {
      const k = STATUS_FA[p.status] ?? p.status ?? '—';
      acc[k] = (acc[k] ?? 0) + 1; return acc;
    }, {}),
  ).map(([name, value]) => ({ name, value }));

  const totalInvest = proposals.reduce((a, p) => a + (p.totalInvestment ?? 0), 0);
  const avgNpv = proposals.length
    ? proposals.reduce((a, p) => a + (p.npv ?? 0), 0) / proposals.length : 0;

  return (
    <div className="grid gap-3">
      <PageHeader icon="building" title={org.name}
        sub={`${LICENSE_LABEL[org.licenseType ?? ''] ?? org.licenseType ?? '—'} · ${org.slug ?? ''}`}
        action={<Link href="/app/orgs"><Button variant="soft" icon="list"><T>فهرست سازمان‌ها</T></Button></Link>} />

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))' }}>
        <StatCard icon="users" label="کاربران سازمان" value={toFaDigits(fmt(stats?.memberCount ?? users.length))}
          sub={`${toFaDigits(fmt(stats?.activeMembers ?? 0))} فعال`} />
        <StatCard icon="file" label="طرح‌ها" value={toFaDigits(fmt(proposals.length))} tone="success" />
        <StatCard icon="currency" label="مجموع سرمایه‌گذاری طرح‌ها"
          value={toFaDigits(fmt(Math.round(totalInvest)))} tone="warning" sub="میلیون ریال" />
        <StatCard icon="key" label="انقضای لایسنس"
          value={org.licenseExpiresISO ? toJalali(org.licenseExpiresISO) : '—'}
          tone={org.isActive ? 'accent' : 'danger'} sub={org.isActive ? 'سازمان فعال' : 'سازمان غیرفعال'} />
      </div>

      <Tabs active={tab} onChange={setTab} tabs={[
        { key: 'overview', label: 'نمای کلی', icon: 'dashboard' },
        { key: 'users', label: 'کاربران', icon: 'users', badge: users.length },
        { key: 'proposals', label: 'طرح‌ها', icon: 'file', badge: proposals.length },
        { key: 'activity', label: 'رویدادها', icon: 'shield' },
      ]} />

      {tab === 'overview' && (
        <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(320px, 100%), 1fr))' }}>
          <Card>
            <ChartFrame title="توزیع نقش اعضا" sub="از آمار سرور" height={230}>
              {roleChart.length ? <Donut data={roleChart} centerLabel="عضو" /> : <Empty title="داده‌ای نیست" />}
            </ChartFrame>
            {roleChart.length > 0 && <DonutLegend data={roleChart} />}
          </Card>

          <Card>
            <ChartFrame title="طرح‌ها بر حسب وضعیت" sub="روی طرح‌های همین سازمان" height={230}>
              {statusChart.length ? <HBar data={statusChart} unit="طرح" /> : <Empty title="طرحی ثبت نشده" />}
            </ChartFrame>
          </Card>

          <Card>
            <SectionTitle icon="key" title="لایسنس و سهمیه" />
            <div className="grid gap-2">
              {([
                ['نوع لایسنس', LICENSE_LABEL[org.licenseType ?? ''] ?? org.licenseType ?? '—'],
                ['تاریخ انقضا', org.licenseExpiresISO ? toJalali(org.licenseExpiresISO) : '—'],
                ['وضعیت سازمان', org.isActive ? 'فعال' : 'غیرفعال'],
                ['تاریخ ثبت', org.createdAtISO ? toJalali(org.createdAtISO) : '—'],
                ['شناسهٔ کوتاه', org.slug ?? '—'],
                ['میانگین NPV طرح‌ها', toFaDigits(fmt(Math.round(avgNpv)))],
              ] as [string, string][]).map(([k, v]) => (
                <div key={k} className="flex items-center justify-between gap-2 text-sm"
                  style={{ borderBottom: '1px dashed rgb(var(--line))', paddingBottom: 5 }}>
                  <span className="text-muted"><T>{k}</T></span>
                  <span className="font-semibold num">{v}</span>
                </div>
              ))}
            </div>
            {/* صادقانه بگو چه چیزی هنوز نیست، به‌جای نشان‌دادن صفر */}
            <Note tone="info">
              <T>خریدها، مبالغ و تخفیف‌های این سازمان وقتی نمایش داده می‌شوند که پنل لایسنس به سرور وصل شود — بند ۴ نقشهٔ راه.</T>
            </Note>
          </Card>
        </div>
      )}

      {tab === 'users' && (
        <Card>
          <Table nowrapHead head={['#', 'کاربر', 'نقش', 'وضعیت', 'آخرین ورود', 'عضویت']}
            empty={<Empty icon="users" title="کاربری در این سازمان نیست" />}>
            {users.slice((userPage - 1) * PAGE_SIZE, userPage * PAGE_SIZE).map((u, i) => (
              <tr key={u.id}>
                <td className="num text-muted">{toFaDigits(rowNumber(userPage, PAGE_SIZE, i))}</td>
                <td><div className="flex items-center gap-2"><Avatar name={u.name} id={u.id} size={26} />
                  <div className="min-w-0"><div className="font-semibold truncate">{u.name}</div>
                    <div className="text-xs text-muted en truncate">{u.email}</div></div></div></td>
                <td><Badge tone="accent">{ROLE_LABEL[u.role as Role] ?? u.role}</Badge></td>
                <td><Badge tone={u.isActive ? 'success' : 'danger'} dot>{u.isActive ? 'فعال' : 'غیرفعال'}</Badge></td>
                <td className="num">{u.lastLoginISO ? toJalali(u.lastLoginISO) : '—'}</td>
                <td className="num">{u.createdAtISO ? toJalali(u.createdAtISO) : '—'}</td>
              </tr>
            ))}
          </Table>
          <Pagination page={userPage} pageSize={PAGE_SIZE} total={users.length} onPage={setUserPage} />
        </Card>
      )}

      {tab === 'proposals' && (
        <Card>
          <Table nowrapHead head={['#', 'عنوان', 'شرکت', 'صنعت', 'وضعیت', 'NPV', 'IRR', 'سرمایه‌گذاری', 'آخرین تغییر']}
            empty={<Empty icon="file" title="طرحی در این سازمان نیست" />}>
            {proposals.slice((propPage - 1) * PAGE_SIZE, propPage * PAGE_SIZE).map((p, i) => (
              <tr key={p.id}>
                <td className="num text-muted">{toFaDigits(rowNumber(propPage, PAGE_SIZE, i))}</td>
                <td className="font-semibold">{p.title}</td>
                <td className="text-muted">{p.companyName ?? '—'}</td>
                <td className="text-muted">{p.industry ?? '—'}</td>
                <td><Badge tone={STATUS_TONE[p.status] ?? 'default'}>{STATUS_FA[p.status] ?? p.status}</Badge></td>
                <td className="num">{p.npv != null ? toFaDigits(fmt(Math.round(p.npv))) : '—'}</td>
                <td className="num">{p.irr != null ? toFaDigits(fmtDec(p.irr, 1)) : '—'}</td>
                <td className="num">{p.totalInvestment != null ? toFaDigits(fmt(Math.round(p.totalInvestment))) : '—'}</td>
                <td className="num">{p.updatedAtISO ? toJalali(p.updatedAtISO) : '—'}</td>
              </tr>
            ))}
          </Table>
          <Pagination page={propPage} pageSize={PAGE_SIZE} total={proposals.length} onPage={setPropPage} />
        </Card>
      )}

      {tab === 'activity' && (
        <Card>
          <SectionTitle icon="shield" title="رویدادهای حسابرسی"
            sub="آخرین رویدادهای ثبت‌شدهٔ این سازمان روی سرور" />
          <Table nowrapHead head={['#', 'رویداد', 'منبع', 'نتیجه', 'تاریخ']}
            empty={<Empty icon="shield" title="رویدادی ثبت نشده" />}>
            {events.slice(0, 50).map((e, i) => (
              <tr key={e.id}>
                <td className="num text-muted">{toFaDigits(i + 1)}</td>
                <td className="en text-xs">{e.action}</td>
                <td className="en text-xs text-muted">{e.resource ?? '—'}</td>
                <td><Badge tone={e.success ? 'success' : 'danger'} dot>{e.success ? 'موفق' : 'ناموفق'}</Badge></td>
                <td className="num">{e.atISO ? toJalali(e.atISO) : '—'}</td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
    </div>
  );
}
